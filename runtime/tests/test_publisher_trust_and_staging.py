import base64, io, tarfile
from datetime import datetime, timezone
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from runtime.agent.publisher_trust import PublisherTrustStore
from runtime.agent.safe_staging import safe_extract_tar

def test_ed25519_signature_and_package_scope():
    private=Ed25519PrivateKey.generate()
    public=private.public_key().public_bytes(encoding=serialization.Encoding.Raw,format=serialization.PublicFormat.Raw)
    digest="sha256:"+"a"*64
    store=PublisherTrustStore({"key1":{"publisher":"acme","public_key":base64.b64encode(public).decode(),"allowed_packages":["com.acme.sensor"]}})
    sig=base64.b64encode(private.sign(digest.encode())).decode()
    assert store.verify(key_id="key1",publisher="acme",package_id="com.acme.sensor",artifact_digest=digest,signature_b64=sig,now=datetime.now(timezone.utc))
    assert not store.verify(key_id="key1",publisher="acme",package_id="other",artifact_digest=digest,signature_b64=sig)

def test_revoked_unknown_key_fail_closed():
    private=Ed25519PrivateKey.generate()
    public=private.public_key().public_bytes(encoding=serialization.Encoding.Raw,format=serialization.PublicFormat.Raw)
    digest="sha256:"+"b"*64; sig=base64.b64encode(private.sign(digest.encode())).decode()
    store=PublisherTrustStore({"key1":{"publisher":"acme","public_key":base64.b64encode(public).decode(),"revoked":True}})
    assert not store.verify(key_id="key1",publisher="acme",package_id="x",artifact_digest=digest,signature_b64=sig)
    assert not store.verify(key_id="missing",publisher="acme",package_id="x",artifact_digest=digest,signature_b64=sig)

def _tar(path,name,content=b"ok"):
    with tarfile.open(path,"w") as tar:
        info=tarfile.TarInfo(name); info.size=len(content); tar.addfile(info,io.BytesIO(content))

def test_regular_file_staging(tmp_path):
    archive=tmp_path/"ok.tar"; _tar(archive,"pkg/readme.txt")
    assert (safe_extract_tar(archive,tmp_path/"stage")/"pkg/readme.txt").read_bytes()==b"ok"

@pytest.mark.parametrize("name",["../escape","/absolute","a/../../escape"])
def test_path_traversal_rejected(tmp_path,name):
    archive=tmp_path/"bad.tar"; _tar(archive,name)
    with pytest.raises(ValueError): safe_extract_tar(archive,tmp_path/"stage")
    assert not (tmp_path/"escape").exists()

def test_symlink_rejected(tmp_path):
    archive=tmp_path/"link.tar"
    with tarfile.open(archive,"w") as tar:
        info=tarfile.TarInfo("link"); info.type=tarfile.SYMTYPE; info.linkname="../../outside"; tar.addfile(info)
    with pytest.raises(ValueError,match="archive_entry_type_rejected"): safe_extract_tar(archive,tmp_path/"stage")


def test_staged_package_is_readable_and_sealed_for_dynamic_user(tmp_path):
    import stat
    archive = tmp_path / "sealed.tar"
    with tarfile.open(archive, "w") as tar:
        executable = tarfile.TarInfo("pkg/bin/agent")
        executable.mode = 0o755
        executable.size = 2
        tar.addfile(executable, io.BytesIO(b"ok"))
        data = tarfile.TarInfo("pkg/readme.txt")
        data.mode = 0o666
        data.size = 2
        tar.addfile(data, io.BytesIO(b"ok"))
    root = safe_extract_tar(archive, tmp_path / "sealed")
    package = root / "pkg"
    assert stat.S_IMODE(root.stat().st_mode) == 0o555
    assert stat.S_IMODE(package.stat().st_mode) == 0o555
    assert stat.S_IMODE((package / "bin" / "agent").stat().st_mode) == 0o555
    assert stat.S_IMODE((package / "readme.txt").stat().st_mode) == 0o444
    # Restore owner write access so pytest can remove its temporary directory.
    (package / "bin").chmod(0o755)
    package.chmod(0o755)
    root.chmod(0o755)
