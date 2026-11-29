# SecuAgentOS Intelligent Security Agent OS Guide v1

## Mission
SecuAgentOS is a security-specialized Agent Operating System platform. Kernel-level trust and OS enforcement constrain agents that observe, analyze, plan, act, verify, recover, and improve. External solutions including SecuAgent remain installable signed applications.

## Principles
- AI proposes and explains; OS policy determines authority.
- Kernel/OS enforcement is the final boundary, never prompt text.
- Trusted Core remains small and deterministic.
- Executable policy, package, OS, boot, or trust changes require validation, approval, signature, audit, and staged recovery.
- Agents use least privilege, resource ceilings, restricted filesystem/network, and bounded execution.
- Unknown actions, missing authority, failed verification, and unavailable security dependencies fail closed.
- Prefer pull-based delivery and signed content; measured state is a hardware-trust milestone.

## Layers
1. Hardware Trust: x86-64, Secure Boot, TPM2, measured boot and device identity.
2. Hardened Kernel: Linux LSM/eBPF where supported; namespaces, cgroups and capabilities.
3. Trusted OS Core: lifecycle, integrity, key/trust management, authorization and recovery.
4. Security Foundation: normalized events, context, policy, audit and health.
5. Intelligence Core: observe/analyze/plan/reason interfaces.
6. Agent Execution: policy-gated actions, verification and rollback.
7. Extension Platform: signed package registry and isolated security agents, including SecuAgent.
8. Management: inventory, attestation, pull updates, telemetry and fleet operations.

## Agent loop
Observe → Normalize → Analyze → Plan → Authorize → Execute → Verify → Recover → Learn. Model output is not authorization. Start at Observe/Recommend; enable low-risk actions only through explicit policy.

## Autonomy
A0 Observe (read-only); A1 Recommend (proposal only); A2 Low-risk automation; A3 bounded automation; A4 approval-required high impact; A5 prohibited trust/kernel/OS-core mutation.

## First code milestone
Adds deterministic action policy, callback orchestration shell, and improvement proposal lifecycle. Not yet implemented: TPM attestation, kernel LSM/eBPF enforcement, actual sandbox isolation, trusted approval service, signing infrastructure, deployment adapter, persistent audit, or production recovery.
