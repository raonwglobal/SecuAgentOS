import hashlib
import io
import stat
import tarfile
import pytest
from kernel.security.control import MemoryAuditSink
from runtime.package.deployment import PackageDeploymentCoordinator
from runtime.package.manager import PackageManager, PackageManifest, PackageState


class Trust:
    def verify(self, manifest):
        return manifest.signature == "trusted"


class Runtime:
    def compatible(self, minimum_version):
        return minimum_version == "1.0"


def _archive(path, *, name="agent/run.sh", content=b"#!/bin/sh\nexit 0\n"):
    with tarfile.open(path, "w") as tar:
        info = tarfile.TarInfo(name)
        info.mode = 0o755
        info.size = len(content)
        tar.addfile(info, io.BytesIO(content))
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _manifest(digest):
    return PackageManifest(
        name="com.example.agent", version="1.2.3", package_type="agent",
        runtime_min="1.0", publisher="example", signature="trusted",
        artifact_digest=digest, signing_key_id="test-key",
    )


def test_deploy_promotes_digest_verified_tree_atomically_and_can_activate(tmp_path):
    store = tmp_path / "packages"
    archive = tmp_path / "agent.tar"
    digest = _archive(archive)
    manager = PackageManager(Trust(), Runtime(), MemoryAuditSink(), package_store_root=store)
    coordinator = PackageDeploymentCoordinator(manager, store)
    installed = coordinator.deploy(_manifest(digest), archive, activate=True)
    assert installed == store.resolve() / "com.example.agent" / "1.2.3"
    assert (installed / "agent" / "run.sh").read_bytes() == b"#!/bin/sh\nexit 0\n"
    assert stat.S_IMODE(installed.stat().st_mode) == 0o555
    assert stat.S_IMODE((installed / "agent").stat().st_mode) == 0o555
    assert stat.S_IMODE((installed / "agent" / "run.sh").stat().st_mode) == 0o555
    assert manager.get("com.example.agent").state is PackageState.ACTIVATED
    assert manager.get("com.example.agent").install_root == installed
    assert not list((store / ".staging").glob("*")) if (store / ".staging").exists() else True


def test_deploy_rejects_archive_digest_mismatch_before_package_discovery(tmp_path):
    store = tmp_path / "packages"
    archive = tmp_path / "agent.tar"
    _archive(archive)
    manager = PackageManager(Trust(), Runtime(), MemoryAuditSink(), package_store_root=store)
    coordinator = PackageDeploymentCoordinator(manager, store)
    with pytest.raises(PermissionError, match="package_artifact_digest_mismatch"):
        coordinator.deploy(_manifest("sha256:" + "0" * 64), archive)
    assert manager._packages == {}


def test_deploy_rejects_untrusted_manifest_without_promotion(tmp_path):
    store = tmp_path / "packages"
    archive = tmp_path / "agent.tar"
    digest = _archive(archive)
    manager = PackageManager(Trust(), Runtime(), MemoryAuditSink(), package_store_root=store)
    coordinator = PackageDeploymentCoordinator(manager, store)
    manifest = PackageManifest(**{**_manifest(digest).__dict__, "signature": "forged"})
    with pytest.raises(PermissionError, match="package_trust_or_runtime_verification_failed"):
        coordinator.deploy(manifest, archive)
    assert not (store / manifest.name).exists()


def test_deploy_never_overwrites_an_existing_version(tmp_path):
    store = tmp_path / "packages"
    archive = tmp_path / "agent.tar"
    digest = _archive(archive)
    manager = PackageManager(Trust(), Runtime(), MemoryAuditSink(), package_store_root=store)
    coordinator = PackageDeploymentCoordinator(manager, store)
    final = store / "com.example.agent" / "1.2.3"
    final.mkdir(parents=True)
    sentinel = final / "keep.txt"
    sentinel.write_text("existing", encoding="utf-8")
    with pytest.raises(FileExistsError, match="package_version_already_installed"):
        coordinator.deploy(_manifest(digest), archive)
    assert sentinel.read_text(encoding="utf-8") == "existing"


def test_deploy_rejects_path_like_package_identity(tmp_path):
    store = tmp_path / "packages"
    archive = tmp_path / "agent.tar"
    digest = _archive(archive)
    manager = PackageManager(Trust(), Runtime(), MemoryAuditSink(), package_store_root=store)
    coordinator = PackageDeploymentCoordinator(manager, store)
    manifest = PackageManifest(name="../escape", version="1.0", package_type="agent",
                               runtime_min="1.0", signature="trusted", artifact_digest=digest)
    with pytest.raises(ValueError, match="package_identity_path_unsafe"):
        coordinator.deploy(manifest, archive)
