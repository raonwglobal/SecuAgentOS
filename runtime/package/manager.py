"""Minimal package manager and sandbox contract for SecuAgentOS."""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from datetime import datetime
from typing import Mapping, Protocol, Sequence
import hmac

from runtime.agent.artifact_integrity import package_tree_sha256

class PackageState(str, Enum):
    DISCOVERED = "DISCOVERED"
    VERIFIED = "VERIFIED"
    STAGED = "STAGED"
    INSTALLED = "INSTALLED"
    ACTIVATED = "ACTIVATED"
    DISABLED = "DISABLED"
    REJECTED = "REJECTED"
    QUARANTINED = "QUARANTINED"
    FAILED = "FAILED"
    ROLLBACK = "ROLLBACK"

@dataclass(frozen=True)
class PackageManifest:
    name: str
    version: str
    package_type: str
    runtime_min: str
    capabilities: frozenset[str] = frozenset()
    permissions: frozenset[str] = frozenset()
    tools: frozenset[str] = frozenset()
    resources: Mapping[str, str] = field(default_factory=dict)
    network: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    publisher: str | None = None
    signature: str | None = None
    artifact_digest: str | None = None
    signing_key_id: str | None = None

@dataclass
class PackageRecord:
    manifest: PackageManifest
    state: PackageState = PackageState.DISCOVERED
    install_root: Path | None = None
    installed_tree_digest: str | None = None

@dataclass(frozen=True)
class RecoveryApproval:
    """Approval identity plus opaque credential issued by a trusted identity service."""
    approver_id: str
    credential: str

class TrustVerifier(Protocol):
    def verify(self, manifest: PackageManifest) -> bool: ...

class RuntimeCompatibility(Protocol):
    def compatible(self, minimum_version: str) -> bool: ...

class PackageAudit(Protocol):
    def append(self, record: Mapping[str, object]) -> None: ...

class RecoveryApprovalVerifier(Protocol):
    """Verifies an opaque approval credential and its package/reason scope."""
    def verify(self, approval: RecoveryApproval, package_name: str, reason: str) -> bool: ...

class PublisherTrustStoreProtocol(Protocol):
    def verify(self, *, key_id: str, publisher: str, package_id: str,
               artifact_digest: str, signature_b64: str, now: datetime | None = None) -> bool: ...

class PublisherTrustVerifier:
    """Adapt the OS-owned Ed25519 publisher trust store to PackageManager."""
    def __init__(self, trust_store: PublisherTrustStoreProtocol) -> None:
        self._trust_store = trust_store

    def verify(self, manifest: PackageManifest) -> bool:
        if not all((manifest.publisher, manifest.signing_key_id,
                    manifest.artifact_digest, manifest.signature)):
            return False
        return self._trust_store.verify(
            key_id=manifest.signing_key_id,
            publisher=manifest.publisher,
            package_id=manifest.name,
            artifact_digest=manifest.artifact_digest,
            signature_b64=manifest.signature,
        )

class PackageExecutionSandbox(Protocol):
    def run(self, argv: Sequence[str], *, package_root: str | Path,
            timeout_seconds: int | None = None, environment: Mapping[str, str] | None = None) -> object: ...

class PackageSandbox:
    def context(self, manifest: PackageManifest) -> Mapping[str, object]:
        return {
            "capabilities": manifest.capabilities,
            "permissions": manifest.permissions,
            "tools": manifest.tools,
            "resources": dict(manifest.resources),
            "network": dict(manifest.network),
        }

class PackageManager:
    def __init__(
        self, trust: TrustVerifier, runtime: RuntimeCompatibility, audit: PackageAudit,
        recovery_approval_verifier: RecoveryApprovalVerifier | None = None,
        sandbox_runner: PackageExecutionSandbox | None = None,
        package_store_root: str | Path = "/opt/secuagentos/packages",
    ) -> None:
        self._trust, self._runtime, self._audit = trust, runtime, audit
        self._recovery_approval_verifier = recovery_approval_verifier
        self._sandbox_runner = sandbox_runner
        self._package_store_root = Path(package_store_root).resolve()
        self._packages: dict[str, PackageRecord] = {}

    def discover(self, manifest: PackageManifest) -> PackageRecord:
        if manifest.name in self._packages:
            raise ValueError("package_already_discovered")
        record = PackageRecord(manifest)
        self._packages[manifest.name] = record
        self._audit.append({"package": manifest.name, "state": record.state.value, "event": "discover"})
        return record

    def verify(self, name: str) -> PackageRecord:
        record = self._packages[name]
        if record.state is PackageState.QUARANTINED:
            raise RuntimeError("package_quarantined_requires_recovery")
        if not self._trust.verify(record.manifest):
            record.state = PackageState.REJECTED
            self._audit.append({"package": name, "state": record.state.value, "event": "verify_failed"})
            return record
        if not self._runtime.compatible(record.manifest.runtime_min):
            record.state = PackageState.REJECTED
            self._audit.append({"package": name, "state": record.state.value, "event": "runtime_incompatible"})
            return record
        record.state = PackageState.VERIFIED
        self._audit.append({"package": name, "state": record.state.value, "event": "verified"})
        return record

    def stage(self, name: str) -> PackageRecord:
        record = self._packages[name]; self._require(record, PackageState.VERIFIED)
        record.state = PackageState.STAGED
        self._audit.append({"package": name, "state": record.state.value, "event": "stage"})
        return record

    def install(self, name: str, package_root: str | Path | None = None) -> PackageRecord:
        record = self._packages[name]; self._require(record, PackageState.STAGED)
        if package_root is not None:
            candidate = Path(package_root)
            if candidate.is_symlink():
                raise ValueError("package_install_root_must_not_be_symlink")
            resolved = candidate.resolve(strict=True)
            if not resolved.is_dir():
                raise ValueError("package_install_root_must_be_directory")
            try:
                resolved.relative_to(self._package_store_root)
            except ValueError as exc:
                raise ValueError("package_install_root_outside_store") from exc
            try:
                tree_digest = package_tree_sha256(resolved)
            except (OSError, ValueError) as exc:
                raise ValueError("package_install_tree_invalid") from exc
            record.install_root = resolved
            record.installed_tree_digest = tree_digest
        record.state = PackageState.INSTALLED
        self._audit.append({"package": name, "state": record.state.value, "event": "install"})
        return record

    def activate(self, name: str) -> PackageRecord:
        record = self._packages[name]; self._require(record, PackageState.INSTALLED)
        record.state = PackageState.ACTIVATED
        self._audit.append({"package": name, "state": record.state.value, "event": "activate"})
        return record

    def disable(self, name: str) -> PackageRecord:
        record = self._packages[name]
        if record.state not in (PackageState.ACTIVATED, PackageState.DISABLED):
            raise RuntimeError("package_not_active")
        record.state = PackageState.DISABLED
        self._audit.append({"package": name, "state": record.state.value, "event": "disable"})
        return record

    def quarantine(self, name: str, reason: str = "security_review") -> PackageRecord:
        """Immediately revoke execution by quarantining an active package."""
        record = self._packages[name]
        if record.state not in (PackageState.ACTIVATED, PackageState.QUARANTINED):
            raise RuntimeError("package_not_active")
        record.state = PackageState.QUARANTINED
        self._audit.append({
            "package": name,
            "state": record.state.value,
            "event": "quarantine",
            "reason": reason,
        })
        return record

    def recover_quarantined(
        self, name: str, approval: RecoveryApproval, reason: str
    ) -> PackageRecord:
        """Re-verify an explicitly approved quarantined package without activating it."""
        record = self._packages[name]
        if record.state is not PackageState.QUARANTINED:
            raise RuntimeError("package_not_quarantined")
        if not approval.approver_id.strip() or not approval.credential.strip() or not reason.strip():
            raise ValueError("recovery_approval_and_reason_required")

        # The opaque credential must be verified by a trusted identity/approval service.
        # Never treat a caller-provided approver name as authentication.
        verifier = self._recovery_approval_verifier
        try:
            authorized = verifier is not None and verifier.verify(
                approval, name, reason
            ) is True
        except Exception:
            authorized = False
        if not authorized:
            self._audit.append({
                "package": name, "state": record.state.value,
                "event": "quarantine_recovery_denied", "reason": reason,
                "approved_by": approval.approver_id, "failure": "approver_not_authorized",
            })
            raise PermissionError("recovery_approver_not_authorized")

        if not self._trust.verify(record.manifest):
            self._audit.append({
                "package": name, "state": record.state.value,
                "event": "quarantine_recovery_failed", "reason": reason,
                "approved_by": approval.approver_id, "failure": "trust_verification_failed",
            })
            raise PermissionError("trust_verification_failed")
        if not self._runtime.compatible(record.manifest.runtime_min):
            self._audit.append({
                "package": name, "state": record.state.value,
                "event": "quarantine_recovery_failed", "reason": reason,
                "approved_by": approval.approver_id, "failure": "runtime_incompatible",
            })
            raise PermissionError("runtime_incompatible")

        record.state = PackageState.VERIFIED
        self._audit.append({
            "package": name, "state": record.state.value,
            "event": "quarantine_recovery_approved", "reason": reason,
            "approved_by": approval.approver_id,
        })
        return record

    def execute(self, name: str, argv: Sequence[str], *, timeout_seconds: int | None = None,
                environment: Mapping[str, str] | None = None) -> object:
        record = self._packages[name]
        self._require(record, PackageState.ACTIVATED)
        if self._sandbox_runner is None:
            self._audit.append({"package": name, "event": "execution_denied", "reason": "os_sandbox_unavailable"})
            raise RuntimeError("os_sandbox_unavailable")
        if record.install_root is None:
            self._audit.append({"package": name, "event": "execution_denied", "reason": "package_install_root_unavailable"})
            raise RuntimeError("package_install_root_unavailable")
        try:
            current_tree_digest = package_tree_sha256(record.install_root)
        except (OSError, ValueError):
            current_tree_digest = None
        expected_tree_digest = record.installed_tree_digest
        if (not expected_tree_digest or not current_tree_digest
                or not hmac.compare_digest(current_tree_digest, expected_tree_digest)):
            record.state = PackageState.QUARANTINED
            self._audit.append({
                "package": name,
                "state": record.state.value,
                "event": "package_integrity_failure",
                "reason": "tree_scan_failed" if current_tree_digest is None else "tree_digest_mismatch",
                "expected_tree_digest": expected_tree_digest,
                "actual_tree_digest": current_tree_digest,
            })
            raise PermissionError("package_integrity_mismatch")
        try:
            result = self._sandbox_runner.run(
                argv, package_root=record.install_root,
                timeout_seconds=timeout_seconds, environment=environment,
            )
        except Exception as exc:
            self._audit.append({"package": name, "event": "execution_failed", "error_type": type(exc).__name__})
            raise
        self._audit.append({
            "package": name, "event": "execution_completed",
            "returncode": getattr(result, "returncode", None),
        })
        return result

    def get(self, name: str) -> PackageRecord:
        return self._packages[name]

    def sandbox_context(self, name: str) -> Mapping[str, object]:
        record = self._packages[name]
        self._require(record, PackageState.INSTALLED, PackageState.ACTIVATED)
        return PackageSandbox().context(record.manifest)

    @staticmethod
    def _require(record: PackageRecord, *states: PackageState) -> None:
        if record.state not in states:
            raise PermissionError(f"invalid_package_state:{record.state.value}")
