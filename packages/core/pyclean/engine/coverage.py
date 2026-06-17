"""CoverageEngine — run tests with coverage.py and parse results."""

from __future__ import annotations

import json
from pathlib import Path

from pyclean.config.schema import PyCleanConfig
from pyclean.models.coverage import CoverageReport, FileCoverage
from pyclean.utils.python_env import resolve_python
from pyclean.utils.subprocess import SafeRunner


class CoverageEngine:
    """
    Run pytest under coverage.py and return a structured CoverageReport.

    Flow:
      1. `python -m pytest --cov=<source> --cov-report=json --quiet`
      2. Parse `coverage.json`
    """

    def __init__(
        self,
        config: PyCleanConfig | None = None,
        runner: SafeRunner | None = None,
    ) -> None:
        self.config = config or PyCleanConfig()
        self._runner = runner or SafeRunner(timeout_ms=max(self.config.timeout_ms, 120_000))

    def is_available(self, python: str | None = None) -> bool:
        py = python or resolve_python()
        r = self._runner.run([py, "-m", "coverage", "--version"])
        return r.exit_code == 0

    def run(
        self,
        root: Path,
        source: str | None = None,
        threshold: float = 0.0,
        test_args: list[str] | None = None,
    ) -> CoverageReport:
        """
        Run pytest with coverage under *root*.

        Args:
            root: Project root directory.
            source: Python package/module to measure (default: auto-detect).
            threshold: Minimum coverage percentage; exit 1 if below.
            test_args: Extra args passed to pytest.
        """
        py = resolve_python()

        if not self.is_available(py):
            return CoverageReport(
                tool_available=False,
                project_root=root,
                error="coverage.py not installed. Run: pip install pytest-cov",
            )

        # Determine source
        src = source or self._detect_source(root)

        # Build command
        cov_json = root / ".coverage_report.json"
        cmd = [
            py, "-m", "pytest",
            f"--cov={src}",
            "--cov-report=json:.coverage_report.json",
            "--tb=no",
            "-q",
            "--no-header",
            *(test_args or []),
            str(root),
        ]

        self._runner.run(cmd)  # exit code from pytest doesn't matter for coverage

        # Parse JSON report
        if not cov_json.exists():
            return CoverageReport(
                tool_available=True,
                project_root=root,
                threshold=threshold,
                error="No coverage report generated. Make sure pytest-cov is installed.",
            )

        try:
            return self._parse_json_report(cov_json, root, threshold)
        except Exception as exc:
            return CoverageReport(
                tool_available=True,
                project_root=root,
                threshold=threshold,
                error=f"Failed to parse coverage report: {exc}",
            )
        finally:
            # Clean up temp report
            if cov_json.exists():
                cov_json.unlink()

    def _detect_source(self, root: Path) -> str:
        """Try to detect the main package name from pyproject.toml or src layout."""
        # src layout
        src_dir = root / "src"
        if src_dir.is_dir():
            pkgs = [d.name for d in src_dir.iterdir() if d.is_dir() and (d / "__init__.py").exists()]
            if pkgs:
                return pkgs[0]

        # top-level package
        pkgs = [d.name for d in root.iterdir() if d.is_dir() and (d / "__init__.py").exists()
                and not d.name.startswith((".", "_", "test"))]
        if pkgs:
            return pkgs[0]

        return "."

    def _parse_json_report(self, report_path: Path, root: Path, threshold: float) -> CoverageReport:
        data = json.loads(report_path.read_text(encoding="utf-8"))
        totals = data.get("totals", {})
        total_pct = float(totals.get("percent_covered", 0.0))

        files: list[FileCoverage] = []
        for filename, fdata in data.get("files", {}).items():
            summary = fdata.get("summary", {})
            executed = summary.get("covered_lines", 0)
            missing = summary.get("missing_lines", 0)
            excluded = summary.get("excluded_lines", 0)
            pct = float(summary.get("percent_covered", 0.0))
            missing_nums = fdata.get("missing_lines", [])

            # Make filename relative to root
            try:
                rel = str(Path(filename).relative_to(root))
            except ValueError:
                rel = filename

            files.append(FileCoverage(
                filename=rel,
                executed_lines=executed,
                missing_lines=missing,
                excluded_lines=excluded,
                coverage_pct=round(pct, 1),
                missing_line_numbers=missing_nums[:20],  # cap for display
            ))

        files.sort(key=lambda f: f.coverage_pct)

        return CoverageReport(
            files=files,
            total_pct=round(total_pct, 1),
            project_root=root,
            tool_available=True,
            threshold=threshold,
        )
