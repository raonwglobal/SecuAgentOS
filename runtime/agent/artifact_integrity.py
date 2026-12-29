"""Artifact integrity helpers for extension package verification MVP."""
from __future__ import annotations

import hashlib
import hmac
import re
from pathlib import Path

_SHA256_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


def sha256_digest(path: str | Path) -> str:
    """Return artifact SHA-256 digest in manifest-compatible format."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as artifact:
        for chunk in iter(lambda: artifact.read(1024 * 1024), b""):
            digest.update(chunk)
    return f"sha256:{digest.hexdigest()}"


def verify_sha256(path: str | Path, expected: str) -> bool:
    """Verify a supplied SHA-256 digest; malformed values fail closed."""
    if not isinstance(expected, str) or not _SHA256_RE.fullmatch(expected):
        return False
    try:
        actual = sha256_digest(path)
    except OSError:
        return False
    return hmac.compare_digest(actual, expected)


def package_tree_sha256(root: str | Path) -> str:
    """Hash a package tree's paths, entry types, executable bits, and file bytes.

    Symlinks and non-regular filesystem objects are rejected. Directory write/read
    bits are intentionally excluded because deployment seals trees read-only;
    executable permission bits remain part of the identity.
    """
    import json
    import os
    import stat

    root_path = Path(root)
    root_stat = root_path.lstat()
    if not stat.S_ISDIR(root_stat.st_mode):
        raise ValueError("package_tree_root_must_be_directory")

    entries: list[dict[str, object]] = [{
        "path": ".",
        "type": "directory",
        "execute": stat.S_IMODE(root_stat.st_mode) & 0o111,
    }]

    def walk_error(error: OSError) -> None:
        raise error

    for current, directories, files in os.walk(
        root_path, topdown=True, followlinks=False, onerror=walk_error
    ):
        directories.sort()
        files.sort()
        current_path = Path(current)

        for name in directories:
            entry_path = current_path / name
            entry_stat = entry_path.lstat()
            if not stat.S_ISDIR(entry_stat.st_mode):
                raise ValueError("package_tree_unsupported_entry")
            entries.append({
                "path": entry_path.relative_to(root_path).as_posix(),
                "type": "directory",
                "execute": stat.S_IMODE(entry_stat.st_mode) & 0o111,
            })

        for name in files:
            entry_path = current_path / name
            entry_stat = entry_path.lstat()
            if not stat.S_ISREG(entry_stat.st_mode):
                raise ValueError("package_tree_unsupported_entry")
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(entry_path, flags)
            try:
                opened_stat = os.fstat(descriptor)
                if (not stat.S_ISREG(opened_stat.st_mode)
                        or (opened_stat.st_dev, opened_stat.st_ino)
                        != (entry_stat.st_dev, entry_stat.st_ino)):
                    raise ValueError("package_tree_entry_changed_during_scan")
                content_digest = hashlib.sha256()
                with os.fdopen(descriptor, "rb", closefd=False) as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        content_digest.update(chunk)
            finally:
                os.close(descriptor)
            entries.append({
                "path": entry_path.relative_to(root_path).as_posix(),
                "type": "file",
                "execute": stat.S_IMODE(entry_stat.st_mode) & 0o111,
                "content": content_digest.hexdigest(),
            })

    canonical = json.dumps(
        sorted(entries, key=lambda item: str(item["path"])),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8", errors="strict")
    return "sha256:" + hashlib.sha256(canonical).hexdigest()
