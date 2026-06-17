"""Safe subprocess runner — never uses shell=True, always times out."""

from __future__ import annotations

import asyncio
import os
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class RunResult:
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: float = 0.0

    @property
    def success(self) -> bool:
        return self.exit_code == 0

    @property
    def output(self) -> str:
        """Combined stdout + stderr."""
        parts = [self.stdout, self.stderr]
        return "\n".join(p for p in parts if p).strip()


class SafeRunner:
    """
    Execute external tools safely.

    - Never uses shell=True
    - Always applies a timeout
    - Captures stdout and stderr separately
    - Operates on a specific cwd
    - Isolates tool caches (RUFF_CACHE_DIR etc.)
    """

    def __init__(
        self,
        timeout_ms: int = 30_000,
        cwd: Path | None = None,
        cache_dir: Path | None = None,
    ) -> None:
        self.timeout_ms = timeout_ms
        self.cwd = cwd or Path.cwd()
        self.cache_dir = cache_dir

    def _build_env(self) -> dict[str, str]:
        env = dict(os.environ)
        if self.cache_dir:
            env["RUFF_CACHE_DIR"] = str(self.cache_dir)
        return env

    def run(self, cmd: list[str]) -> RunResult:
        """Synchronous subprocess run."""
        start = time.monotonic()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout_ms / 1000,
                cwd=self.cwd,
                shell=False,
                env=self._build_env(),
            )
            duration = (time.monotonic() - start) * 1000
            return RunResult(
                exit_code=proc.returncode,
                stdout=proc.stdout,
                stderr=proc.stderr,
                duration_ms=duration,
            )
        except subprocess.TimeoutExpired:
            duration = (time.monotonic() - start) * 1000
            return RunResult(
                exit_code=-1,
                stdout="",
                stderr=f"Timed out after {self.timeout_ms}ms",
                duration_ms=duration,
            )
        except FileNotFoundError:
            return RunResult(
                exit_code=127,
                stdout="",
                stderr=f"Command not found: {cmd[0]}",
                duration_ms=0.0,
            )

    async def run_async(self, cmd: list[str]) -> RunResult:
        """Async subprocess run."""
        start = time.monotonic()
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.cwd,
                env=self._build_env(),
            )
            try:
                stdout_b, stderr_b = await asyncio.wait_for(
                    proc.communicate(), timeout=self.timeout_ms / 1000
                )
            except asyncio.TimeoutError:
                proc.kill()
                duration = (time.monotonic() - start) * 1000
                return RunResult(
                    exit_code=-1,
                    stdout="",
                    stderr=f"Timed out after {self.timeout_ms}ms",
                    duration_ms=duration,
                )

            duration = (time.monotonic() - start) * 1000
            return RunResult(
                exit_code=proc.returncode or 0,
                stdout=stdout_b.decode("utf-8", errors="replace"),
                stderr=stderr_b.decode("utf-8", errors="replace"),
                duration_ms=duration,
            )
        except FileNotFoundError:
            return RunResult(
                exit_code=127,
                stdout="",
                stderr=f"Command not found: {cmd[0]}",
                duration_ms=0.0,
            )
