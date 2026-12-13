from datetime import datetime, timezone, timedelta
import pytest
from runtime.agent.capabilities import Capability, CapabilitySet

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)

def test_resource_scoped_grant_and_wildcard():
    caps = CapabilitySet([Capability("host.read", "host-a"), Capability("alert.write", "*")])
    assert caps.authorize("host.read", "host-a", now=NOW).allowed
    assert not caps.authorize("host.read", "host-b", now=NOW).allowed
    assert caps.authorize("alert.write", "host-b", now=NOW).allowed

def test_expired_capability_fails_closed():
    caps = CapabilitySet([Capability("process.stop", "host-a", NOW - timedelta(seconds=1))])
    decision = caps.authorize("process.stop", "host-a", now=NOW)
    assert not decision.allowed and decision.reason == "capability_missing_or_expired"

def test_future_expiry_is_allowed_until_expiry():
    caps = CapabilitySet([Capability("host.read", "host-a", NOW + timedelta(minutes=10))])
    assert caps.authorize("host.read", "host-a", now=NOW).allowed
    assert not caps.authorize("host.read", "host-a", now=NOW + timedelta(minutes=11)).allowed

def test_naive_expiry_rejected():
    with pytest.raises(ValueError, match="timezone_aware"):
        Capability("host.read", "host-a", datetime(2026, 1, 1))

def test_naive_authorization_clock_rejected():
    with pytest.raises(ValueError, match="timezone_aware"):
        CapabilitySet().authorize("host.read", "host-a", now=datetime(2026, 1, 1))
