"""Transport-neutral Shirudo integration adapters.

All response actions are intended to be registered behind SecuAgentOS ToolGateway.
This module defines an SPI; it does not claim a live Shirudo API implementation.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping, Protocol, Sequence


class ShirudoAdapterError(RuntimeError):
    """Base error for unavailable or invalid Shirudo integration operations."""


class ShirudoUnavailable(ShirudoAdapterError):
    """The external Shirudo transport could not complete an operation."""


class ShirudoContractError(ShirudoAdapterError):
    """An external payload does not satisfy the normalized event contract."""


@dataclass(frozen=True)
class NormalizedSecurityEvent:
    event_id: str
    event_type: str
    occurred_at: str
    severity: str
    source: str
    payload: Mapping[str, Any]


class ShirudoEventSource(Protocol):
    def read_events(
        self, *, cursor: str | None, limit: int
    ) -> tuple[Sequence[Mapping[str, Any]], str | None]: ...


class SecurityEventPublisher(Protocol):
    def publish(self, event: NormalizedSecurityEvent) -> None: ...


class ShirudoActionClient(Protocol):
    def execute(
        self, *, action: str, resource: str, parameters: Mapping[str, Any]
    ) -> Any: ...


def normalize_event(raw: Mapping[str, Any]) -> NormalizedSecurityEvent:
    """Validate and normalize a transport event without trusting its claims."""
    required = ("event_id", "event_type", "occurred_at", "severity", "source")
    if any(not isinstance(raw.get(key), str) or not raw[key].strip() for key in required):
        raise ShirudoContractError("required_event_field_missing")
    occurred_at = raw["occurred_at"]
    try:
        parsed = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ShirudoContractError("invalid_event_timestamp") from exc
    if parsed.tzinfo is None:
        raise ShirudoContractError("event_timestamp_timezone_required")
    severity = raw["severity"].upper()
    if severity not in {"INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"}:
        raise ShirudoContractError("invalid_event_severity")
    payload = raw.get("payload", {})
    if not isinstance(payload, Mapping):
        raise ShirudoContractError("invalid_event_payload")
    return NormalizedSecurityEvent(
        event_id=raw["event_id"].strip(),
        event_type=raw["event_type"].strip(),
        occurred_at=parsed.isoformat(),
        severity=severity,
        source=raw["source"].strip(),
        payload=dict(payload),
    )


class ShirudoEventAdapter:
    """Polls Shirudo and publishes normalized events to the OS event fabric.

    The cursor advances only after the entire batch is published. Consumers
    must therefore deduplicate by event_id to make retries safe.
    """

    def __init__(
        self, source: ShirudoEventSource, publisher: SecurityEventPublisher, *, max_batch: int = 250
    ) -> None:
        if not 1 <= max_batch <= 1000:
            raise ValueError("max_batch_out_of_range")
        self._source = source
        self._publisher = publisher
        self._max_batch = max_batch
        self._cursor: str | None = None

    @property
    def cursor(self) -> str | None:
        return self._cursor

    def poll(self, *, limit: int = 100) -> int:
        if not 1 <= limit <= self._max_batch:
            raise ValueError("poll_limit_out_of_range")
        try:
            raw_events, next_cursor = self._source.read_events(cursor=self._cursor, limit=limit)
        except Exception as exc:
            raise ShirudoUnavailable("shirudo_event_source_unavailable") from exc
        if len(raw_events) > limit:
            raise ShirudoContractError("source_exceeded_requested_limit")
        events = [normalize_event(item) for item in raw_events]
        for event in events:
            self._publisher.publish(event)
        self._cursor = next_cursor
        return len(events)


class ToolGatewayRegistrar(Protocol):
    def register(self, tool: str, required_capability: str, adapter: Any,
                 verifier: Any = None) -> None: ...


def register_shirudo_tool_adapter(
    gateway: ToolGatewayRegistrar, *, tool: str, required_capability: str,
    adapter: "ShirudoToolAdapter", verifier: Any = None,
) -> None:
    """Register a Shirudo action only behind the OS policy/capability gateway."""
    if not tool or not required_capability:
        raise ValueError("shirudo_tool_and_capability_required")
    gateway.register(tool, required_capability, adapter, verifier)


class ShirudoToolAdapter:
    """ToolGateway adapter for Shirudo response operations.

    Register this object with ToolGateway and require an OS capability/policy
    for each tool. Do not expose this client's execute method to agents.
    """

    def __init__(self, client: ShirudoActionClient) -> None:
        self._client = client

    def execute(self, request: Any) -> Any:
        try:
            return self._client.execute(
                action=request.action,
                resource=request.resource,
                parameters=dict(request.parameters),
            )
        except Exception as exc:
            raise ShirudoUnavailable("shirudo_action_unavailable") from exc
