# Extension Lifecycle Verification MVP v1

verify_and_stage_extension is a fail-closed pre-install boundary. It validates the manifest, verifies artifact SHA-256, verifies the publisher Ed25519 signature against OS-owned trust policy, then safely extracts to a new inactive staging directory.

No code is executed and no package is marked installed or active. Staging remains quarantined/inactive until policy review, immutable installation, sandbox creation and health-checked activation are implemented.

Failure at any verification stage prevents extraction. Failed extraction removes incomplete staging content. This MVP does not provide transactional rollback because installation and activation are deliberately outside scope.
