"""Bounded autonomy policy. Agent plans never grant execution authority."""
from __future__ import annotations
from dataclasses import dataclass
from enum import IntEnum
from typing import Mapping

class AutonomyLevel(IntEnum):
    OBSERVE = 0
    RECOMMEND = 1
    LOW_RISK_AUTOMATION = 2
    BOUNDED_AUTOMATION = 3
    APPROVAL_REQUIRED = 4
    PROHIBITED = 5

@dataclass(frozen=True)
class ActionPolicy:
    action: str
    risk: str
    minimum_level: AutonomyLevel
    approval_required: bool = False
    prohibited: bool = False

@dataclass(frozen=True)
class AutonomyDecision:
    allowed: bool
    approval_required: bool
    reason: str
    action: str
    level: AutonomyLevel

DEFAULT_POLICIES: Mapping[str, ActionPolicy] = {
    "event.read": ActionPolicy("event.read", "low", AutonomyLevel.OBSERVE),
    "system.health.read": ActionPolicy("system.health.read", "low", AutonomyLevel.OBSERVE),
    "process.inspect": ActionPolicy("process.inspect", "low", AutonomyLevel.OBSERVE),
    "threat.classify": ActionPolicy("threat.classify", "low", AutonomyLevel.RECOMMEND),
    "alert.create": ActionPolicy("alert.create", "low", AutonomyLevel.LOW_RISK_AUTOMATION),
    "ticket.create": ActionPolicy("ticket.create", "low", AutonomyLevel.LOW_RISK_AUTOMATION),
    "process.terminate": ActionPolicy("process.terminate", "high", AutonomyLevel.APPROVAL_REQUIRED, True),
    "firewall.block": ActionPolicy("firewall.block", "high", AutonomyLevel.APPROVAL_REQUIRED, True),
    "network.isolate": ActionPolicy("network.isolate", "critical", AutonomyLevel.APPROVAL_REQUIRED, True),
    "package.install": ActionPolicy("package.install", "high", AutonomyLevel.APPROVAL_REQUIRED, True),
    "kernel.policy.modify": ActionPolicy("kernel.policy.modify", "critical", AutonomyLevel.PROHIBITED, True, True),
    "trust.root.modify": ActionPolicy("trust.root.modify", "critical", AutonomyLevel.PROHIBITED, True, True),
    "os.core.modify": ActionPolicy("os.core.modify", "critical", AutonomyLevel.PROHIBITED, True, True),
}

class AutonomyPolicy:
    """Fail-closed action gate; caller input cannot alter the registered policy."""
    def __init__(self, level: AutonomyLevel = AutonomyLevel.RECOMMEND,
                 policies: Mapping[str, ActionPolicy] | None = None) -> None:
        self.level = level
        self._policies = dict(DEFAULT_POLICIES if policies is None else policies)

    def evaluate(self, action: str, *, approved: bool = False) -> AutonomyDecision:
        policy = self._policies.get(action)
        if policy is None:
            return AutonomyDecision(False, False, "action_not_registered", action, self.level)
        if policy.prohibited or self.level is AutonomyLevel.PROHIBITED:
            return AutonomyDecision(False, False, "action_prohibited", action, self.level)
        if self.level < policy.minimum_level:
            return AutonomyDecision(False, policy.approval_required, "autonomy_level_insufficient", action, self.level)
        if policy.approval_required and not approved:
            return AutonomyDecision(False, True, "approval_required", action, self.level)
        return AutonomyDecision(True, False, "authorized", action, self.level)
