# Self-Evolution Project Integration Map v1

## Decision

Do not vendor 20 independent agent frameworks into the SecuAgentOS base. Reuse their design patterns behind SecuAgentOS-owned contracts. External projects are references or optional adapters; none may become an authority source for OS policy, package trust or kernel enforcement.

## Priority sequence

### P0 - Experiment and evaluation safety
- Karpathy autoresearch: fixed evaluation harness, bounded experiment loop, baseline comparison and keep/revert discipline.
- CORAL: structured multi-agent evaluation and interaction scenarios; adopt only after the benchmark contract is fixed.
- PrimeIntellect Verifiers: environment/task/verifier separation and reproducible score evidence.
- GEPA: trace-based analysis and proposal refinement, not self-approval.
- EvoSkill: skill proposal/evaluation concepts; generated skills remain inactive until verified.

SecuAgentOS deliverables: immutable evaluator definition, isolated runner, budgeted experiment engine, benchmark registry, evidence schema, regression gates and rollback integration.

### P1 - Memory and evolutionary search
- Hermes Self-Evolution, MemSkill, EverOS, Reflexio: episodic and procedural memory patterns.
- OpenEvolve, ShinkaEvolve, DGM: candidate generation/search strategies.
- Store only evidence-backed outcomes as reusable knowledge. Keep operational, episodic, semantic, procedural and policy memory separated.

SecuAgentOS deliverables: memory API, provenance-aware records, retention/deletion rules, retrieval tests, candidate queue and Pareto-aware search adapter.

### P2 - Skill lifecycle and multi-agent optimization
- SkillClaw, GenericAgent, autoharness: reusable skill/harness patterns.
- HyperAgents, Agent Lightning: agent workflow optimization and trace collection.
- Skills are versioned packages with declared capabilities, dependency graph, trust metadata and sandbox execution.

SecuAgentOS deliverables: Skill Registry, compatibility resolver, skill evaluator, agent trace schema, multi-agent scheduler and bounded delegation.

### P3 - Platform-specific and advanced research
- autoresearch-mlx: Apple Silicon-specific experiment runner; not part of the x86-64 baseline.
- Evo and other research frameworks: optional strategy adapters after license, dependency, maintenance and security review.
- Keep EverOS or other full-stack agent platforms outside the trusted core unless a narrow, auditable interface is demonstrated.

## Required internal interfaces

- `ExperimentRunner`: execute one immutable artifact in an isolated, budgeted environment.
- `Evaluator`: score evidence using protected, versioned benchmark definitions.
- `ProposalStore`: persist candidate metadata and provenance; no direct deployment.
- `MemoryStore`: store validated observations and outcomes with source/evidence links.
- `SkillRegistry`: register signed, versioned, capability-declared skills.
- `TrustGate`: verify package/artifact identity and authorization before activation.
- `RolloutController`: stage, canary, health-check and rollback through Runtime.

## Mandatory controls

- Candidate generator and evaluator are separate trust domains.
- Evaluation harness, benchmark fixtures and acceptance criteria are immutable to the candidate.
- Candidate output is data, never an instruction to bypass policy.
- Every experiment has an artifact digest, evaluator digest, budget, result and audit reference.
- Memory must not silently promote unverified model output into security policy.
- Package Trust and Runtime remain authoritative for activation and execution.
- No external framework is a runtime dependency until license, supply-chain, API and threat-model review is complete.

## Status

The repository now contains the first bounded experiment/evaluator orchestration primitive and unit tests. This does not yet implement a sandbox runner, multi-agent evaluator, persistent memory, skill registry or production self-evolution deployment.
