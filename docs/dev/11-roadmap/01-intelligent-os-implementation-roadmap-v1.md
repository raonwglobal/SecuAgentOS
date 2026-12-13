# Intelligent Security OS Implementation Roadmap v1

## P0 - OS/installer foundation
- Complete UEFI integrated ISO end-to-end install and reboot.
- Verify Ubuntu VM and Foundation/runtime readiness markers.
- Reproducible VM and Proxmox artifacts; document tested import/boot.
- Persistent audit service and lifecycle health checks.

## P1 - Trusted Core
- Authenticated approval provider; replace caller boolean approvals.
- Package publisher keyring, signature verification, revocation and quarantine.
- TPM2 measured boot/attestation and recovery design.
- Protected Core and service isolation.

## P2 - Enforcement and agent isolation
- Kernel/LSM/eBPF compatibility and policy prototype.
- Agent sandbox: namespaces, seccomp, capabilities, cgroups, filesystem/network limits.
- Enforce package capability and tool allowlists at every execution boundary.

## P3 - Intelligence and operations
- Event normalization, state/context, scheduler and task budgets.
- Provider-neutral model adapter; structured proposals only.
- Action gate, verifier, evidence-based remediation, rollback and incident workflow.
- Multi-agent coordination under shared policy/audit.

## P4 - Extension ecosystem
- Registry, signed package format, sos CLI, update/disable/revoke/rollback.
- First SecuAgent package and external security adapters.
- Pull updates, staged rollout, telemetry and fleet management.

## P5 - Safe self-improvement and hardware
- Proposal generation and VM-test pipeline, approval, signing, canary and rollback.
- Reproducible signed OS releases and physical x86-64 validation.
- Security review and threat-model validation before production claims.
