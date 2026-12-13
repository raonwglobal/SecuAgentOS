"""Safe improvement proposal state machine; deployment is external and gated."""
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import Callable

class ImprovementState(str, Enum):
    PROPOSED = "PROPOSED"
    VALIDATED = "VALIDATED"
    TESTED = "TESTED"
    APPROVED = "APPROVED"
    SIGNED = "SIGNED"
    STAGED = "STAGED"
    CANARY = "CANARY"
    COMMITTED = "COMMITTED"
    REJECTED = "REJECTED"
    ROLLED_BACK = "ROLLED_BACK"

@dataclass(frozen=True)
class ImprovementProposal:
    proposal_id: str
    summary: str
    category: str
    risk: str
    artifact_digest: str | None = None

@dataclass
class ImprovementRecord:
    proposal: ImprovementProposal
    state: ImprovementState = ImprovementState.PROPOSED
    reason: str | None = None

class ImprovementPipeline:
    APPROVAL_CATEGORIES = frozenset({"security_policy", "kernel", "trust", "boot", "os_core",
                                     "privileged_package", "network_enforcement"})
    def __init__(self, validate: Callable[[ImprovementProposal], bool],
                 test: Callable[[ImprovementProposal], bool],
                 audit: Callable[[dict[str, object]], None] | None = None) -> None:
        self.validate_callback, self.test_callback = validate, test
        self.audit = audit or (lambda record: None)
        self.records: dict[str, ImprovementRecord] = {}

    def propose(self, proposal: ImprovementProposal) -> ImprovementRecord:
        if not proposal.proposal_id.strip() or not proposal.summary.strip():
            raise ValueError("proposal_id_and_summary_required")
        if proposal.proposal_id in self.records:
            raise ValueError("proposal_already_exists")
        record = ImprovementRecord(proposal)
        self.records[proposal.proposal_id] = record
        self._log(record, "proposed")
        return record

    def validate(self, proposal_id: str) -> ImprovementRecord:
        record = self._get(proposal_id, ImprovementState.PROPOSED)
        if not self.validate_callback(record.proposal):
            record.state, record.reason = ImprovementState.REJECTED, "validation_failed"
        else:
            record.state = ImprovementState.VALIDATED
        self._log(record, "validate")
        return record

    def test(self, proposal_id: str) -> ImprovementRecord:
        record = self._get(proposal_id, ImprovementState.VALIDATED)
        if not self.test_callback(record.proposal):
            record.state, record.reason = ImprovementState.REJECTED, "test_failed"
        else:
            record.state = ImprovementState.TESTED
        self._log(record, "test")
        return record

    def approve(self, proposal_id: str, *, approver: str, credential_verified: bool) -> ImprovementRecord:
        record = self._get(proposal_id, ImprovementState.TESTED)
        requires = record.proposal.category in self.APPROVAL_CATEGORIES or record.proposal.risk.lower() in {"high", "critical"}
        if requires and (not approver.strip() or credential_verified is not True):
            record.reason = "approval_required_or_invalid"
            self._log(record, "approval_denied")
            raise PermissionError("trusted_approval_required")
        record.state = ImprovementState.APPROVED
        self._log(record, "approved")
        return record

    def record_signature(self, proposal_id: str, *, verified: bool) -> ImprovementRecord:
        record = self._get(proposal_id, ImprovementState.APPROVED)
        if verified is not True or not record.proposal.artifact_digest:
            record.state, record.reason = ImprovementState.REJECTED, "signature_or_digest_invalid"
            self._log(record, "signature_rejected")
            raise PermissionError("signed_artifact_required")
        record.state = ImprovementState.SIGNED
        self._log(record, "signed")
        return record

    def stage(self, proposal_id: str) -> ImprovementRecord:
        record = self._get(proposal_id, ImprovementState.SIGNED)
        record.state = ImprovementState.STAGED
        self._log(record, "staged")
        return record

    def canary(self, proposal_id: str, *, healthy: bool) -> ImprovementRecord:
        record = self._get(proposal_id, ImprovementState.STAGED)
        if not healthy:
            record.state, record.reason = ImprovementState.ROLLED_BACK, "canary_health_failed"
        else:
            record.state = ImprovementState.CANARY
        self._log(record, "canary")
        return record

    def commit(self, proposal_id: str, *, healthy: bool) -> ImprovementRecord:
        record = self._get(proposal_id, ImprovementState.CANARY)
        if not healthy:
            record.state, record.reason = ImprovementState.ROLLED_BACK, "final_health_failed"
        else:
            record.state = ImprovementState.COMMITTED
        self._log(record, "commit")
        return record

    def _get(self, proposal_id: str, state: ImprovementState) -> ImprovementRecord:
        record = self.records[proposal_id]
        if record.state is not state:
            raise RuntimeError(f"invalid_transition:{record.state.value}->{state.value}")
        return record

    def _log(self, record: ImprovementRecord, event: str) -> None:
        self.audit({"proposal_id": record.proposal.proposal_id, "event": event,
                    "state": record.state.value, "reason": record.reason})
