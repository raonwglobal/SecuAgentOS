# Extension Artifact Integrity MVP v1

## Implemented
- `sha256_digest(path)`: streams the artifact and returns `sha256:<lowercase hex>`.
- `verify_sha256(path, expected)`: rejects malformed digest strings and missing files, and compares the computed digest using constant-time comparison.
- Unit tests cover a matching digest, mismatch, malformed value, and missing artifact.

## Security boundary
SHA-256 proves byte equality against a supplied digest only. It does not prove publisher identity or authenticity; the expected digest must come from a trusted, authenticated source. Signature verification, trust store, revocation, safe archive extraction, sandbox enforcement, and transactional activation remain unimplemented.
