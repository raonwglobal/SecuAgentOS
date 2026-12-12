# Intelligence Loop and Autonomy v1

The runtime separates model output from execution authority. Model adapters may be local or remote but are not authorization components.

Pipeline: Observe → Analyze → Plan → Authorize → Execute → Verify. Failed execution or verification is never reported as success. A no-action plan is completed without execution.

Initial primitives:
- runtime/agent/autonomy.py: action registry, autonomy levels, explicit approval gate, unknown-action deny.
- runtime/agent/intelligence.py: callback orchestration, policy-before-execute, verifier result and audit callback.

Production gaps: persistent audit, trusted scoped approval, signed policy, model provider integration, scheduler/task budget, context/memory store, process sandbox, resource/network enforcement, kernel enforcement and recovery.
