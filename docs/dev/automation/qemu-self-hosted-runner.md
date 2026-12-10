# QEMU self-hosted runner configuration

## Selection

The `x86-64 VM Bootstrap` workflow reads the repository Actions variable
`SECUAGENTOS_QEMU_RUNNER_LABELS` as a JSON array of runner labels.

- Variable unset: use `ubuntu-latest` (GitHub-hosted).
- Variable set to `["self-hosted","linux","x64","qemu"]`: route same-repository
  pushes and pull requests to a matching self-hosted runner.
- Pull requests from forks are always routed to `ubuntu-latest`, regardless
  of the variable. Do not run untrusted fork code on a self-hosted host.

Configure it in repository Settings -> Secrets and variables -> Actions ->
Variables. The variable is configuration, not a secret.

## Runner requirements

Use a dedicated, disposable Linux x86-64 VM runner, not a developer workstation
or production host. Register it with labels matching the configured JSON array.
Install and verify:

- GitHub Actions runner service
- `qemu-system-x86_64`, `qemu-img`, `ovmf`, `xorriso`
- Python 3.12
- KVM access where available (otherwise QEMU TCG is used)

The runner must have no production credentials, no access to trusted signing
keys, and no broad network access. Rebuild or revert the runner VM after jobs.
Use a dedicated runner group with repository access restricted to SecuAgentOS.

## Availability and fallback

GitHub Actions does not provide a reliable workflow expression that detects
an offline self-hosted runner before scheduling a job. If configured labels
have no online matching runner, the job remains queued; it does not
automatically fall back to GitHub-hosted compute.

For immediate fallback, clear `SECUAGENTOS_QEMU_RUNNER_LABELS` to restore
`ubuntu-latest`. A future controller can implement a bounded hosted fallback
using a separate dispatch workflow, but it must avoid duplicate QEMU execution
and must preserve the same artifact and evidence checks.

## Validation

The workflow reports runner name, OS and architecture in the job log. Confirm
that the selected runner is the dedicated self-hosted VM before treating the
self-hosted path as validated. QEMU/KVM availability is reported separately.
