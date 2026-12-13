# ADR-0002: Bounded Agent Autonomy and Safe Improvement

- Status: Proposed for review
- Decision: Deterministic OS policy and authoritative capability/runtime state form the execution boundary. AI is the analysis and proposal layer only.
- Autonomy starts at Observe/Recommend. Low-risk automation is opt-in. High-impact changes require authenticated approval. Trust-root, kernel-policy and OS-core changes by agent are prohibited.
- Improvement flow: validation, tests, approval, signature, stage, canary, health check and rollback.
- Rationale: model output may be incorrect, compromised or adversarially influenced; it cannot serve as authorization.
- Consequences: production approval, signing, TPM, isolation and persistent audit providers remain implementation milestones.
