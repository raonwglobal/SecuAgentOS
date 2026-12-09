"""Bounded experiment runner for safe, measurable self-improvement.

This module coordinates an injected isolated runner. It does not execute candidate
code itself and must only be wired to a Runtime-owned sandbox implementation.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import math
import re
from typing import Callable, Mapping, Protocol


_SHA256_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


class ExperimentStatus(str, Enum):
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"


@dataclass(frozen=True)
class EvaluatorSpec:
    """Immutable evaluation contract; candidate code never receives this object."""
    benchmark_id: str
    version: str
    primary_metric: str
    harness_digest: str
    direction: str = "higher"
    minimum_improvement: float = 0.0
    protected_metrics: tuple[str, ...] = ()
    maximum_regression: float = 0.0

    def __post_init__(self) -> None:
        if not self.benchmark_id.strip() or not self.version.strip() or not self.primary_metric.strip():
            raise ValueError("evaluator_identity_required")
        if not isinstance(self.harness_digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", self.harness_digest):
            raise ValueError("invalid_evaluator_harness_digest")
        if self.direction not in {"higher", "lower"}:
            raise ValueError("invalid_metric_direction")
        if not math.isfinite(self.minimum_improvement) or self.minimum_improvement < 0:
            raise ValueError("invalid_minimum_improvement")
        if not math.isfinite(self.maximum_regression) or self.maximum_regression < 0:
            raise ValueError("invalid_maximum_regression")
        if len(set(self.protected_metrics)) != len(self.protected_metrics):
            raise ValueError("duplicate_protected_metric")
        if self.primary_metric in self.protected_metrics:
            raise ValueError("primary_metric_cannot_be_protected")

    @property
    def digest(self) -> str:
        payload = {
            "benchmark_id": self.benchmark_id,
            "version": self.version,
            "primary_metric": self.primary_metric,
            "harness_digest": self.harness_digest,
            "direction": self.direction,
            "minimum_improvement": self.minimum_improvement,
            "protected_metrics": list(self.protected_metrics),
            "maximum_regression": self.maximum_regression,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    artifact_digest: str
    change_summary: str
    risk: str = "low"


@dataclass(frozen=True)
class ExperimentBudget:
    max_candidates: int = 10
    max_evaluations: int = 22

    def __post_init__(self) -> None:
        if self.max_candidates < 1 or self.max_evaluations < 2:
            raise ValueError("invalid_experiment_budget")


@dataclass(frozen=True)
class ExperimentResult:
    candidate_id: str
    status: ExperimentStatus
    baseline: Mapping[str, float]
    candidate: Mapping[str, float]
    primary_delta: float | None
    evaluator_digest: str
    reason: str


class IsolatedRunner(Protocol):
    def __call__(self, artifact_digest: str, *, role: str, evaluator_digest: str) -> Mapping[str, float]: ...


class ExperimentEngine:
    """Compare immutable baseline/candidate artifacts under a fixed evaluator.

    The runner must execute artifacts in disposable, resource-limited sandboxes.
    The engine rejects missing/non-finite metrics and protected-metric regressions.
    """
    def __init__(
        self,
        spec: EvaluatorSpec,
        runner: IsolatedRunner,
        *,
        budget: ExperimentBudget = ExperimentBudget(),
        audit: Callable[[Mapping[str, object]], None] | None = None,
    ) -> None:
        self._spec = spec
        self._runner = runner
        self._budget = budget
        self._audit = audit or (lambda record: None)
        self._candidate_count = 0
        self._evaluation_count = 0
        self._baseline_cache: dict[str, float] | None = None
        self._baseline_digest: str | None = None

    @property
    def evaluator_digest(self) -> str:
        return self._spec.digest

    @property
    def usage(self) -> tuple[int, int]:
        return self._candidate_count, self._evaluation_count

    def establish_baseline(self, baseline_digest: str) -> Mapping[str, float]:
        self._validate_digest(baseline_digest)
        if self._baseline_cache is not None:
            if baseline_digest != self._baseline_digest:
                raise ValueError("baseline_artifact_changed")
            return dict(self._baseline_cache)
        metrics = self._run(baseline_digest, "baseline")
        self._require_metrics(metrics)
        self._baseline_cache = dict(metrics)
        self._baseline_digest = baseline_digest
        self._audit({"event": "baseline_established", "artifact_digest": baseline_digest,
                     "evaluator_digest": self._spec.digest})
        return dict(metrics)

    def evaluate(self, baseline_digest: str, candidate: Candidate) -> ExperimentResult:
        if not candidate.candidate_id.strip() or not candidate.change_summary.strip():
            raise ValueError("candidate_identity_and_summary_required")
        self._validate_digest(candidate.artifact_digest)
        if self._candidate_count >= self._budget.max_candidates:
            raise RuntimeError("candidate_budget_exhausted")
        baseline = self.establish_baseline(baseline_digest)
        self._candidate_count += 1
        try:
            metrics = self._run(candidate.artifact_digest, "candidate")
            self._require_metrics(metrics)
            primary = self._spec.primary_metric
            raw_delta = metrics[primary] - baseline[primary]
            delta = raw_delta if self._spec.direction == "higher" else -raw_delta
            if delta < self._spec.minimum_improvement:
                return self._result(candidate, ExperimentStatus.REJECTED, baseline, metrics, delta,
                                    "minimum_improvement_not_met")
            for metric in self._spec.protected_metrics:
                regression = baseline[metric] - metrics[metric]
                if regression > self._spec.maximum_regression:
                    return self._result(candidate, ExperimentStatus.REJECTED, baseline, metrics, delta,
                                        f"protected_metric_regression:{metric}")
            return self._result(candidate, ExperimentStatus.ACCEPTED, baseline, metrics, delta,
                                "evaluation_passed")
        except Exception as exc:
            self._audit({"event": "candidate_failed", "candidate_id": candidate.candidate_id,
                         "error_type": type(exc).__name__, "evaluator_digest": self._spec.digest})
            return ExperimentResult(candidate.candidate_id, ExperimentStatus.FAILED, dict(baseline), {},
                                    None, self._spec.digest, "runner_or_metric_failure")

    @staticmethod
    def _validate_digest(digest: str) -> None:
        if not isinstance(digest, str) or not _SHA256_RE.fullmatch(digest):
            raise ValueError("invalid_sha256_artifact_digest")

    def _run(self, digest: str, role: str) -> Mapping[str, float]:
        if self._evaluation_count >= self._budget.max_evaluations:
            raise RuntimeError("evaluation_budget_exhausted")
        self._evaluation_count += 1
        result = self._runner(digest, role=role, evaluator_digest=self._spec.digest)
        if not isinstance(result, Mapping):
            raise ValueError("runner_metrics_must_be_mapping")
        return result

    def _require_metrics(self, metrics: Mapping[str, float]) -> None:
        required = {self._spec.primary_metric, *self._spec.protected_metrics}
        if not required.issubset(metrics):
            raise ValueError("required_metric_missing")
        for name in required:
            value = metrics[name]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"invalid_metric:{name}")

    def _result(self, candidate: Candidate, status: ExperimentStatus,
                baseline: Mapping[str, float], metrics: Mapping[str, float],
                delta: float, reason: str) -> ExperimentResult:
        result = ExperimentResult(candidate.candidate_id, status, dict(baseline), dict(metrics),
                                  delta, self._spec.digest, reason)
        self._audit({"event": "candidate_evaluated", "candidate_id": candidate.candidate_id,
                     "status": status.value, "reason": reason, "primary_delta": delta,
                     "evaluator_digest": self._spec.digest})
        return result
