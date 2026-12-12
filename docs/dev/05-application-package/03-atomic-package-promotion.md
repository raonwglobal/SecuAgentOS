# Atomic package promotion (MVP)

## Flow

1. The caller supplies a manifest and an archive.
2. The coordinator validates the package identity and requires a canonical SHA-256 digest.
3. It hashes the archive bytes and compares them with the digest covered by the publisher signature.
4. The existing PackageManager verifies publisher trust and runtime compatibility, then transitions the record through VERIFIED and STAGED.
5. The archive is extracted with `safe_extract_tar` beneath the package store. Traversal, links, special entries, size overflows, and writable payload modes are rejected or normalized.
6. The sealed staging directory is atomically renamed to `<store>/<package>/<version>`; an existing version is never overwritten.
7. PackageManager records the installed root and optionally activates it.

## Security properties and remaining gates

- Digest verification happens before extraction and before PackageManager installation.
- Staging and final paths share the package-store filesystem, so publication uses an atomic rename.
- The extracted payload is sealed read-only for the per-execution DynamicUser.
- A failed promotion removes only the directory created by that invocation.
- This MVP does not yet provide a crash-recovery journal for power loss between rename and lifecycle-state persistence.
- Runtime re-hashing of the complete extracted tree immediately before every execution is a separate integrity gate; the current systemd sandbox is not a substitute for that check.
- Production deployment still requires root-owned store enforcement, trusted audit persistence, rollback/recovery tests, and an end-to-end install/reboot test of the ISO.

This coordinator is a deployment primitive, not a claim of production certification.
