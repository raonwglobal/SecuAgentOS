# OS Sandbox Runner v1

## Status

Implemented as an opt-in systemd-run service-backed execution adapter with unit tests. It is not enabled as the default package execution path until the target image provisions the dedicated service account, systemd policy, and VM integration tests.

## Execution boundary

- A package executable must be an absolute executable file contained inside the verified package root.
- The package tree is mounted read-only; only a newly created per-run workspace is writable.
- Commands are passed as an argv array with shell disabled; no shell interpolation is performed.
- Environment variables are denied by default. Only explicitly allowlisted keys may be passed.
- The systemd service runs as the dedicated unprivileged secuagent-sandbox account.
- Network namespace isolation is enabled by default (PrivateNetwork=yes).
- The service applies NoNewPrivileges, empty capability bounding set, strict system/home/kernel/device protections, and CPU/memory/task/file-descriptor/runtime limits.
- The temporary workspace is removed on success, non-zero exit, timeout, and launch failure.
- Missing systemd, missing user, insufficient service-manager authority, or unsupported systemd properties cause execution failure. There is no unsandboxed fallback.

## Current limitations

This adapter does not yet provision the secuagent-sandbox account or wire PackageManager/ToolGateway to it. It does not prove kernel-level isolation on every supported distribution. The systemd-run properties and namespace behavior must be verified in the built Ubuntu VM and each supported Proxmox host. Root-owned package storage and trust-store permissions remain deployment prerequisites.

## Next integration gates

1. Provision the dedicated UID/GID and protected workspace root in the Ubuntu image and installer.
2. Add a QEMU VM integration test that inspects the transient unit properties and attempts forbidden filesystem, device, network, privilege, and resource operations.
3. Bind package activation to the sandbox runner; fail closed if the runner is unavailable.
4. Route Shirudo response tools through ToolGateway and the same package capability/policy boundary.
5. Keep candidate evaluation disabled until both candidate and immutable evaluator execute in isolated disposable sandboxes.
6. Do not label the sandbox production-ready until negative isolation tests pass on the target kernel/systemd versions.
