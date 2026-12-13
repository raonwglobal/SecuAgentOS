import hashlib
from runtime.agent.artifact_integrity import sha256_digest, verify_sha256

def test_digest_matches_manifest_format(tmp_path):
    artifact = tmp_path / "package.bin"
    artifact.write_bytes(b"SecuAgentOS extension payload")
    expected = "sha256:" + hashlib.sha256(artifact.read_bytes()).hexdigest()
    assert sha256_digest(artifact) == expected
    assert verify_sha256(artifact, expected)

def test_wrong_digest_rejected(tmp_path):
    artifact = tmp_path / "artifact"
    artifact.write_bytes(b"payload")
    assert not verify_sha256(artifact, "sha256:" + "0" * 64)

def test_malformed_digest_rejected(tmp_path):
    artifact = tmp_path / "artifact"
    artifact.write_bytes(b"payload")
    assert not verify_sha256(artifact, "sha256:ABC")
    assert not verify_sha256(artifact, "")

def test_missing_file_fails_closed(tmp_path):
    assert not verify_sha256(tmp_path / "missing", "sha256:" + "a" * 64)
