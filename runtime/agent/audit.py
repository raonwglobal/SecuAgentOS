"""Local tamper-evident JSONL audit records for the agent runtime MVP.

This is not a secure log service: filesystem ownership, rotation, remote anchoring,
and kernel-backed integrity still belong to the OS deployment layer.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
from threading import Lock
from typing import Mapping, Any

GENESIS = "0" * 64

class AuditLog:
    """Append records with a SHA-256 chain; validate the chain on read/append."""
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._lock = Lock()

    @staticmethod
    def _canonical(record: Mapping[str, Any]) -> bytes:
        return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

    def append(self, record: Mapping[str, Any]) -> dict[str, Any]:
        if "hash" in record or "prev_hash" in record:
            raise ValueError("reserved_audit_fields")
        with self._lock:
            previous = self.verify()
            entry = dict(record)
            entry["prev_hash"] = previous
            entry["hash"] = hashlib.sha256(self._canonical(entry)).hexdigest()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # Ensure private permissions on newly created files (subject to umask).
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                os.write(fd, self._canonical(entry) + b"\n")
                os.fsync(fd)
            finally:
                os.close(fd)
            return entry

    def verify(self) -> str:
        if not self.path.exists():
            return GENESIS
        previous = GENESIS
        with self.path.open("rb") as stream:
            for line_no, raw in enumerate(stream, 1):
                if not raw.endswith(b"\n"):
                    raise ValueError(f"audit_truncated_line:{line_no}")
                try:
                    entry = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"audit_invalid_json:{line_no}") from exc
                if not isinstance(entry, dict) or entry.get("prev_hash") != previous:
                    raise ValueError(f"audit_chain_mismatch:{line_no}")
                claimed = entry.get("hash")
                unhashed = dict(entry)
                unhashed.pop("hash", None)
                calculated = hashlib.sha256(self._canonical(unhashed)).hexdigest()
                if not isinstance(claimed, str) or claimed != calculated:
                    raise ValueError(f"audit_hash_mismatch:{line_no}")
                previous = claimed
        return previous
