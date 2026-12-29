import pytest
from runtime.package.manager import PackageManager, PackageManifest, PackageState, RecoveryApproval
from kernel.security.control import MemoryAuditSink
import base64
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from runtime.agent.publisher_trust import PublisherTrustStore
from runtime.package.manager import PublisherTrustVerifier

class Trust:
    def __init__(self, valid=True): self.valid = valid
    def verify(self, manifest): return self.valid

class Runtime:
    def __init__(self, compatible=True): self.value = compatible
    def compatible(self, minimum_version): return self.value

class ApprovalVerifier:
    def __init__(self, valid=True): self.valid = valid
    def verify(self, approval, package_name, reason):
        return (self.valid and approval.credential == "trusted-token"
                and approval.approver_id == "security-reviewer"
                and package_name == "secuagent" and bool(reason.strip()))


def approval(credential="trusted-token"):
    return RecoveryApproval("security-reviewer", credential)

def manifest():
    return PackageManifest("secuagent", "1.0.0", "security-application", "0.5.0", frozenset({"threat.detect", "incident.analyze"}), frozenset({"event.read"}), frozenset({"siem.query"}), {"cpu":"2","memory":"4Gi"}, {"allowed":("siem.internal",)}, "raonwglobal", "test-signature")

def manager(trust=True, compatible=True): return PackageManager(Trust(trust), Runtime(compatible), MemoryAuditSink())

def test_valid_package_lifecycle():
    pm=manager(); assert pm.discover(manifest()).state is PackageState.DISCOVERED
    assert pm.verify("secuagent").state is PackageState.VERIFIED
    assert pm.stage("secuagent").state is PackageState.STAGED
    assert pm.install("secuagent").state is PackageState.INSTALLED
    assert pm.activate("secuagent").state is PackageState.ACTIVATED

def test_untrusted_package_cannot_activate():
    pm=manager(False); pm.discover(manifest()); assert pm.verify("secuagent").state is PackageState.REJECTED

def test_incompatible_package_rejected():
    pm=manager(True, False); pm.discover(manifest()); assert pm.verify("secuagent").state is PackageState.REJECTED

def test_activation_requires_install():
    pm=manager(); pm.discover(manifest()); pm.verify("secuagent")
    try: pm.activate("secuagent")
    except PermissionError: pass
    else: raise AssertionError("activation must require install")

def test_sandbox_exposes_only_declared_contract():
    pm=manager(); pm.discover(manifest()); pm.verify("secuagent"); pm.stage("secuagent"); pm.install("secuagent")
    context=pm.sandbox_context("secuagent")
    assert context["capabilities"] == frozenset({"threat.detect","incident.analyze"})
    assert context["tools"] == frozenset({"siem.query"})
    assert context["resources"]["memory"] == "4Gi"

def test_quarantine_revokes_package_activation_and_is_audited():
    audit = MemoryAuditSink()
    pm = PackageManager(Trust(), Runtime(), audit)
    pm.discover(manifest())
    pm.verify("secuagent")
    pm.stage("secuagent")
    pm.install("secuagent")
    pm.activate("secuagent")

    record = pm.quarantine("secuagent", reason="integrity_alert")
    assert record.state is PackageState.QUARANTINED
    assert audit.records[-1]["event"] == "quarantine"
    assert audit.records[-1]["reason"] == "integrity_alert"

    try:
        pm.sandbox_context("secuagent")
    except PermissionError as exc:
        assert str(exc) == "invalid_package_state:QUARANTINED"
    else:
        raise AssertionError("quarantined package must not expose sandbox context")


def test_quarantine_rejects_package_that_was_never_active():
    pm = manager()
    pm.discover(manifest())
    try:
        pm.quarantine("secuagent", reason="unexpected_state")
    except RuntimeError as exc:
        assert str(exc) == "package_not_active"
    else:
        raise AssertionError("inactive package cannot be quarantined as active")

def test_quarantined_package_requires_explicit_recovery_and_fresh_verification():
    trust = Trust()
    runtime = Runtime()
    audit = MemoryAuditSink()
    pm = PackageManager(trust, runtime, audit, recovery_approval_verifier=ApprovalVerifier())
    pm.discover(manifest())
    pm.verify("secuagent")
    pm.stage("secuagent")
    pm.install("secuagent")
    pm.activate("secuagent")
    pm.quarantine("secuagent", reason="integrity_alert")

    try:
        pm.verify("secuagent")
    except RuntimeError as exc:
        assert str(exc) == "package_quarantined_requires_recovery"
    else:
        raise AssertionError("ordinary verification must not bypass quarantine")

    trust.valid = False
    try:
        pm.recover_quarantined("secuagent", approval=approval(), reason="review")
    except PermissionError as exc:
        assert str(exc) == "trust_verification_failed"
    else:
        raise AssertionError("untrusted package must not recover")
    assert pm.get("secuagent").state is PackageState.QUARANTINED
    assert audit.records[-1]["event"] == "quarantine_recovery_failed"

    trust.valid = True
    recovered = pm.recover_quarantined(
        "secuagent", approval=approval(), reason="integrity-cleared"
    )
    assert recovered.state is PackageState.VERIFIED
    assert audit.records[-1]["event"] == "quarantine_recovery_approved"
    assert audit.records[-1]["approved_by"] == "security-reviewer"

    try:
        pm.recover_quarantined("secuagent", approval=RecoveryApproval("reviewer", "trusted-token"), reason="again")
    except RuntimeError as exc:
        assert str(exc) == "package_not_quarantined"
    else:
        raise AssertionError("recovery must only apply to quarantined packages")



def test_quarantine_recovery_fails_closed_without_approver_policy():
    pm = manager()
    pm.discover(manifest())
    pm.verify("secuagent")
    pm.stage("secuagent")
    pm.install("secuagent")
    pm.activate("secuagent")
    pm.quarantine("secuagent")

    try:
        pm.recover_quarantined("secuagent", approval=approval(), reason="review")
    except PermissionError as exc:
        assert str(exc) == "recovery_approver_not_authorized"
    else:
        raise AssertionError("missing approval policy must deny recovery")
    assert pm.get("secuagent").state is PackageState.QUARANTINED


def test_quarantine_recovery_rejects_unauthorized_approver():
    audit = MemoryAuditSink()
    pm = PackageManager(Trust(), Runtime(), audit, recovery_approval_verifier=ApprovalVerifier(valid=False))
    pm.discover(manifest())
    pm.verify("secuagent")
    pm.stage("secuagent")
    pm.install("secuagent")
    pm.activate("secuagent")
    pm.quarantine("secuagent")

    try:
        pm.recover_quarantined("secuagent", approval=approval(), reason="review")
    except PermissionError as exc:
        assert str(exc) == "recovery_approver_not_authorized"
    else:
        raise AssertionError("unauthorized approver must be denied")
    assert pm.get("secuagent").state is PackageState.QUARANTINED
    assert audit.records[-1]["event"] == "quarantine_recovery_denied"



def test_quarantine_recovery_rejects_invalid_approval_credential():
    audit = MemoryAuditSink()
    pm = PackageManager(Trust(), Runtime(), audit, recovery_approval_verifier=ApprovalVerifier())
    pm.discover(manifest())
    pm.verify("secuagent")
    pm.stage("secuagent")
    pm.install("secuagent")
    pm.activate("secuagent")
    pm.quarantine("secuagent")
    try:
        pm.recover_quarantined("secuagent", approval=approval("forged-token"), reason="review")
    except PermissionError as exc:
        assert str(exc) == "recovery_approver_not_authorized"
    else:
        raise AssertionError("invalid credential must be denied")
    assert pm.get("secuagent").state is PackageState.QUARANTINED
    assert "credential" not in audit.records[-1]


def test_quarantine_recovery_requires_auditable_approval_fields():
    pm = manager()
    pm.discover(manifest())
    pm.verify("secuagent")
    pm.stage("secuagent")
    pm.install("secuagent")
    pm.activate("secuagent")
    pm.quarantine("secuagent")
    for approver, reason in (("", "review"), ("reviewer", "  ")):
        try:
            pm.recover_quarantined("secuagent", approval=RecoveryApproval(approver, "trusted-token"), reason=reason)
        except ValueError as exc:
            assert str(exc) == "recovery_approval_and_reason_required"
        else:
            raise AssertionError("recovery requires approver and reason")



class FakeSandbox:
    def __init__(self): self.calls = []
    def run(self, argv, *, package_root, timeout_seconds=None, environment=None):
        self.calls.append((tuple(argv), package_root, timeout_seconds, environment))
        return type("Result", (), {"returncode": 0})()


def test_package_execution_requires_activation_and_uses_os_sandbox(tmp_path):
    store = tmp_path / "packages"
    package_root = store / "secuagent"
    package_root.mkdir(parents=True)
    executable = package_root / "agent"
    executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    executable.chmod(0o755)
    sandbox = FakeSandbox()
    audit = MemoryAuditSink()
    pm = PackageManager(Trust(), Runtime(), audit, sandbox_runner=sandbox, package_store_root=store)
    pm.discover(manifest()); pm.verify("secuagent"); pm.stage("secuagent")
    pm.install("secuagent", package_root=package_root)
    with pytest.raises(PermissionError, match="invalid_package_state:INSTALLED"):
        pm.execute("secuagent", [str(executable)])
    pm.activate("secuagent")
    result = pm.execute("secuagent", [str(executable)], timeout_seconds=30)
    assert result.returncode == 0
    assert sandbox.calls[0][1] == package_root.resolve()
    assert audit.records[-1]["event"] == "execution_completed"


def test_package_execution_fails_closed_without_sandbox_or_managed_root(tmp_path):
    store = tmp_path / "packages"
    package_root = store / "secuagent"
    package_root.mkdir(parents=True)
    pm = PackageManager(Trust(), Runtime(), MemoryAuditSink(), package_store_root=store)
    pm.discover(manifest()); pm.verify("secuagent"); pm.stage("secuagent")
    pm.install("secuagent", package_root=package_root); pm.activate("secuagent")
    with pytest.raises(RuntimeError, match="os_sandbox_unavailable"):
        pm.execute("secuagent", ["/bin/true"])

    sandbox = FakeSandbox()
    pm2 = PackageManager(Trust(), Runtime(), MemoryAuditSink(), sandbox_runner=sandbox, package_store_root=store)
    pm2.discover(manifest()); pm2.verify("secuagent"); pm2.stage("secuagent")
    pm2.install("secuagent"); pm2.activate("secuagent")
    with pytest.raises(RuntimeError, match="package_install_root_unavailable"):
        pm2.execute("secuagent", ["/bin/true"])


def test_package_install_rejects_path_outside_managed_store(tmp_path):
    store = tmp_path / "packages"; store.mkdir()
    outside = tmp_path / "outside"; outside.mkdir()
    pm = PackageManager(Trust(), Runtime(), MemoryAuditSink(), package_store_root=store)
    pm.discover(manifest()); pm.verify("secuagent"); pm.stage("secuagent")
    with pytest.raises(ValueError, match="package_install_root_outside_store"):
        pm.install("secuagent", package_root=outside)


def test_os_package_manager_factory_binds_systemd_sandbox(tmp_path):
    from runtime.package.bootstrap import create_os_package_manager
    from runtime.agent.os_sandbox import SystemdSandboxRunner
    pm = create_os_package_manager(
        Trust(), Runtime(), MemoryAuditSink(),
        systemd_run="/usr/bin/systemd-run", package_store_root=tmp_path / "packages",
    )
    assert isinstance(pm._sandbox_runner, SystemdSandboxRunner)
    assert pm._package_store_root == (tmp_path / "packages").resolve()


def test_package_manager_trust_verifier_uses_scoped_ed25519_publisher_key():
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    digest = "sha256:" + "a" * 64
    signature = base64.b64encode(private.sign(digest.encode("ascii"))).decode("ascii")
    store = PublisherTrustStore({
        "publisher-key-1": {
            "publisher": "raonwglobal",
            "public_key": base64.b64encode(public).decode("ascii"),
            "allowed_packages": ["secuagent"],
        }
    })
    verifier = PublisherTrustVerifier(store)
    signed = PackageManifest(
        "secuagent", "1.0.0", "security-application", "0.5.0",
        publisher="raonwglobal", signature=signature,
        artifact_digest=digest, signing_key_id="publisher-key-1",
    )
    assert verifier.verify(signed)
    pm = PackageManager(verifier, Runtime(), MemoryAuditSink())
    pm.discover(signed)
    assert pm.verify("secuagent").state is PackageState.VERIFIED
    tampered = PackageManifest(
        "secuagent", "1.0.0", "security-application", "0.5.0",
        publisher="raonwglobal", signature=signature,
        artifact_digest="sha256:" + "b" * 64, signing_key_id="publisher-key-1",
    )
    assert not verifier.verify(tampered)
    pm_bad = PackageManager(verifier, Runtime(), MemoryAuditSink())
    pm_bad.discover(tampered)
    assert pm_bad.verify("secuagent").state is PackageState.REJECTED
    wrong_scope = PackageManifest(
        "other-package", "1.0.0", "security-application", "0.5.0",
        publisher="raonwglobal", signature=signature,
        artifact_digest=digest, signing_key_id="publisher-key-1",
    )
    assert not verifier.verify(wrong_scope)


@pytest.mark.parametrize("mutation", ["modify", "add", "delete", "symlink", "execute_bit"])
def test_package_execution_quarantines_tree_tampering_before_sandbox(tmp_path, mutation):
    store = tmp_path / "packages"
    package_root = store / "secuagent"
    package_root.mkdir(parents=True)
    executable = package_root / "agent"
    executable.write_text("#!/bin/sh\\nexit 0\\n", encoding="utf-8")
    executable.chmod(0o755)
    config = package_root / "config.json"
    config.write_text('{"mode":"safe"}', encoding="utf-8")

    sandbox = FakeSandbox()
    audit = MemoryAuditSink()
    pm = PackageManager(
        Trust(), Runtime(), audit,
        sandbox_runner=sandbox, package_store_root=store,
    )
    pm.discover(manifest()); pm.verify("secuagent"); pm.stage("secuagent")
    pm.install("secuagent", package_root=package_root)
    original_digest = pm.get("secuagent").installed_tree_digest
    assert original_digest and original_digest.startswith("sha256:")
    pm.activate("secuagent")

    if mutation == "modify":
        config.write_text('{"mode":"tampered"}', encoding="utf-8")
    elif mutation == "add":
        (package_root / "unexpected").write_text("added", encoding="utf-8")
    elif mutation == "delete":
        config.unlink()
    elif mutation == "symlink":
        outside = tmp_path / "outside"
        outside.write_text("outside", encoding="utf-8")
        (package_root / "linked").symlink_to(outside)
    elif mutation == "execute_bit":
        executable.chmod(0o644)

    with pytest.raises(PermissionError, match="package_integrity_mismatch"):
        pm.execute("secuagent", [str(executable)])

    assert pm.get("secuagent").state is PackageState.QUARANTINED
    assert sandbox.calls == []
    assert audit.records[-1]["event"] == "package_integrity_failure"
