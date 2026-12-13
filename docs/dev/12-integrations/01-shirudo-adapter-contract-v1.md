# Shirudo Adapter Contract v1

## Status

Implemented as a transport-neutral adapter SPI with unit tests. This is not yet a live Shirudo product/API connector: no endpoint, authentication scheme, event schema, or supported Shirudo version has been supplied and verified.

## Boundaries

- Shirudo remains an external security solution; it is not part of the SecuAgentOS trusted core.
- Inbound telemetry must be normalized before publication to the OS Event Bus.
- Event consumers must deduplicate by the stable external event ID.
- The event cursor advances only after the complete batch is published. A partial publish is replayed; consumers therefore need idempotency.
- Outbound response operations must be registered as ToolGateway adapters. Agents must not receive a direct Shirudo client or credentials.
- OS identity, capability resolution, policy, approval, execution state, verification, and audit remain authoritative.

## Implemented SPI

- `ShirudoEventSource.read_events(cursor, limit)`: transport implementation supplied by a version-specific connector.
- `ShirudoEventAdapter`: validates timestamps, severity, required fields and payload shape, then publishes normalized events.
- `ShirudoToolAdapter`: forwards ToolGateway-authorized requests to a transport client and maps transport failures to a stable adapter error.
- Bounded batch sizes and fail-closed error propagation are covered by tests.

## Required live-connector work

1. Pin a supported Shirudo release/API and document its compatibility matrix.
2. Implement authenticated transport, secret retrieval through the OS Secret Provider, TLS verification, timeout and retry budgets.
3. Map native event types, severity, asset identity and pagination/cursor semantics.
4. Implement idempotency keys for response actions and verify remote action state before reporting success.
5. Add contract tests against a disposable Shirudo instance or vendor-provided fixtures.
6. Add integration tests for disconnect, stale credentials, duplicate events, cursor replay, partial publish, rate limiting and remote action timeout.
7. Keep response actions disabled by default until each action has an OS policy, required capability, risk classification and approval rule.

## Security invariants

- Invalid or ambiguous external events are rejected, not silently coerced.
- Missing transport, publisher, policy, or execution authority never results in a successful action.
- A transport success is not proof that a security action took effect; a product-specific verifier is required.
- Secrets and raw credentials must never be stored in package manifests, event payloads, or audit records.
