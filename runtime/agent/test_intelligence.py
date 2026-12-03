from runtime.agent.autonomy import AutonomyLevel, AutonomyPolicy
from runtime.agent.intelligence import ActionProposal, IntelligenceLoop, LoopStage

def make_loop(action, approved=False, verified=True, calls=None):
    calls = calls if calls is not None else []
    loop = IntelligenceLoop(AutonomyPolicy(AutonomyLevel.APPROVAL_REQUIRED),
        observe=lambda subject: {"subject": subject}, analyze=lambda observation: {"finding": "test"},
        plan=lambda analysis: ActionProposal(action, "host:test", approved=approved),
        execute=lambda proposal: calls.append(proposal.action) or {"ok": True},
        verify=lambda proposal, result: verified)
    return loop, calls

def test_denied_action_never_executes():
    loop, calls = make_loop("firewall.block")
    result = loop.run("host:test")
    assert result.stage is LoopStage.DENIED and calls == []

def test_approved_action_executes_and_verifies():
    loop, calls = make_loop("firewall.block", approved=True)
    result = loop.run("host:test")
    assert result.stage is LoopStage.COMPLETE and result.verified
    assert calls == ["firewall.block"]

def test_verification_failure_is_failure_not_success():
    loop, _ = make_loop("alert.create", verified=False)
    result = loop.run("target")
    assert result.stage is LoopStage.FAILED and result.reason == "verification_failed"

def test_no_action_completes_without_execution():
    calls = []
    loop = IntelligenceLoop(AutonomyPolicy(AutonomyLevel.RECOMMEND), lambda s: {}, lambda o: o,
        lambda a: None, lambda p: calls.append(p), lambda p, r: True)
    assert loop.run("target").reason == "no_action" and not calls

from runtime.agent.capabilities import Capability, CapabilitySet

def test_capability_required_action_denied_when_grant_missing():
    calls = []
    loop = IntelligenceLoop(AutonomyPolicy(AutonomyLevel.LOW_RISK_AUTOMATION),
        observe=lambda s: {}, analyze=lambda o: o,
        plan=lambda a: ActionProposal("alert.create", "host-a"),
        execute=lambda p: calls.append(p), verify=lambda p, r: True,
        required_capabilities={"alert.create": "alerts.write"})
    result = loop.run("host-a")
    assert result.stage is LoopStage.DENIED and result.reason == "capability_set_missing"
    assert calls == []

def test_capability_required_action_denied_for_wrong_resource():
    calls = []
    loop = IntelligenceLoop(AutonomyPolicy(AutonomyLevel.LOW_RISK_AUTOMATION),
        observe=lambda s: {}, analyze=lambda o: o,
        plan=lambda a: ActionProposal("alert.create", "host-a"),
        execute=lambda p: calls.append(p), verify=lambda p, r: True,
        capabilities=CapabilitySet([Capability("alerts.write", "host-b")]),
        required_capabilities={"alert.create": "alerts.write"})
    result = loop.run("host-a")
    assert result.stage is LoopStage.DENIED and result.reason == "capability_missing_or_expired"
    assert calls == []

def test_capability_required_action_executes_when_granted_for_target():
    calls = []
    loop = IntelligenceLoop(AutonomyPolicy(AutonomyLevel.LOW_RISK_AUTOMATION),
        observe=lambda s: {}, analyze=lambda o: o,
        plan=lambda a: ActionProposal("alert.create", "host-a"),
        execute=lambda p: calls.append(p) or {"ok": True}, verify=lambda p, r: True,
        capabilities=CapabilitySet([Capability("alerts.write", "host-a")]),
        required_capabilities={"alert.create": "alerts.write"})
    result = loop.run("host-a")
    assert result.stage is LoopStage.COMPLETE and calls
