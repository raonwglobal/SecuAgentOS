import json
import pytest
from runtime.agent.audit import AuditLog, GENESIS

def test_audit_append_and_verify_chain(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    assert log.verify() == GENESIS
    one = log.append({"event": "start", "severity": "info"})
    two = log.append({"event": "decision", "allowed": False})
    assert two["prev_hash"] == one["hash"]
    assert log.verify() == two["hash"]

def test_audit_detects_tampering(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path)
    log.append({"event": "original"})
    entry = json.loads(path.read_text())
    entry["event"] = "changed"
    path.write_text(json.dumps(entry) + "\n")
    with pytest.raises(ValueError, match="audit_hash_mismatch"):
        log.verify()

def test_audit_rejects_reserved_fields_and_truncated_tail(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path)
    with pytest.raises(ValueError, match="reserved_audit_fields"):
        log.append({"hash": "spoof"})
    log.append({"event": "ok"})
    with path.open("ab") as f:
        f.write(b'{"broken":')
    with pytest.raises(ValueError, match="audit_truncated_line"):
        log.verify()
