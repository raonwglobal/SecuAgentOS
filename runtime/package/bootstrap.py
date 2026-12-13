"""Trusted OS package-manager factory with mandatory systemd sandbox execution."""
from __future__ import annotations

from pathlib import Path

from runtime.agent.os_sandbox import SandboxLimits, SystemdSandboxRunner
from .manager import (
    PackageManager,
    PackageAudit,
    RecoveryApprovalVerifier,
    RuntimeCompatibility,
    TrustVerifier,
)


def create_os_package_manager(
    trust: TrustVerifier,
    runtime: RuntimeCompatibility,
    audit: PackageAudit,
    *,
    recovery_approval_verifier: RecoveryApprovalVerifier | None = None,
    package_store_root: str | Path = "/opt/secuagentos/packages",
    systemd_run: str = "/usr/bin/systemd-run",
    limits: SandboxLimits = SandboxLimits(),
) -> PackageManager:
    """Build the OS-managed package manager with no unsandboxed execution path."""
    runner = SystemdSandboxRunner(systemd_run=systemd_run, limits=limits)
    return PackageManager(
        trust,
        runtime,
        audit,
        recovery_approval_verifier=recovery_approval_verifier,
        sandbox_runner=runner,
        package_store_root=package_store_root,
    )
