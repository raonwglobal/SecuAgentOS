# OS Sandbox Runner v1

## Status

The systemd-backed execution adapter, Package Manager execution hook, VM image provisioning, and QEMU integration contract are implemented in the development branch. The adapter is fail-closed and is not a general-purpose container runtime. Production readiness remains gated on a successful QEMU negative-isolation test and supported-host verification.

## Execution boundary

- Package activation stores an install root constrained beneath the configured package store.
- PackageManager executes only ACTIVATED packages and requires an injected OS sandbox runner.
- A package executable must be an absolute executable file contained inside the verified package root.
- Staged package trees are sealed to directory mode 0555 and file mode 0444/0555 (executable bit preserved, all write/special bits removed), so the per-run DynamicUser can read/execute but cannot modify package payloads. The package tree is also bind-mounted read-only; only a fresh per-run workspace is writable.
- Each transient unit receives a unique DynamicUser identity and systemd-managed RuntimeDirectory with mode 0700; concurrent package executions do not share a static UID.
- Commands are passed as argv with shell disabled. Environment variables are denied by default.
- The systemd service runs as the unique transient systemd DynamicUser identity per invocation.
- Network namespace isolation is enabled by default (`PrivateNetwork=yes`).
- The service applies NoNewPrivileges, an empty capability bounding set, strict system/home/kernel/device protections, namespace/proc restrictions, and CPU/memory/task/file-descriptor/runtime limits.
- The temporary workspace is removed on success, non-zero exit, timeout, and launch failure.
- Insufficient service-manager authority or unsupported systemd properties cause execution failure. There is no unsandboxed fallback.

## Image provisioning

Both Ubuntu cloud VM and Installer v2 provision:
- - `/opt/secuagentos/packages` as root-owned package store root.

## Integration and remaining gates

- PackageManager now binds an installed package root to the package record and routes execution through the injected sandbox runner. The `create_os_package_manager` factory wires the systemd runner as the OS default. `PublisherTrustVerifier` adapts the OS-owned Ed25519 trust store to PackageManager manifest verification, including publisher/package scope and artifact digest binding.
- Shirudo response adapters have an explicit registration helper for ToolGateway; authorization, package tool declaration, capability, policy, approval, and audit checks remain enforced by ToolGateway.
- A QEMU VM integration test attempts to write outside the workspace and package tree and verifies a distinct network namespace.
- The CI integration test must pass before claiming the OS sandbox works on the Ubuntu VM. It does not establish coverage across other kernels, systemd versions, or Proxmox host configurations.
- Root-owned package storage, trusted publisher keys, signed manifests, and service-manager authority remain deployment prerequisites.
- Candidate and immutable evaluator execution must both be isolated before enabling self-improvement experiments in production.

## Security status

Do not label this sandbox production-ready until the negative isolation tests pass on the target Ubuntu VM and the supported Proxmox host matrix. A passing mocked unit test alone is not evidence of kernel-level isolation.
