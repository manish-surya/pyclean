"""
FormatterEngine — orchestrates Ruff format + Black.

Ruff format is the primary formatter (10-100x faster than Black).
Black is an opt-in fallback. Both never execute user code.
"""

from __future__ import annotations

from pathlib import Path

from pyclean.config.schema import PyCleanConfig
from pyclean.integrations.black import BlackIntegration
from pyclean.integrations.ruff import RuffIntegration
from pyclean.models.result import AnalysisResult, Diagnostic, DiagnosticSeverity
from pyclean.utils.fs import temp_python_file
from pyclean.utils.python_env import resolve_python
from pyclean.utils.subprocess import SafeRunner


class FormatterEngine:
    """
    Format Python code using Ruff format (primary) or Black (fallback).

    Can operate on:
    - A code string (for VS Code integration — code in memory)
    - A file path (for CLI — operates on disk)
    """

    def __init__(self, config: PyCleanConfig, runner: SafeRunner | None = None) -> None:
        self.config = config
        self.runner = runner or SafeRunner(timeout_ms=config.timeout_ms)
        self.ruff = RuffIntegration(self.runner)
        self.black = BlackIntegration(self.runner)

    def _python(self) -> str:
        return resolve_python()

    def format_code(self, code: str, check_only: bool = False) -> AnalysisResult:
        """
        Format a code string. Returns AnalysisResult with formatted_code set.
        Used by the VS Code extension (code is in memory, not on disk).
        """
        python = self._python()

        with temp_python_file(code) as tmp:
            result = self._run_format(python, tmp, check_only=check_only)

        if result.status == "error":
            return result

        if check_only:
            # In check mode, formatted_code tells whether there are changes
            result.stats["changed"] = 1 if result.diagnostics else 0
            return result

        # Read the formatted code back
        if result.status == "success":
            # formatted_code is set inside _run_format via tmp file read
            pass

        return result

    def diff_file(self, path: Path) -> str | None:
        """
        Return a unified diff of what formatting would change.

        Returns None if the file needs no changes, or if the formatter
        is unavailable.
        """
        import difflib
        import shutil
        import tempfile

        if not path.exists():
            return None

        python = self._python()
        original = path.read_text(encoding="utf-8")

        # Format a temp copy, compare
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir) / path.name
            tmp.write_text(original, encoding="utf-8")
            result = self._run_format(python, tmp, check_only=False)
            if result.status != "success":
                return None
            modified = tmp.read_text(encoding="utf-8")

        if original == modified:
            return None

        orig_lines = original.splitlines(keepends=True)
        mod_lines = modified.splitlines(keepends=True)
        diff = "".join(
            difflib.unified_diff(
                orig_lines,
                mod_lines,
                fromfile=f"a/{path.name}",
                tofile=f"b/{path.name}",
            )
        )
        return diff or None

    def format_file(self, path: Path, check_only: bool = False) -> AnalysisResult:
        """Format a file on disk."""
        python = self._python()
        return self._run_format(python, path, check_only=check_only)

    def _run_format(
        self, python: str, target: Path, check_only: bool = False
    ) -> AnalysisResult:
        formatter = self.config.formatter

        # Auto: prefer ruff format, fall back to black
        if formatter in ("auto", "ruff"):
            if self.ruff.is_available(python):
                return self._format_with_ruff(python, target, check_only)
            elif formatter == "ruff":
                return AnalysisResult(
                    command="format",
                    status="error",
                    target=target,
                    error="Ruff is not installed. Run: pip install ruff",
                )

        # Black
        if formatter in ("auto", "black") or not self.ruff.is_available(python):
            if self.black.is_available(python):
                return self._format_with_black(python, target, check_only)
            return AnalysisResult(
                command="format",
                status="error",
                target=target,
                error=(
                    "No formatter available. Install Ruff: pip install ruff  "
                    "or Black: pip install black"
                ),
            )

        return AnalysisResult(
            command="format",
            status="error",
            target=target,
            error=f"Unknown formatter: {formatter!r}",
        )

    def _format_with_ruff(
        self, python: str, target: Path, check_only: bool
    ) -> AnalysisResult:
        run = self.ruff.format(
            python, target, line_length=self.config.line_length, check_only=check_only
        )
        diagnostics: list[Diagnostic] = []

        if run.exit_code not in (0, 1):
            return AnalysisResult(
                command="format",
                status="error",
                target=target,
                error=run.stderr or run.stdout,
            )

        if check_only and run.exit_code == 1:
            diagnostics.append(
                Diagnostic(
                    rule="FORMAT",
                    severity=DiagnosticSeverity.INFO,
                    message="File would be reformatted by Ruff",
                    file=target,
                    tool="ruff",
                )
            )

        formatted_code: str | None = None
        if not check_only and run.exit_code == 0:
            formatted_code = target.read_text(encoding="utf-8")

        return AnalysisResult(
            command="format",
            status="success",
            target=target,
            diagnostics=diagnostics,
            formatted_code=formatted_code,
            stats={"duration_ms": run.duration_ms},
        )

    def _format_with_black(
        self, python: str, target: Path, check_only: bool
    ) -> AnalysisResult:
        run = self.black.format(
            python, target, line_length=self.config.line_length, check_only=check_only
        )
        diagnostics: list[Diagnostic] = []

        if run.exit_code not in (0, 1):
            return AnalysisResult(
                command="format",
                status="error",
                target=target,
                error=run.stderr or run.stdout,
            )

        if check_only and run.exit_code == 1:
            diagnostics.append(
                Diagnostic(
                    rule="FORMAT",
                    severity=DiagnosticSeverity.INFO,
                    message="File would be reformatted by Black",
                    file=target,
                    tool="black",
                )
            )

        formatted_code: str | None = None
        if not check_only and run.exit_code == 0:
            formatted_code = target.read_text(encoding="utf-8")

        return AnalysisResult(
            command="format",
            status="success",
            target=target,
            diagnostics=diagnostics,
            formatted_code=formatted_code,
            stats={"duration_ms": run.duration_ms},
        )
