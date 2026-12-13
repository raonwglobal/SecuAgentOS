# Experiment and Evaluation Engine v1

## Purpose

Provide a bounded, evidence-producing improvement loop without granting candidate code authority over the operating system or its evaluator. This is an orchestration contract, not a sandbox implementation.

## Implemented module

- `runtime/agent/experiment.py`
- `EvaluatorSpec`: frozen benchmark identity, version, primary metric, protected harness SHA-256 digest, comparison direction, minimum improvement and protected metrics.
- `Candidate`: proposal identity, immutable artifact digest and human-readable change summary.
- `ExperimentBudget`: maximum candidates and total evaluations.
- `ExperimentEngine`: baseline capture, candidate evaluation, deterministic comparison, fail-closed metric validation and audit events.

## Required runner contract

The injected runner is the only component allowed to execute candidate artifacts. Production wiring must use a Runtime-owned disposable environment with:
- unprivileged identity, no host credentials and no writable OS-core/trust paths;
- CPU, memory, process-count, disk and wall-clock limits;
- default-deny network with explicit test fixtures;
- immutable baseline/candidate artifact digests;
- teardown and evidence collection on success, timeout or failure.

The current module accepts a runner callback and passes the fixed evaluator digest to it. It does **not** itself create namespaces, containers, seccomp filters, cgroups or VM snapshots. Do not connect it to an unrestricted shell runner.

## Evaluation rules

1. Establish one baseline under the same evaluator definition.
2. Evaluate candidate artifacts with the same evaluator digest.
3. Require finite numeric values for all required metrics.
4. Require the primary metric to meet the configured improvement threshold.
5. Reject candidates that regress protected higher-is-better metrics beyond the configured tolerance.
6. Record baseline, candidate, evaluator digest, decision, reason and metric deltas in audit.
7. Budget exhaustion and malformed evidence fail closed.

Protected metrics in this version are interpreted as higher-is-better. A later version must support explicit per-metric directions and statistical confidence intervals before using noisy production telemetry.

## Security boundary

The evaluator definition is frozen and represented by a stable digest that includes the protected harness artifact digest. The trusted benchmark registry must verify that harness digest before execution. Candidate code receives neither a mutation API nor a reference to the evaluator object. The runner must independently verify the expected evaluator digest and must not allow the candidate to modify benchmark fixtures, scoring code, policy or test results.

A digest is not a signature. The current audit callback is not a durable trusted audit service. No production isolation or authenticity claim is made by this MVP.

## Tests

`runtime/agent/test_experiment.py` covers:
- accepted improvement and unchanged evaluator digest;
- protected-metric regression rejection;
- lower-is-better primary metrics;
- missing/non-finite metric failure;
- candidate/evaluation budget enforcement;
- frozen evaluator definition and stable digest.

## Acceptance criteria for the next milestone

- Runtime runner implemented using OS-enforced isolation and resource limits.
- Evaluator and fixtures stored in a protected, versioned benchmark package.
- Baseline and candidate artifacts independently hashed and provenance recorded.
- Repeatable benchmark run in x86-64 VM CI with machine-readable evidence.
- Timeout, crash, resource exhaustion, network denial and teardown tests.
- Approval/signature stage connected to OS-owned identity and Package Trust; no caller-supplied booleans.
- Promotion and rollback connected to real package deployment transaction.

Until all criteria pass, this is a testable orchestration primitive only.
