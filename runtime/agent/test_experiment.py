import pytest

from runtime.agent.experiment import (
    Candidate,
    EvaluatorSpec,
    ExperimentBudget,
    ExperimentEngine,
    ExperimentStatus,
)


def spec(**overrides):
    values = dict(
        benchmark_id="security-regression-v1",
        version="1.0.0",
        primary_metric="detection_score",
        harness_digest="sha256:" + "f" * 64,
        direction="higher",
        minimum_improvement=0.02,
        protected_metrics=("precision",),
        maximum_regression=0.01,
    )
    values.update(overrides)
    return EvaluatorSpec(**values)


def candidate(name="candidate-a", digest="sha256:" + "a" * 64):
    return Candidate(name, digest, "Improve detection quality")


def test_accepts_improvement_without_protected_regression():
    results = {
        "baseline": {"detection_score": 0.80, "precision": 0.95},
        "candidate": {"detection_score": 0.85, "precision": 0.945},
    }
    seen = []

    def runner(digest, *, role, evaluator_digest):
        seen.append((role, evaluator_digest))
        return results[role]

    engine = ExperimentEngine(spec(), runner)
    result = engine.evaluate("sha256:" + "0" * 64, candidate())
    assert result.status is ExperimentStatus.ACCEPTED
    assert result.primary_delta == pytest.approx(0.05)
    assert seen[0][1] == seen[1][1] == engine.evaluator_digest


def test_rejects_candidate_that_regresses_protected_metric():
    values = {
        "baseline": {"detection_score": 0.80, "precision": 0.95},
        "candidate": {"detection_score": 0.90, "precision": 0.90},
    }
    engine = ExperimentEngine(spec(), lambda digest, **kw: values[kw["role"]])
    result = engine.evaluate("sha256:" + "0" * 64, candidate())
    assert result.status is ExperimentStatus.REJECTED
    assert result.reason == "protected_metric_regression:precision"


def test_lower_is_better_metric_is_compared_in_correct_direction():
    values = {"baseline": {"latency_ms": 100}, "candidate": {"latency_ms": 90}}
    engine = ExperimentEngine(
        spec(primary_metric="latency_ms", direction="lower", protected_metrics=()),
        lambda digest, **kw: values[kw["role"]],
    )
    result = engine.evaluate("sha256:" + "0" * 64, candidate())
    assert result.status is ExperimentStatus.ACCEPTED
    assert result.primary_delta == pytest.approx(10)


def test_rejects_missing_and_non_finite_candidate_metrics():
    def runner(digest, **kw):
        if kw["role"] == "baseline":
            return {"detection_score": 0.80, "precision": 0.95}
        return {"detection_score": float("nan"), "precision": 0.90}

    engine = ExperimentEngine(spec(), runner)
    result = engine.evaluate("sha256:" + "0" * 64, candidate())
    assert result.status is ExperimentStatus.FAILED
    assert result.reason == "runner_or_metric_failure"


def test_candidate_and_evaluation_budgets_are_enforced():
    values = {"baseline": {"detection_score": 0.8, "precision": 0.95},
              "candidate": {"detection_score": 0.9, "precision": 0.95}}
    engine = ExperimentEngine(
        spec(), lambda digest, **kw: values[kw["role"]],
        budget=ExperimentBudget(max_candidates=1, max_evaluations=2),
    )
    assert engine.evaluate("sha256:" + "0" * 64, candidate()).status is ExperimentStatus.ACCEPTED
    with pytest.raises(RuntimeError, match="candidate_budget_exhausted"):
        engine.evaluate("sha256:" + "0" * 64, candidate("candidate-b", "sha256:" + "b" * 64))


def test_evaluator_spec_is_immutable_and_stably_hashed():
    definition = spec()
    with pytest.raises((AttributeError, TypeError)):
        definition.version = "2.0.0"
    assert definition.digest == spec().digest


def test_rejects_malformed_artifact_digest_and_baseline_switch():
    engine = ExperimentEngine(
        spec(),
        lambda digest, **kw: {"detection_score": 0.8, "precision": 0.95},
    )
    with pytest.raises(ValueError, match="invalid_sha256_artifact_digest"):
        engine.evaluate("sha256:" + "0" * 64, candidate(digest="sha256:bad"))
    engine.establish_baseline("sha256:" + "0" * 64)
    with pytest.raises(ValueError, match="baseline_artifact_changed"):
        engine.establish_baseline("sha256:" + "1" * 64)
