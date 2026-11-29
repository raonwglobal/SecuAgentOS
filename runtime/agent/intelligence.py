"""Observe/analyze/plan/gate/execute/verify orchestration shell."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Mapping, Any

from runtime.agent.autonomy import AutonomyPolicy
from runtime.agent.capabilities import CapabilitySet


class LoopStage(str, Enum):
    COMPLETE = "COMPLETE"
    DENIED = "DENIED"
    FAILED = "FAILED"


@dataclass(frozen=True)
class ActionProposal:
    action: str
    target: str
    parameters: Mapping[str, Any] = field(default_factory=dict)
    approved: bool = False


@dataclass(frozen=True)
class LoopResult:
    stage: LoopStage
    observation: Any = None
    analysis: Any = None
    proposal: ActionProposal | None = None
    execution_result: Any = None
    verified: bool = False
    reason: str | None = None


class IntelligenceLoop:
    """Injected model/operation callbacks; authorization always precedes execution."""

    def __init__(
        self,
        policy: AutonomyPolicy,
        observe: Callable[[str], Any],
        analyze: Callable[[Any], Any],
        plan: Callable[[Any], ActionProposal | None],
        execute: Callable[[ActionProposal], Any],
        verify: Callable[[ActionProposal, Any], bool],
        audit: Callable[[Mapping[str, object]], None] | None = None,
        capabilities: CapabilitySet | None = None,
        required_capabilities: Mapping[str, str] | None = None,
    ) -> None:
        self.policy, self.observe, self.analyze, self.plan = policy, observe, analyze, plan
        self.execute, self.verify = execute, verify
        self.audit = audit or (lambda record: None)
        self.capabilities = capabilities
        self.required_capabilities = dict(required_capabilities or {})

    def run(self, subject: str) -> LoopResult:
        try:
            observation = self.observe(subject)
            analysis = self.analyze(observation)
            proposal = self.plan(analysis)
            if proposal is None:
                result = LoopResult(LoopStage.COMPLETE, observation, analysis, reason="no_action")
                self.audit({"stage": result.stage.value, "subject": subject, "reason": result.reason})
                return result
            decision = self.policy.evaluate(proposal.action, approved=proposal.approved)
            self.audit({"stage": "AUTONOMY_AUTHORIZE", "subject": subject, "action": proposal.action,
                        "decision": decision.reason})
            if not decision.allowed:
                return LoopResult(LoopStage.DENIED, observation, analysis, proposal, reason=decision.reason)
            required = self.required_capabilities.get(proposal.action)
            if required:
                if self.capabilities is None:
                    reason = "capability_set_missing"
                    self.audit({"stage": "CAPABILITY_AUTHORIZE", "action": proposal.action, "decision": reason})
                    return LoopResult(LoopStage.DENIED, observation, analysis, proposal, reason=reason)
                cap_decision = self.capabilities.authorize(required, proposal.target)
                self.audit({"stage": "CAPABILITY_AUTHORIZE", "subject": subject, "action": proposal.action,
                            "capability": required, "target": proposal.target, "decision": cap_decision.reason})
                if not cap_decision.allowed:
                    return LoopResult(LoopStage.DENIED, observation, analysis, proposal, reason=cap_decision.reason)
            output = self.execute(proposal)
            verified = bool(self.verify(proposal, output))
            stage = LoopStage.COMPLETE if verified else LoopStage.FAILED
            reason = None if verified else "verification_failed"
            self.audit({"stage": "VERIFY", "subject": subject, "action": proposal.action, "verified": verified})
            return LoopResult(stage, observation, analysis, proposal, output, verified, reason)
        except Exception as exc:
            self.audit({"stage": LoopStage.FAILED.value, "subject": subject,
                        "error_type": type(exc).__name__})
            return LoopResult(LoopStage.FAILED, reason="pipeline_failure")
