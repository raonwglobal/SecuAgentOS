"""Atomic, digest-bound promotion of verified package archives into the OS store."""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import uuid
from pathlib import Path

from runtime.agent.safe_staging import safe_extract_tar
from runtime.package.manager import PackageManager, PackageManifest, PackageState

_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_COMPONENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()


def _remove_sealed_tree(path: Path) -> None:
    """Restore owner write access before removing a read-only staged tree."""
    if not path.exists():
        return
    for current, directories, _files in os.walk(path, topdown=False):
        for directory in directories:
            try:
                (Path(current) / directory).chmod(0o700)
            except OSError:
                pass
        try:
            Path(current).chmod(0o700)
        except OSError:
            pass
    shutil.rmtree(path, ignore_errors=True)


class PackageDeploymentCoordinator:
    """Verify, safely extract, and atomically promote one signed package archive.

    The archive digest is checked against the signed manifest before extraction.
    Extraction occurs below the package store on the same filesystem, allowing
    os.rename to publish the complete sealed tree atomically without overwriting
    an existing version. PackageManager remains the lifecycle and trust authority.
    """

    def __init__(self, manager: PackageManager, package_store_root: str | Path) -> None:
        self._manager = manager
        self._store = Path(package_store_root).resolve()
        self._store.mkdir(parents=True, exist_ok=True)

    def deploy(
        self,
        manifest: PackageManifest,
        archive_path: str | Path,
        *,
        activate: bool = False,
    ) -> Path:
        if not _COMPONENT.fullmatch(manifest.name) or not _COMPONENT.fullmatch(manifest.version):
            raise ValueError("package_identity_path_unsafe")
        if not isinstance(manifest.artifact_digest, str) or not _DIGEST.fullmatch(manifest.artifact_digest):
            raise ValueError("package_artifact_digest_required")

        archive = Path(archive_path).resolve(strict=True)
        if not archive.is_file():
            raise ValueError("package_archive_must_be_file")
        if sha256_file(archive) != manifest.artifact_digest:
            raise PermissionError("package_artifact_digest_mismatch")

        self._manager.discover(manifest)
        if self._manager.verify(manifest.name).state is not PackageState.VERIFIED:
            raise PermissionError("package_trust_or_runtime_verification_failed")
        self._manager.stage(manifest.name)

        package_parent = self._store / manifest.name
        package_parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        package_parent_resolved = package_parent.resolve(strict=True)
        try:
            package_parent_resolved.relative_to(self._store)
        except ValueError as exc:
            raise PermissionError("package_store_path_escape") from exc

        final = package_parent_resolved / manifest.version
        if final.exists():
            raise FileExistsError("package_version_already_installed")

        staging_parent = self._store / ".staging"
        staging_parent.mkdir(mode=0o700, exist_ok=True)
        if staging_parent.is_symlink() or staging_parent.resolve() != staging_parent:
            raise PermissionError("package_staging_path_unsafe")
        staged = staging_parent / uuid.uuid4().hex
        promoted = False
        try:
            safe_extract_tar(archive, staged)
            # The staged tree is sealed read-only by safe_extract_tar. Rename is
            # atomic because staging and destination are both on package-store FS.
            os.rename(staged, final)
            promoted = True
            self._manager.install(manifest.name, package_root=final)
            if activate:
                self._manager.activate(manifest.name)
            return final
        except Exception:
            if promoted:
                # Only remove the path created by this invocation; never replace
                # or recursively clean a pre-existing package version.
                _remove_sealed_tree(final)
            raise
        finally:
            _remove_sealed_tree(staged)
            try:
                staging_parent.rmdir()
            except OSError:
                pass
