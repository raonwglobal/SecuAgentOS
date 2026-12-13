# Local Tamper-Evident Audit MVP v1

`runtime.agent.audit.AuditLog` appends JSON Lines records with a SHA-256 hash chain, checks the chain before each append, fsyncs each record, and creates a new file with restrictive mode (0600 subject to the system umask). Tests cover normal chain validation, content tampering, reserved-field spoofing, and incomplete trailing records.

## Limitations and next work
- Hash chaining detects edits/deletions only when the chain is checked against a trusted anchor; an attacker with file access can rewrite the entire chain.
- No timestamps, signing key, remote replication, immutable storage, rotation, access-control integration, or kernel protection are provided yet.
- Deployment should use a dedicated service account, restricted directory, remote log forwarding and periodic signed checkpoints.
- Do not treat this MVP as production-grade forensic logging.
