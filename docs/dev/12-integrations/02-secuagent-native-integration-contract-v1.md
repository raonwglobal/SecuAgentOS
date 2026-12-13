# SecuAgent Native Integration Contract v1

## Product boundary

SecuAgent is a separately developed, versioned security application. SecuAgentOS owns system authority and execution boundaries; SecuAgent owns its Sentinel, Defender, Insight, Report, application workflows, domain data, RAG indexes, and application configuration.

## Execution modes

- **Standalone:** SecuAgent runs on a supported general-purpose Linux host with its own compatible providers.
- **Development:** SecuAgent uses SDK interfaces and deterministic mocks; no OS privilege is implied.
- **Native OS:** SecuAgent is installed as a verified package and receives OS services through authenticated, versioned contracts.

Domain logic and contract tests should be shared across modes. Provider implementations may differ, but security decisions must not become more permissive in Standalone or Development mode.

## OS-owned authorities

- Identity and authenticated service principals
- Final policy and risk decisions
- Capability grants and revocation
- Agent lifecycle and execution state
- Package trust and installation state
- Tool Gateway and external tool execution
- OS audit, health, resource management and recovery

## SecuAgent-owned responsibilities

- Sentinel detection and threat intelligence logic
- Defender response planning and orchestration (never final execution authority)
- Insight analysis, RAG and application knowledge
- Report generation and presentation
- Application APIs/UI, data stores, workflows and configuration

## Versioned service contracts

Native integration must expose versioned interfaces for identity, capabilities, policy decisions, event publish/subscribe, Tool Gateway requests, audit append, service discovery, secret retrieval, health and lifecycle. Each request carries authenticated service identity, contract version, request/correlation ID, deadline, and typed result/error.

## Required integration gates

- A package manifest requests capabilities; it does not grant them.
- OS policy is evaluated at execution time, not only when a task is planned.
- Defender response actions are denied on missing policy, identity, approval, or gateway connectivity.
- SecuAgent application data remains separately owned and is not migrated into OS core stores by default.
- Package disable/quarantine immediately revokes execution and tool access.
- Upgrade is staged, health-checked, and reversible; the last known-good version is retained.
- No direct access to kernel policy, trust roots, OS audit storage, or privileged credentials.

## Acceptance tests

Package signature and manifest verification; install/disable/uninstall; authenticated service identity; capability denial; policy denial; event delivery/replay; tool execution through gateway; audit correlation; data isolation; health failure; reboot recovery; upgrade rollback; and compatibility across supported contract versions.
