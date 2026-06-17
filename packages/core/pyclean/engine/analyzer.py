"""
AnalyzerEngine — orchestrates linting via Ruff.

Runs `ruff check` (with JSON output) to produce typed Diagnostic objects
that the CLI, VS Code extension, and report engine all consume.
"""

from __future__ import annotations

from pathlib import Path

from pyclean.config.schema import PyCleanConfig
from pyclean.integrations.ruff import RuffIntegration
from pyclean.models.result import AnalysisResult
from pyclean.utils.python_env import resolve_python
from pyclean.utils.subprocess import SafeRunner


class AnalyzerEngine:
    """Lint Python files using Ruff."""

    def __init__(self, config: PyCleanConfig, runner: SafeRunner | None = None) -> None:
        self.config = config
        self.runner = runner or SafeRunner(timeout_ms=config.timeout_ms)
        self.ruff = RuffIntegration(self.runner)

    def _python(self) -> str:
        return resolve_python()

    def lint(
        self, target: Path, fix: bool = False, extra_args: list[str] | None = None
    ) -> AnalysisResult:
        """
        Lint target file or directory.

        Args:
            target: File or directory to lint.
            fix:    If True, auto-fix safe fixable issues.
        """
        python = self._python()

        if not self.ruff.is_available(python):
            return AnalysisResult(
                command="lint",
                status="error",
                target=target,
                error="Ruff is not installed. Run: pip install ruff",
            )

        run, diagnostics = self.ruff.check(
            python,
            target,
            line_length=self.config.line_length,
            select=self.config.ruff_select or None,
            ignore=self.config.ruff_ignore or None,
            fix=fix,
            extra_args=extra_args or [],
        )

        # Ruff exits 1 when it finds issues (not an error)
        if run.exit_code not in (0, 1):
            return AnalysisResult(
                command="lint",
                status="error",
                target=target,
                error=run.stderr or run.stdout,
            )

        return AnalysisResult(
            command="lint",
            status="success",
            target=target,
            diagnostics=diagnostics,
            stats={
                "issues_found": len(diagnostics),
                "issues_fixed": 0,  # TODO: parse ruff fix output
                "duration_ms": run.duration_ms,
            },
        )

    def check_syntax(self, code: str) -> AnalysisResult:
        """
        Check Python syntax without modifying any file.
        Used by the VS Code extension before formatting.
        """
        from pyclean.utils.fs import temp_python_file

        with temp_python_file(code) as tmp:
            python = self._python()
            run = self.runner.run([python, "-m", "py_compile", str(tmp)])

        if run.exit_code != 0:
            cleaned = run.stderr.replace(str(tmp.parent), "<input>")
            from pyclean.models.result import Diagnostic, DiagnosticSeverity
            return AnalysisResult(
                command="syntax",
                status="error",
                diagnostics=[
                    Diagnostic(
                        rule="SYNTAX",
                        severity=DiagnosticSeverity.ERROR,
                        message=cleaned.strip(),
                        tool="py_compile",
                    )
                ],
            )

        return AnalysisResult(command="syntax", status="success")
