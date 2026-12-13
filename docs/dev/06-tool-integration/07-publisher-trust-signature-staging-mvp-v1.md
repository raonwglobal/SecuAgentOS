# Publisher Trust, Signature and Safe Staging MVP v1

## Implemented
- OS-owned publisher trust-store model with key ID, publisher binding, package allowlist, validity window and revocation.
- Ed25519 verification over the ASCII SHA-256 digest identifier (sha256:<hex>).
- Fail-closed handling for unknown, mismatched, revoked, not-yet-valid, expired and out-of-scope keys.
- Bounded tar staging: regular files/directories only; rejects links, devices and traversal; limits file count and expanded bytes; creates private files.
- Verification order: manifest schema, artifact digest, publisher signature/trust, then inactive staging.

## Trust-store contract
The OS-managed JSON store contains a top-level keys object. Each key record has publisher, base64 raw 32-byte Ed25519 public_key, and optional not_before, not_after, revoked and allowed_packages fields. A key with no package allowlist is publisher-wide. Revocation applies when the store is refreshed.

Signatures are base64 Ed25519 signatures over the exact ASCII digest identifier. Publisher and package scope are independently bound through the trust record. A future format should sign a canonical manifest envelope to bind all metadata fields.

## Limitations
Trust-store persistence, authenticated administration, atomic rotation, revocation distribution and rollback protection are not provided. ZIP support, compression-ratio preflight, filesystem quotas, mount namespaces and race-free directory-handle extraction are not provided. The lifecycle helper stages only; it does not install, grant capabilities, activate, sandbox or execute packages. The caller must supply an OS-controlled trust store. Runtime dependency pinning remains pending. This is an MVP, not a production package manager or complete OS security boundary.
