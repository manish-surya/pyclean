"""pyupgrade integration — modernize Python syntax to a target version."""

from __future__ import annotations

import re
from pathlib import Path

from pyclean.integrations.base import ToolIntegration
from pyclean.models.result import AnalysisResult, Diagnostic, DiagnosticSeverity, Fix
from pyclean.utils.python_env import resolve_python
from pyclean.utils.subprocess import SafeRunner


class PyUpgradeIntegration(ToolIntegration):
    """Wraps pyupgrade to modernize Python syntax."""

    def __init__(self, runner: SafeRunner | None = None) -> None:
        self.runner = runner or SafeRunner()

    @property
    def name(self) -> str:
        return "pyupgrade"

    def is_available(self, python: str | None = None) -> bool:
        py = python or resolve_python()
        result = self.runner.run([py, "-m", "pyupgrade", "--version"])
        return result.exit_code == 0

    def version(self, python: str | None = None) -> str | None:
        py = python or resolve_python()
        result = self.runner.run([py, "-m", "pyupgrade", "--version"])
        if result.exit_code != 0:
            return None
        match = re.search(r"pyupgrade\s+(\S+)", result.output)
        return match.group(1) if match else result.output.strip()

    def modernize(
        self,
        path: Path,
        target_version: str = "3.10",
        check_only: bool = False,
        python: str | None = None,
    ) -> AnalysisResult:
        """
        Run pyupgrade on a file.

        When check_only=True, uses a temp copy to detect changes without writing.
        """
        py = python or resolve_python()
        flag = self._version_flag(target_version)

        if check_only:
            return self._check_changes(path, flag, py)

        result = self.runner.run([py, "-m", "pyupgrade", flag, str(path)])

        if result.exit_code not in (0, 1):  # 0=no change, 1=changed
            return AnalysisResult(
                target=path,
                status="error",
                error=result.stderr or f"pyupgrade exited {result.exit_code}",
            )

        changed = result.exit_code == 1
        return AnalysisResult(
            target=path,
            status="success",
            diagnostics=[
                Diagnostic(
                    file=path,
                    rule="MODERNIZE",
                    message="File modernized by pyupgrade",
                    severity=DiagnosticSeverity.INFO,
                    fix=Fix(description="Modernized Python syntax", is_auto_fixable=True),
                )
            ]
            if changed
            else [],
        )

    def _check_changes(
        self, path: Path, flag: str, python: str
    ) -> AnalysisResult:
        """Detect changes by running on a temp copy."""
        import tempfile

        original = path.read_bytes()

        with tempfile.NamedTemporaryFile(suffix=".py", delete=False) as tmp:
            tmp_path = Path(tmp.name)
            tmp_path.write_bytes(original)

        try:
            result = self.runner.run([python, "-m", "pyupgrade", flag, str(tmp_path)])
            modified = tmp_path.read_bytes()
        finally:
            tmp_path.unlink(missing_ok=True)

        if result.exit_code not in (0, 1):
            return AnalysisResult(
                target=path,
                status="error",
                error=result.stderr or f"pyupgrade exited {result.exit_code}",
            )

        changed = original != modified
        diagnostics = []
        if changed:
            changes = self._diff_changes(
                original.decode("utf-8", errors="replace"),
                modified.decode("utf-8", errors="replace"),
                path,
            )
            diagnostics.extend(changes)

        return AnalysisResult(target=path, status="success", diagnostics=diagnostics)

    def _diff_changes(
        self, original: str, modified: str, path: Path
    ) -> list[Diagnostic]:
        """Convert unified diff into per-line Diagnostics."""
        import difflib

        orig_lines = original.splitlines(keepends=True)
        mod_lines = modified.splitlines(keepends=True)
        diff = list(difflib.unified_diff(orig_lines, mod_lines, lineterm="", n=0))

        diagnostics: list[Diagnostic] = []
        line_no: int | None = None

        for line in diff:
            m = re.match(r"^@@ -(\d+)(?:,\d+)? \+\d+(?:,\d+)? @@", line)
            if m:
                line_no = int(m.group(1))
                continue
            if line.startswith("-") and not line.startswith("---"):
                old_code = line[1:].strip()
                diagnostics.append(
                    Diagnostic(
                        file=path,
                        line=line_no,
                        rule="MODERNIZE",
                        message=f"Outdated syntax: {old_code[:80]}",
                        severity=DiagnosticSeverity.INFO,
                        fix=Fix(
                            description="Modernize Python syntax",
                            is_auto_fixable=True,
                        ),
                    )
                )
                if line_no is not None:
                    line_no += 1

        return diagnostics or [
            Diagnostic(
                file=path,
                rule="MODERNIZE",
                message="File can be modernized",
                severity=DiagnosticSeverity.INFO,
                fix=Fix(description="Modernize Python syntax", is_auto_fixable=True),
            )
        ]

    @staticmethod
    def _version_flag(target: str) -> str:
        """Convert '3.10' → '--py310-plus'."""
        clean = target.replace(".", "")
        return f"--py{clean}-plus"
