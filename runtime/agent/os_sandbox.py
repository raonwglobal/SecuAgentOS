"""systemd-backed OS sandbox runner for trusted package execution.

This is an opt-in host integration. It fails closed when systemd-run is absent,
when package paths are invalid, or when the sandbox service cannot be started.
It never falls back to in-process or unsandboxed execution.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
import secrets
from pathlib import Path
import re
import shutil
import subprocess
from typing import Mapping, Sequence

_ENV_KEY = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")
_SIZE = re.compile(r"^[1-9][0-9]*(?:K|M|G|T)$")
_CPU = re.compile(r"^[1-9][0-9]{0,2}%$")


@dataclass(frozen=True)
class SandboxLimits:
    memory_max: str = "512M"
    cpu_quota: str = "100%"
    tasks_max: int = 64
    runtime_max_seconds: int = 300
    nofile: int = 1024

    def __post_init__(self) -> None:
        if not isinstance(self.memory_max, str) or not _SIZE.fullmatch(self.memory_max):
            raise ValueError("invalid_memory_limit")
        if not isinstance(self.cpu_quota, str) or not _CPU.fullmatch(self.cpu_quota):
            raise ValueError("invalid_cpu_quota")
        if isinstance(self.tasks_max, bool) or not 1 <= self.tasks_max <= 4096:
            raise ValueError("invalid_tasks_limit")
        if isinstance(self.runtime_max_seconds, bool) or not 1 <= self.runtime_max_seconds <= 86400:
            raise ValueError("invalid_runtime_limit")
        if isinstance(self.nofile, bool) or not 16 <= self.nofile <= 65536:
            raise ValueError("invalid_nofile_limit")


@dataclass(frozen=True)
class SandboxResult:
    returncode: int
    stdout: str
    stderr: str
    workspace: str


class SystemdSandboxRunner:
    """Run a package command in a disposable systemd service sandbox."""

    def __init__(
        self,
        *,
        systemd_run: str = "/usr/bin/systemd-run",
        limits: SandboxLimits = SandboxLimits(),
        allowed_environment: Sequence[str] = ("LANG", "LC_ALL", "TZ"),
    ) -> None:
        binary = Path(systemd_run)
        if not binary.is_absolute() or not binary.name:
            raise ValueError("systemd_run_must_be_absolute")
        keys = tuple(allowed_environment)
        if len(set(keys)) != len(keys) or any(not isinstance(k, str) or not _ENV_KEY.fullmatch(k) for k in keys):
            raise ValueError("invalid_environment_allowlist")
        self._systemd_run = str(binary)
        self._limits = limits
        self._allowed_environment = frozenset(keys)

    def run(
        self,
        argv: Sequence[str],
        *,
        package_root: str | Path,
        timeout_seconds: int | None = None,
        environment: Mapping[str, str] | None = None,
    ) -> SandboxResult:
        if isinstance(argv, (str, bytes)) or not argv:
            raise ValueError("argv_must_be_nonempty_sequence")
        if any(not isinstance(arg, str) or not arg or "\x00" in arg for arg in argv):
            raise ValueError("invalid_argv")
        if timeout_seconds is None:
            timeout_seconds = self._limits.runtime_max_seconds
        if isinstance(timeout_seconds, bool) or not 1 <= timeout_seconds <= self._limits.runtime_max_seconds:
            raise ValueError("timeout_out_of_range")

        package = Path(package_root).resolve(strict=True)
        if not package.is_dir():
            raise ValueError("package_root_must_be_directory")
        executable = Path(argv[0])
        if not executable.is_absolute():
            raise ValueError("executable_must_be_absolute")
        executable = executable.resolve(strict=True)
        if not executable.is_file() or not os.access(executable, os.X_OK):
            raise ValueError("executable_not_runnable")
        try:
            executable.relative_to(package)
        except ValueError as exc:
            raise ValueError("executable_outside_package_root") from exc

        clean_env = self._clean_environment({} if environment is None else environment)
        # A unique transient unit gets a unique systemd DynamicUser identity and
        # RuntimeDirectory. This prevents concurrent package runs sharing a UID.
        run_id = secrets.token_hex(12)
        runtime_dir = f"secuagentos-sandbox-{run_id}"
        workspace = Path("/run") / runtime_dir
        command = [
            self._systemd_run, "--quiet", "--wait", "--pipe", "--collect",
            f"--unit={runtime_dir}.service", "--service-type=exec",
            "--property=DynamicUser=yes",
            f"--property=RuntimeDirectory={runtime_dir}",
            "--property=RuntimeDirectoryMode=0700",
            "--property=RuntimeDirectoryPreserve=no",
            f"--working-directory={workspace}",
            "--property=NoNewPrivileges=yes",
            "--property=ProtectSystem=strict",
            "--property=ProtectHome=yes",
            "--property=PrivateTmp=yes",
            "--property=PrivateDevices=yes",
            "--property=ProtectKernelTunables=yes",
            "--property=ProtectKernelModules=yes",
            "--property=ProtectControlGroups=yes",
            "--property=ProtectProc=invisible",
            "--property=ProcSubset=pid",
            "--property=RestrictNamespaces=yes",
            "--property=SystemCallArchitectures=native",
            "--property=RestrictSUIDSGID=yes",
            "--property=LockPersonality=yes",
            "--property=CapabilityBoundingSet=",
            "--property=DevicePolicy=closed",
            "--property=PrivateNetwork=yes",
            f"--property=MemoryMax={self._limits.memory_max}",
            f"--property=CPUQuota={self._limits.cpu_quota}",
            f"--property=TasksMax={self._limits.tasks_max}",
            f"--property=RuntimeMaxSec={timeout_seconds}",
            f"--property=LimitNOFILE={self._limits.nofile}",
            "--property=UMask=0077",
            f"--property=ReadWritePaths={workspace}",
            f"--property=BindReadOnlyPaths={package}",
        ]
        for key, value in clean_env.items():
            command.append(f"--setenv={key}={value}")
        command.extend(["--", str(executable), *argv[1:]])

        try:
            completed = subprocess.run(
                command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, encoding="utf-8",
                errors="replace", timeout=timeout_seconds + 10, check=False,
                shell=False, env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8"},
            )
            return SandboxResult(completed.returncode, completed.stdout, completed.stderr, str(workspace))
        finally:
            shutil.rmtree(workspace, ignore_errors=True)

    def _clean_environment(self, environment: Mapping[str, str]) -> dict[str, str]:
        if not isinstance(environment, Mapping):
            raise ValueError("environment_must_be_mapping")
        clean: dict[str, str] = {}
        for key, value in environment.items():
            if key not in self._allowed_environment or not isinstance(value, str) or "\x00" in value:
                raise ValueError("environment_key_not_allowed")
            clean[key] = value
        return clean
