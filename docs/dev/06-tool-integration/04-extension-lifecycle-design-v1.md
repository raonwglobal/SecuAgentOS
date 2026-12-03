# Security Extension Lifecycle Design v1

Status: design-only contract. The manifest schema is metadata validation, not a security enforcement mechanism.

## Lifecycle states

1. **DISCOVERED** — package metadata received from a configured source; no code is executed.
2. **VALIDATED** — manifest structure, package identifier, version, target architecture/runtime, declared capabilities, resource bounds, and dependency constraints validated.
3. **AUTHENTICATED** — artifact digest calculated and checked; publisher signature verified against an explicit trust store and key policy. Missing/unknown/revoked keys fail closed.
4. **STAGED** — artifact unpacked into a non-active staging directory using safe path handling; archive traversal, symlinks escaping the staging root, and file-type policy violations rejected.
5. **POLICY_REVIEW** — requested capabilities and tool/network access compared with system policy; high-risk or broad grants require human approval.
6. **INSTALLED_INACTIVE** — package files and signed/verified metadata installed immutably but package is not yet started.
7. **ACTIVATED** — runtime sandbox created with least privilege, resource limits, tool allowlist, network restrictions, and audit hooks; health check passes.
8. **DEGRADED / QUARANTINED** — health failure, policy violation, integrity mismatch, or security event prevents further activation/execution.
9. **ROLLBACK** — deactivate current package, restore previous known-good version and configuration, verify restored state, and record outcome.
10. **REMOVED** — package disabled and removed only after inventory, dependent-package, and state-retention checks.

## Required security gates

- Reject unsupported schema versions and unknown fields.
- Bind package ID, version, publisher identity, artifact digest, and signature into the verified package record.
- Signature verification must be performed over a canonical payload or artifact digest with a documented signing format; do not trust manifest-provided key IDs alone.
- Enforce publisher key rotation, revocation, and trust scope. Trust may be package-specific, publisher-specific, or system-wide.
- Validate archive contents before extraction. Extraction must not follow symlinks or write outside staging.
- Capability grants are explicit and resource-scoped; the manifest requests permissions but never grants them.
- Deny install/activation when policy is missing, ambiguous, or unavailable.
- Package lifecycle actions (install, update, activate, deactivate, remove, rollback) require audit records and integrity verification.
- Update is staged side-by-side; switch active version only after health verification. Preserve the last known-good version until rollback window expires.
- Package code must not modify the OS core, root trust store, policy enforcement, or security audit subsystem through extension privileges.

## Minimum metadata retained

Package ID, version, publisher, manifest digest, artifact digest, signature verification result, signing key ID, source, requested capabilities, granted capabilities, policy decision, installation timestamp, active state, previous version, health status, and lifecycle audit reference.

## Failure behavior

Fail closed on verification, policy, staging, activation, or health-check errors. The failed version remains inactive/quarantined; never fall back to unverified code. Rollback itself must be verified and report failure as a system health event.

## Implementation sequence

1. Manifest schema validation and test fixtures.
2. Artifact digest/signature verification with a small, reviewed crypto dependency or OS-native tooling.
3. Trusted publisher/key store and revocation workflow.
4. Safe staging/extraction and package inventory.
5. Capability review/policy evaluation.
6. Sandboxed runtime adapter and enforcement (network, filesystem, process, resource controls).
7. Transactional activate/update/rollback with health checks.
8. Registry UX/API and package-source configuration.

No extension installation or runtime enforcement is implemented by this design document.
