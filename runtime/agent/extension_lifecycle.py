"""Fail-closed verification and inactive staging; never activates package code."""
from pathlib import Path
from typing import Any, Mapping
from .artifact_integrity import sha256_digest, verify_sha256
from .extension_manifest import validate_manifest
from .publisher_trust import PublisherTrustStore
from .safe_staging import safe_extract_tar

def verify_and_stage_extension(*,manifest:Mapping[str,Any],artifact_path,staging_parent,trust_store:PublisherTrustStore):
    validate_manifest(manifest)
    artifact=Path(artifact_path)
    meta=manifest.get("artifact",{})
    digest=meta.get("digest")
    if not verify_sha256(artifact,digest): raise ValueError("artifact_digest_mismatch")
    if not trust_store.verify(key_id=meta.get("signing_key_id",""),publisher=manifest["publisher"],package_id=manifest["id"],artifact_digest=digest,signature_b64=meta.get("signature","")):
        raise ValueError("publisher_signature_untrusted")
    parent=Path(staging_parent); parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    return safe_extract_tar(artifact,parent/f"{manifest['id']}-{manifest['version']}")

def artifact_identity(path): return sha256_digest(path)
