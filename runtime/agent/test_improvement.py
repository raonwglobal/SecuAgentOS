import pytest
from runtime.agent.improvement import ImprovementPipeline, ImprovementProposal, ImprovementState

def make_pipeline():
    return ImprovementPipeline(lambda proposal: True, lambda proposal: True)

def make_proposal(category="security_policy", risk="high"):
    return ImprovementProposal("proposal-1", "Improve safe rule", category, risk, "sha256:abc")

def test_approval_signature_stage_canary_commit_flow():
    p = make_pipeline(); r = p.propose(make_proposal())
    p.validate(r.proposal.proposal_id); p.test(r.proposal.proposal_id)
    with pytest.raises(PermissionError):
        p.approve("proposal-1", approver="", credential_verified=False)
    p.approve("proposal-1", approver="reviewer", credential_verified=True)
    p.record_signature("proposal-1", verified=True); p.stage("proposal-1")
    p.canary("proposal-1", healthy=True)
    assert p.commit("proposal-1", healthy=True).state is ImprovementState.COMMITTED

def test_invalid_signature_rejects_proposal():
    p = make_pipeline(); p.propose(make_proposal())
    p.validate("proposal-1"); p.test("proposal-1")
    p.approve("proposal-1", approver="reviewer", credential_verified=True)
    with pytest.raises(PermissionError): p.record_signature("proposal-1", verified=False)
    assert p.records["proposal-1"].state is ImprovementState.REJECTED

def test_canary_failure_rolls_back():
    p = make_pipeline(); p.propose(make_proposal("docs", "low"))
    p.validate("proposal-1"); p.test("proposal-1")
    p.approve("proposal-1", approver="", credential_verified=False)
    p.record_signature("proposal-1", verified=True); p.stage("proposal-1")
    assert p.canary("proposal-1", healthy=False).state is ImprovementState.ROLLED_BACK
