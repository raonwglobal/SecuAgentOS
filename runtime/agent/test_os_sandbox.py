import subprocess
from pathlib import Path
import secrets

import pytest

from runtime.agent.os_sandbox import SandboxLimits, SystemdSandboxRunner


def _runner(tmp_path, **kwargs):
    package = tmp_path / "package"
    package.mkdir()
    executable = package / "agent"
    executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    executable.chmod(0o755)
    return package, executable, SystemdSandboxRunner(
        systemd_run="/usr/bin/systemd-run", **kwargs
    )


def test_systemd_runner_uses_hardening_and_removes_workspace(tmp_path, monkeypatch):
    package, executable, runner = _runner(tmp_path)
    seen = {}

    def fake_run(command, **kwargs):
        seen["command"] = command
        seen["kwargs"] = kwargs
        return subprocess.CompletedProcess(command, 0, "ok", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(secrets, "token_hex", lambda count: "0123456789abcdef01234567")
    result = runner.run([str(executable), "--check"], package_root=package)
    command = seen["command"]
    assert result.returncode == 0
    assert result.stdout == "ok"
    assert "--property=NoNewPrivileges=yes" in command
    assert "--property=ProtectSystem=strict" in command
    assert "--property=PrivateNetwork=yes" in command
    assert "--property=ProtectProc=invisible" in command
    assert "--property=RestrictNamespaces=yes" in command
    assert "--property=DynamicUser=yes" in command
    assert "--property=RuntimeDirectory=secuagentos-sandbox-0123456789abcdef01234567" in command
    assert not any(item.startswith("--uid=") for item in command)
    assert "--property=CapabilityBoundingSet=" in command
    assert any(item.startswith("--property=BindReadOnlyPaths=") for item in command)
    assert seen["kwargs"]["shell"] is False
    assert seen["kwargs"]["stdin"] == subprocess.DEVNULL
    assert not Path(result.workspace).exists()


def test_each_run_uses_a_unique_transient_dynamic_identity(tmp_path, monkeypatch):
    package, executable, runner = _runner(tmp_path)
    ids = iter(("a" * 24, "b" * 24))
    seen = []
    def fake_run(command, **kwargs):
        seen.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")
    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(secrets, "token_hex", lambda count: next(ids))
    runner.run([str(executable)], package_root=package)
    runner.run([str(executable)], package_root=package)
    units = [next(x for x in cmd if x.startswith("--unit=")) for cmd in seen]
    assert units == ["--unit=secuagentos-sandbox-" + "a" * 24 + ".service",
                     "--unit=secuagentos-sandbox-" + "b" * 24 + ".service"]


def test_runner_rejects_executable_outside_package(tmp_path):
    package, executable, runner = _runner(tmp_path)
    outside = tmp_path / "outside"
    outside.write_text("#!/bin/sh\n", encoding="utf-8")
    outside.chmod(0o755)
    with pytest.raises(ValueError, match="executable_outside_package_root"):
        runner.run([str(outside)], package_root=package)


def test_runner_rejects_relative_or_empty_argv(tmp_path):
    package, executable, runner = _runner(tmp_path)
    with pytest.raises(ValueError, match="argv_must_be_nonempty_sequence"):
        runner.run([], package_root=package)
    with pytest.raises(ValueError, match="executable_must_be_absolute"):
        runner.run(["agent"], package_root=package)


def test_runner_rejects_unapproved_environment(tmp_path):
    package, executable, runner = _runner(tmp_path)
    with pytest.raises(ValueError, match="environment_key_not_allowed"):
        runner.run([str(executable)], package_root=package, environment={"AWS_SECRET_ACCESS_KEY": "x"})


def test_runner_cleans_workspace_when_execution_fails(tmp_path, monkeypatch):
    package, executable, runner = _runner(tmp_path)
    seen = {}

    def fake_run(command, **kwargs):
        seen["workspace"] = next(
            item.split("=", 1)[1] for item in command if item.startswith("--working-directory=")
        )
        raise subprocess.TimeoutExpired(command, 5)

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(secrets, "token_hex", lambda count: "0123456789abcdef01234567")
    with pytest.raises(subprocess.TimeoutExpired):
        runner.run([str(executable)], package_root=package, timeout_seconds=5)
    assert not Path(seen["workspace"]).exists()


@pytest.mark.parametrize("kwargs", [
    {"memory_max": "0M"}, {"cpu_quota": "0%"}, {"tasks_max": 0},
    {"runtime_max_seconds": 0}, {"nofile": 1},
])
def test_limits_reject_unsafe_values(kwargs):
    with pytest.raises(ValueError):
        SandboxLimits(**kwargs)
