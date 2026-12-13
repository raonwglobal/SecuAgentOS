"""Explicit, resource-scoped capabilities for agent/tool authorization MVP."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

@dataclass(frozen=True)
class Capability:
    name: str
    resource: str = "*"
    expires_at: datetime | None = None

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("capability_name_required")
        if self.expires_at is not None and self.expires_at.tzinfo is None:
            raise ValueError("capability_expiry_must_be_timezone_aware")

@dataclass(frozen=True)
class CapabilityDecision:
    allowed: bool
    reason: str
    capability: str
    resource: str

class CapabilitySet:
    """Immutable-by-convention grant set; fail closed for missing/expired grants."""
    def __init__(self, grants: Iterable[Capability] = ()) -> None:
        self._grants = tuple(grants)

    def authorize(self, capability: str, resource: str, *, now: datetime | None = None) -> CapabilityDecision:
        instant = now or datetime.now(timezone.utc)
        if instant.tzinfo is None:
            raise ValueError("authorization_time_must_be_timezone_aware")
        for grant in self._grants:
            if grant.name != capability:
                continue
            if grant.resource not in ("*", resource):
                continue
            if grant.expires_at is not None and grant.expires_at <= instant:
                continue
            return CapabilityDecision(True, "grant_match", capability, resource)
        return CapabilityDecision(False, "capability_missing_or_expired", capability, resource)

    def names(self) -> frozenset[str]:
        return frozenset(g.name for g in self._grants)
