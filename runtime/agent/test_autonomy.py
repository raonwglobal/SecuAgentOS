from runtime.agent.autonomy import AutonomyLevel, AutonomyPolicy

def test_observe_level_only_allows_read():
    policy = AutonomyPolicy(AutonomyLevel.OBSERVE)
    assert policy.evaluate("event.read").allowed
    assert not policy.evaluate("alert.create").allowed

def test_low_risk_auto_action_requires_level_two():
    assert AutonomyPolicy(AutonomyLevel.RECOMMEND).evaluate("alert.create").reason == "autonomy_level_insufficient"
    assert AutonomyPolicy(AutonomyLevel.LOW_RISK_AUTOMATION).evaluate("alert.create").allowed

def test_high_risk_action_requires_approval():
    policy = AutonomyPolicy(AutonomyLevel.APPROVAL_REQUIRED)
    assert policy.evaluate("firewall.block").reason == "approval_required"
    assert policy.evaluate("firewall.block", approved=True).allowed

def test_trust_boundary_changes_are_prohibited_even_when_approved():
    for action in ("kernel.policy.modify", "trust.root.modify", "os.core.modify"):
        assert not AutonomyPolicy(AutonomyLevel.APPROVAL_REQUIRED).evaluate(action, approved=True).allowed

def test_unknown_action_fails_closed():
    assert AutonomyPolicy(AutonomyLevel.BOUNDED_AUTOMATION).evaluate("custom.action").reason == "action_not_registered"
