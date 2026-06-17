"""
DoctorEngine — Flutter Doctor-style environment health checker.

Checks every tool PyClean depends on, reports clearly, and offers
automatic fixes where possible.
"""

from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from pyclean.utils.python_env import find_venv, get_python_version, resolve_python
from pyclean.utils.subprocess import SafeRunner


class CheckStatus(str, Enum):
    OK = "ok"
    WARNING = "warning"
    ERROR = "error"
    MISSING = "missing"


@dataclass
class DoctorCheck:
    name: str
    status: CheckStatus
    version: str | None = None
    path: str | None = None
    detail: str | None = None
    fix_hint: str | None = None


@dataclass
class DoctorReport:
    checks: list[DoctorCheck] = field(default_factory=list)
    project_root: Path | None = None

    @property
    def errors(self) -> list[DoctorCheck]:
        return [c for c in self.checks if c.status == CheckStatus.ERROR]

    @property
    def warnings(self) -> list[DoctorCheck]:
        return [c for c in self.checks if c.status == CheckStatus.WARNING]

    @property
    def missing(self) -> list[DoctorCheck]:
        return [c for c in self.checks if c.status == CheckStatus.MISSING]

    @property
    def ok(self) -> list[DoctorCheck]:
        return [c for c in self.checks if c.status == CheckStatus.OK]

    @property
    def is_healthy(self) -> bool:
        return len(self.errors) == 0 and len(self.missing) == 0


class DoctorEngine:
    """Run all environment checks and return a DoctorReport."""

    def __init__(self, runner: SafeRunner | None = None) -> None:
        self.runner = runner or SafeRunner(timeout_ms=10_000)

    def run(self, root: Path | None = None) -> DoctorReport:
        root = root or Path.cwd()
        report = DoctorReport(project_root=root)

        python = resolve_python()

        report.checks += [
            self._check_python(python),
            self._check_venv(root),
            self._check_pip(python),
            self._check_uv(),
            self._check_tool(python, "ruff", "pip install ruff"),
            self._check_tool(python, "black", "pip install black"),
            self._check_tool_optional(python, "ty", "pip install ty"),
            self._check_tool_optional(python, "bandit", "pip install bandit"),
            self._check_tool_optional(python, "vulture", "pip install vulture"),
            self._check_tool_optional(python, "coverage", "pip install coverage"),
            self._check_tool_optional(python, "pytest", "pip install pytest"),
            self._check_git(),
            self._check_config(root),
        ]

        return report

    def _check_python(self, python: str) -> DoctorCheck:
        version = get_python_version(python)
        if not version:
            return DoctorCheck(
                name="Python",
                status=CheckStatus.ERROR,
                detail="Cannot determine Python version",
                fix_hint="Set VIRTUAL_ENV or ensure python3 is on PATH",
            )
        # Warn if < 3.10
        try:
            major, minor = map(int, version.split(".")[:2])
            if (major, minor) < (3, 10):
                return DoctorCheck(
                    name="Python",
                    status=CheckStatus.WARNING,
                    version=version,
                    path=python,
                    detail=f"Python {version} is below minimum (3.10)",
                    fix_hint="Upgrade to Python 3.10+",
                )
        except ValueError:
            pass

        return DoctorCheck(
            name="Python",
            status=CheckStatus.OK,
            version=version,
            path=python,
        )

    def _check_venv(self, root: Path) -> DoctorCheck:
        import os

        active = os.environ.get("VIRTUAL_ENV")
        if active:
            return DoctorCheck(
                name="Virtual Environment",
                status=CheckStatus.OK,
                path=active,
                detail="(active)",
            )
        venv = find_venv(root)
        if venv:
            return DoctorCheck(
                name="Virtual Environment",
                status=CheckStatus.WARNING,
                path=str(venv),
                detail="Found but not activated",
                fix_hint=f"source {venv}/bin/activate",
            )
        return DoctorCheck(
            name="Virtual Environment",
            status=CheckStatus.WARNING,
            detail="Not found",
            fix_hint="python -m venv .venv && source .venv/bin/activate",
        )

    def _check_pip(self, python: str) -> DoctorCheck:
        result = self.runner.run([python, "-m", "pip", "--version"])
        if result.exit_code != 0:
            return DoctorCheck(
                name="pip",
                status=CheckStatus.MISSING,
                fix_hint="python -m ensurepip --upgrade",
            )
        version = result.stdout.split()[1] if result.stdout else "?"
        return DoctorCheck(name="pip", status=CheckStatus.OK, version=version)

    def _check_uv(self) -> DoctorCheck:
        found = shutil.which("uv")
        if not found:
            return DoctorCheck(
                name="uv",
                status=CheckStatus.WARNING,
                detail="Not found (recommended for speed)",
                fix_hint="pip install uv",
            )
        result = self.runner.run(["uv", "--version"])
        version = result.stdout.strip().split()[-1] if result.success else "?"
        return DoctorCheck(name="uv", status=CheckStatus.OK, version=version, path=found)

    def _check_tool(
        self, python: str, tool: str, fix_hint: str
    ) -> DoctorCheck:
        result = self.runner.run([python, "-m", tool, "--version"])
        if result.exit_code != 0:
            return DoctorCheck(
                name=tool,
                status=CheckStatus.ERROR,
                detail=f"{tool} is required but not installed",
                fix_hint=fix_hint,
            )
        version = result.output.strip().split()[-1]
        return DoctorCheck(name=tool, status=CheckStatus.OK, version=version)

    def _check_tool_optional(
        self, python: str, tool: str, fix_hint: str
    ) -> DoctorCheck:
        result = self.runner.run([python, "-m", tool, "--version"])
        if result.exit_code != 0:
            return DoctorCheck(
                name=tool,
                status=CheckStatus.MISSING,
                detail="Not installed (optional)",
                fix_hint=fix_hint,
            )
        version = result.output.strip().split()[-1]
        return DoctorCheck(name=tool, status=CheckStatus.OK, version=version)

    def _check_git(self) -> DoctorCheck:
        found = shutil.which("git")
        if not found:
            return DoctorCheck(
                name="Git",
                status=CheckStatus.WARNING,
                detail="Not found",
                fix_hint="Install Git from https://git-scm.com",
            )
        result = self.runner.run(["git", "--version"])
        version = result.stdout.strip().split()[-1]
        return DoctorCheck(name="Git", status=CheckStatus.OK, version=version, path=found)

    def _check_config(self, root: Path) -> DoctorCheck:
        pyproject = root / "pyproject.toml"
        if pyproject.exists():
            text = pyproject.read_text()
            if "[tool.pyclean]" in text:
                return DoctorCheck(
                    name="PyClean config",
                    status=CheckStatus.OK,
                    path=str(pyproject),
                    detail="[tool.pyclean] section found",
                )
            return DoctorCheck(
                name="PyClean config",
                status=CheckStatus.WARNING,
                path=str(pyproject),
                detail="pyproject.toml found but no [tool.pyclean] section",
                fix_hint="Run: pyclean init",
            )
        return DoctorCheck(
            name="PyClean config",
            status=CheckStatus.WARNING,
            detail="No pyproject.toml found",
            fix_hint="Run: pyclean init",
        )
