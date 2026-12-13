import pytest

from runtime.integration.shirudo import (
    NormalizedSecurityEvent,
    ShirudoContractError,
    ShirudoEventAdapter,
    ShirudoToolAdapter,
    ShirudoUnavailable,
    normalize_event,
)


def event(**overrides):
    value = {
        "event_id": "evt-001",
        "event_type": "endpoint.alert",
        "occurred_at": "2026-12-06T01:00:00Z",
        "severity": "high",
        "source": "shirudo",
        "payload": {"asset": "host-01"},
    }
    value.update(overrides)
    return value


class Source:
    def __init__(self, items=(), cursor="cursor-1", fail=False):
        self.items, self.next_cursor, self.fail = items, cursor, fail
        self.calls = []

    def read_events(self, *, cursor, limit):
        self.calls.append((cursor, limit))
        if self.fail:
            raise TimeoutError("offline")
        return self.items, self.next_cursor


class Publisher:
    def __init__(self, fail_at=None):
        self.events, self.fail_at = [], fail_at

    def publish(self, item):
        if self.fail_at == len(self.events):
            raise RuntimeError("event bus unavailable")
        self.events.append(item)


class Client:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    def execute(self, *, action, resource, parameters):
        if self.fail:
            raise TimeoutError("offline")
        self.calls.append((action, resource, parameters))
        return {"accepted": True}


def test_normalize_shirudo_event_to_os_contract():
    result = normalize_event(event())
    assert isinstance(result, NormalizedSecurityEvent)
    assert result.severity == "HIGH"
    assert result.occurred_at == "2026-12-06T01:00:00+00:00"


@pytest.mark.parametrize("changes,reason", [
    ({"event_id": ""}, "required_event_field_missing"),
    ({"occurred_at": "2026-12-06T01:00:00"}, "event_timestamp_timezone_required"),
    ({"occurred_at": "not-a-date"}, "invalid_event_timestamp"),
    ({"severity": "PANIC"}, "invalid_event_severity"),
    ({"payload": []}, "invalid_event_payload"),
])
def test_reject_invalid_external_event(changes, reason):
    with pytest.raises(ShirudoContractError, match=reason):
        normalize_event(event(**changes))


def test_event_adapter_publishes_and_advances_cursor_after_complete_batch():
    source, publisher = Source([event(), event(event_id="evt-002")]), Publisher()
    adapter = ShirudoEventAdapter(source, publisher)
    assert adapter.poll(limit=2) == 2
    assert adapter.cursor == "cursor-1"
    assert [item.event_id for item in publisher.events] == ["evt-001", "evt-002"]
    assert source.calls == [(None, 2)]


def test_event_adapter_does_not_advance_cursor_when_publish_fails():
    source, publisher = Source([event()], "cursor-next"), Publisher(fail_at=0)
    adapter = ShirudoEventAdapter(source, publisher)
    with pytest.raises(RuntimeError):
        adapter.poll()
    assert adapter.cursor is None


def test_event_adapter_wraps_transport_failure_and_preserves_cursor():
    adapter = ShirudoEventAdapter(Source(fail=True), Publisher())
    with pytest.raises(ShirudoUnavailable):
        adapter.poll()
    assert adapter.cursor is None


def test_event_adapter_enforces_bounded_poll_size():
    adapter = ShirudoEventAdapter(Source(), Publisher(), max_batch=5)
    with pytest.raises(ValueError, match="poll_limit_out_of_range"):
        adapter.poll(limit=6)


def test_tool_adapter_forwards_gateway_request_and_normalizes_failure():
    client = Client()
    adapter = ShirudoToolAdapter(client)

    class Request:
        action, resource, parameters = "endpoint.isolate", "host-01", {"reason": "malware"}

    assert adapter.execute(Request()) == {"accepted": True}
    assert client.calls == [("endpoint.isolate", "host-01", {"reason": "malware"})]
    with pytest.raises(ShirudoUnavailable):
        ShirudoToolAdapter(Client(fail=True)).execute(Request())



def test_shirudo_action_is_registered_through_tool_gateway():
    from kernel.security.control import MemoryAuditSink, SecurityController, StaticPolicy
    from runtime.integration.shirudo import register_shirudo_tool_adapter
    from runtime.tool.gateway import ToolGateway, ToolRequest

    audit = MemoryAuditSink()
    gateway = ToolGateway(
        SecurityController(StaticPolicy(("endpoint.isolate",)), audit),
        capability_provider=lambda principal: frozenset({"endpoint.isolate"}),
        execution_state_provider=lambda principal: True,
        tool_provider=lambda principal: frozenset({"shirudo.endpoint.isolate"}),
    )
    client = Client()
    adapter = ShirudoToolAdapter(client)
    register_shirudo_tool_adapter(
        gateway, tool="shirudo.endpoint.isolate",
        required_capability="endpoint.isolate", adapter=adapter,
    )
    denied = gateway.execute(ToolRequest(
        "shirudo-1", "agent-sec", "shirudo.endpoint.isolate",
        "endpoint.isolate", "host-01", approved=False,
    ))
    assert not denied.success
    assert denied.error == "approval_required"
    assert client.calls == []
    allowed = gateway.execute(ToolRequest(
        "shirudo-2", "agent-sec", "shirudo.endpoint.isolate",
        "endpoint.isolate", "host-01", approved=True,
    ))
    assert allowed.success
    assert client.calls == [("endpoint.isolate", "host-01", {})]
