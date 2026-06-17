"""Ruff integration — format and lint."""

from __future__ import annotations

import json
import re
from pathlib import Path

from pyclean.integrations.base import ToolIntegration
from pyclean.models.result import Diagnostic, DiagnosticSeverity, Fix, ToolResult
from pyclean.utils.subprocess import RunResult, SafeRunner


class RuffIntegration(ToolIntegration):
    """Wraps Ruff for formatting and linting."""

    @property
    def name(self) -> str:
        return "ruff"

    def is_available(self, python: str) -> bool:
        result = self.runner.run([python, "-m", "ruff", "--version"])
        return result.exit_code == 0

    def version(self, python: str) -> str | None:
        result = self.runner.run([python, "-m", "ruff", "--version"])
        if result.exit_code != 0:
            return None
        # 'ruff 0.6.1' → '0.6.1'
        match = re.search(r"ruff\s+(\S+)", result.output)
        return match.group(1) if match else result.output.strip()

    def format(
        self,
        python: str,
        target: Path,
        line_length: int = 88,
        check_only: bool = False,
    ) -> RunResult:
        """Run `ruff format` on target."""
        cmd = [
            python, "-m", "ruff", "format",
            "--line-length", str(line_length),
        ]
        if check_only:
            cmd.append("--check")
        cmd.append(str(target))
        return self.runner.run(cmd)

    def check(
        self,
        python: str,
        target: Path,
        line_length: int = 88,
        select: list[str] | None = None,
        ignore: list[str] | None = None,
        fix: bool = False,
        extra_args: list[str] | None = None,
    ) -> tuple[RunResult, list[Diagnostic]]:
        """
        Run `ruff check` and return the raw result plus parsed Diagnostics.
        """
        cmd = [
            python, "-m", "ruff", "check",
            "--no-cache",
            "--output-format", "json",
            "--line-length", str(line_length),
        ]
        if select:
            cmd += ["--select", ",".join(select)]
        if ignore:
            cmd += ["--ignore", ",".join(ignore)]
        if fix:
            cmd.append("--fix")
        if extra_args:
            cmd.extend(extra_args)
        cmd.append(str(target))

        result = self.runner.run(cmd)
        diagnostics = self._parse_json_output(result.stdout, target)
        return result, diagnostics

    def _parse_json_output(
        self, stdout: str, base: Path
    ) -> list[Diagnostic]:
        if not stdout.strip():
            return []
        try:
            raw = json.loads(stdout)
        except json.JSONDecodeError:
            return []

        diagnostics: list[Diagnostic] = []
        for item in raw:
            fix_data = item.get("fix")
            fix = None
            if fix_data:
                fix = Fix(
                    description=fix_data.get("message", "Auto-fix available"),
                    is_safe=True,
                    is_auto_fixable=True,
                )

            severity = DiagnosticSeverity.WARNING
            code: str = item.get("code", "")
            if code.startswith("E9") or code.startswith("F8"):
                severity = DiagnosticSeverity.ERROR

            loc = item.get("location", {})
            end_loc = item.get("end_location", {})

            diagnostics.append(
                Diagnostic(
                    rule=code,
                    severity=severity,
                    message=item.get("message", ""),
                    file=Path(item["filename"]) if "filename" in item else base,
                    line=loc.get("row"),
                    col=loc.get("column"),
                    end_line=end_loc.get("row"),
                    end_col=end_loc.get("column"),
                    fix=fix,
                    tool="ruff",
                    url=f"https://docs.astral.sh/ruff/rules/{code.lower()}"
                    if code
                    else None,
                )
            )
        return diagnostics
