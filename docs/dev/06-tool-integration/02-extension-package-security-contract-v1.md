# Extension Package Security Contract v1

Package types include security-agent, observer, detector, response, remediation, integration and knowledge. A manifest declares publisher, version, architecture/runtime, digest/signature, capabilities, permissions, tool allowlist, network endpoints and resource ceilings.

Lifecycle: build → validate → review → sign → publish → pull → verify → quarantine/stage → install → activate → monitor → disable/revoke/rollback. Unknown/unsigned packages cannot activate. Runtime capability and tool authority come from verified package metadata.

SecuAgent is a separate solution package and must not be OS-core code. The extension platform must support multiple independent vendors and packages.
