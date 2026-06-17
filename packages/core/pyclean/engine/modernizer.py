"""ModernizeEngine — orchestrate pyupgrade across files."""

from __future__ import annotations

from pathlib import Path

from pyclean.config.schema import PyCleanConfig
from pyclean.integrations.pyupgrade import PyUpgradeIntegration
from pyclean.models.result import AnalysisResult, Diagnostic, DiagnosticSeverity, Fix


class ModernizeEngine:
    """
    Runs pyupgrade on Python files to modernize syntax.

    Falls back to a friendly 'not installed' result if pyupgrade is absent.
    """

    def __init__(self, config: PyCleanConfig | None = None) -> None:
        self.config = config or PyCleanConfig()
        self._integration = PyUpgradeIntegration()

    @property
    def target_version(self) -> str:
        return self.config.target_python

    def modernize_file(
        self, path: Path, check_only: bool = False
    ) -> AnalysisResult:
        """Modernize a single file (or check what would change)."""
        if not path.exists():
            return AnalysisResult(
                command="modernize",
                target=path,
                status="error",
                error=f"File not found: {path}",
            )

        if not self._integration.is_available():
            return AnalysisResult(
                command="modernize",
                target=path,
                status="error",
                error=(
                    "pyupgrade is not installed. "
                    "Run `pyclean doctor --fix` or `pip install pyupgrade`."
                ),
            )

        return self._integration.modernize(
            path,
            target_version=self.target_version,
            check_only=check_only,
        )

    def check_file(self, path: Path) -> AnalysisResult:
        """Return what would change without writing."""
        return self.modernize_file(path, check_only=True)

    def modernize_code(self, code: str, filename: str = "input.py") -> tuple[str, list[Diagnostic]]:
        """
        Modernize an in-memory code string.

        Returns (modernized_code, diagnostics).
        """
        import tempfile
        from pathlib import Path

        if not self._integration.is_available():
            return code, []

        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / filename
            f.write_text(code, encoding="utf-8")
            result = self._integration.modernize(
                f,
                target_version=self.target_version,
                check_only=False,
            )
            modernized = f.read_text(encoding="utf-8") if result.status == "success" else code

        return modernized, result.diagnostics
