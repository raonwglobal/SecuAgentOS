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
