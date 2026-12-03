# Extension Manifest Validation MVP v1

## Purpose
The runtime validator applies the repository's JSON Schema Draft 2020-12 manifest contract to extension metadata. It rejects missing required fields, unknown fields, malformed identifiers/versions, unsupported targets, duplicate capabilities, and invalid resource limits.

## API
`runtime.agent.extension_manifest.validate_manifest(manifest, schema_path=None)` raises `ValueError` on schema load or validation errors. By default it loads `schemas/security-extension-manifest-v1.json` from the repository root.

## Dependency
Requires `jsonschema` (Draft 2020-12 support). CI installs `pytest` and `jsonschema` for runtime/security test suite execution. A runtime packaging/dependency lock is still pending.

## Security limits
Validation is metadata-only. It does not verify package bytes, signatures, publisher identity, key revocation, capability grants, network restrictions, filesystem/process isolation, or resource enforcement. Manifest capability fields are requests, not grants. Activation must remain blocked until those later enforcement gates are implemented.
