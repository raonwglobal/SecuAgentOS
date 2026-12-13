"""OS-owned publisher trust and Ed25519 signature verification."""
from __future__ import annotations
import base64, json, re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

@dataclass(frozen=True)
class PublisherKey:
    key_id: str
    publisher: str
    public_key: bytes
    not_before: datetime | None = None
    not_after: datetime | None = None
    revoked: bool = False
    allowed_packages: tuple[str, ...] = ()

def _time(value: Any):
    if value is None: return None
    if not isinstance(value, str): raise ValueError("invalid_key_time")
    parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
    if parsed.tzinfo is None: raise ValueError("timezone_required")
    return parsed.astimezone(timezone.utc)

class PublisherTrustStore:
    """Immutable in-memory view; source file must be protected by the OS."""
    def __init__(self, records: Mapping[str, Mapping[str, Any]]):
        self._keys={}
        for key_id, r in records.items():
            if not isinstance(key_id,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}",key_id): raise ValueError("invalid_key_id")
            if not isinstance(r,Mapping): raise ValueError("invalid_key_record")
            try:
                pub=base64.b64decode(r["public_key"],validate=True)
                if len(pub)!=32: raise ValueError()
                packages=tuple(r.get("allowed_packages",()))
                if any(not isinstance(p,str) or not p for p in packages): raise ValueError()
                self._keys[key_id]=PublisherKey(key_id,str(r["publisher"]),pub,_time(r.get("not_before")),_time(r.get("not_after")),r.get("revoked",False) is True,packages)
            except (KeyError,TypeError,ValueError) as e: raise ValueError("invalid_key_record") from e
            if not self._keys[key_id].publisher: raise ValueError("invalid_key_record")

    @classmethod
    def from_json(cls,path):
        data=json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data,dict) or set(data)!={"keys"} or not isinstance(data["keys"],dict): raise ValueError("invalid_trust_store")
        return cls(data["keys"])

    def verify(self,*,key_id,publisher,package_id,artifact_digest,signature_b64,now=None):
        key=self._keys.get(key_id)
        current=now or datetime.now(timezone.utc)
        if key is None or key.revoked or key.publisher!=publisher or current.tzinfo is None: return False
        if key.not_before and current<key.not_before: return False
        if key.not_after and current>=key.not_after: return False
        if key.allowed_packages and package_id not in key.allowed_packages: return False
        if not isinstance(artifact_digest,str) or not re.fullmatch(r"sha256:[0-9a-f]{64}",artifact_digest): return False
        try:
            sig=base64.b64decode(signature_b64,validate=True)
            Ed25519PublicKey.from_public_bytes(key.public_key).verify(sig,artifact_digest.encode("ascii"))
        except (InvalidSignature,ValueError,TypeError): return False
        return True
