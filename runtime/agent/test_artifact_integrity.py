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


def test_package_tree_digest_is_stable_and_tracks_content_paths_and_execute_bits(tmp_path):
    from runtime.agent.artifact_integrity import package_tree_sha256

    root = tmp_path / "package"
    root.mkdir()
    executable = root / "run"
    executable.write_text("run", encoding="utf-8")
    executable.chmod(0o755)
    baseline = package_tree_sha256(root)
    assert package_tree_sha256(root) == baseline

    executable.write_text("changed", encoding="utf-8")
    assert package_tree_sha256(root) != baseline
    changed_content = package_tree_sha256(root)

    extra = root / "extra"
    extra.write_text("extra", encoding="utf-8")
    assert package_tree_sha256(root) != changed_content
    extra.unlink()

    executable.chmod(0o644)
    assert package_tree_sha256(root) != changed_content


def test_package_tree_digest_rejects_symlinks_and_non_regular_entries(tmp_path):
    import pytest
    from runtime.agent.artifact_integrity import package_tree_sha256

    root = tmp_path / "package"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.write_text("outside", encoding="utf-8")
    (root / "linked").symlink_to(outside)
    with pytest.raises(ValueError, match="package_tree_unsupported_entry"):
        package_tree_sha256(root)


def test_package_tree_digest_rejects_symlink_root(tmp_path):
    import pytest
    from runtime.agent.artifact_integrity import package_tree_sha256

    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    with pytest.raises(ValueError, match="package_tree_root_must_be_directory"):
        package_tree_sha256(link)
