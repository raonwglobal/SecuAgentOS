# Kernel Enforcement and Trust Roadmap v1

Execution boundary: package/agent → authoritative capabilities and runtime state → identity → policy/risk → tool adapter → verification → audit. Tool Gateway is not a substitute for kernel enforcement.

- Inventory Ubuntu kernel/config and LSM/eBPF support.
- Prototype hooks in disposable VM and document compatibility.
- Isolate agents using namespaces, cgroups, seccomp, capability dropping, read-only mounts and restricted network.
- Protect immutable policy and trust roots.
- Add TPM2 measured boot and attestation only after hardware test and recovery design.
- Implement publisher keyring, signature verification, revocation, rotation and offline recovery.

Agents cannot directly alter trust roots, kernel policy, OS core, boot chain or authorization sources. Security-impacting changes require static validation, isolated VM tests, trusted approval, signature, staging, health checks and rollback. Caller-provided approval booleans are placeholders and not production approval credentials.
