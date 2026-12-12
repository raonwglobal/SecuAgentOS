# Capability Authorization MVP v1

`runtime.agent.capabilities` adds explicit capability grants scoped to a resource (or `*`) with optional timezone-aware expiration. Authorization fails closed for absent, resource-mismatched, or expired grants. This is a policy primitive and is not yet wired to privileged OS operations or a trusted identity provider.

## Security requirements for production integration
- Grants must be issued and revoked by an OS-owned authorization service; agent/model input cannot mint or edit grants.
- Bind grants to authenticated agent/package identity, target resource, operation, and context; validate at execution time, not only during planning.
- Add durable revocation, audit, policy version, resource ceilings and replay-safe identity.
- Enforce through the tool gateway and OS sandbox/kernel boundary; unit tests alone do not prove enforcement.
