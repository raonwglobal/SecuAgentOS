# Safe Self-Improvement Pipeline v1

Flow: Observe → issue detection → RCA → proposal → patch generation → validation → isolated VM test → trusted approval → signature → stage → canary → health verify → commit or rollback.

runtime/agent/improvement.py implements a proposal state machine. It enforces validation/test before approval, signature/digest before staging, and health evidence at canary and commit. Approval/signature flags are integration placeholders, not real credentials or cryptographic verification.

Agents may propose findings, rules, tests, docs and sandbox-only experiments. They must not directly modify trust roots, kernel enforcement, OS core, boot, authorization or privileged policy. Deployment adapters must implement immutable artifacts, authentication, signing, audit, backup and rollback.
