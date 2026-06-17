"""ReportEngine — orchestrates all analysis engines and produces a FullReport."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Optional

from pyclean.config import PyCleanConfig
from pyclean.models.report import (
    ALL_SECTIONS,
    FullReport,
    ReportSection,
    SectionName,
)


class ReportEngine:
    """Runs selected analysis engines concurrently and collects results."""

    def __init__(self, config: Optional[PyCleanConfig] = None) -> None:
        self._config = config or PyCleanConfig()

    # ── public API ────────────────────────────────────────────────────────────

    def run(
        self,
        root: Path,
        sections: tuple[SectionName, ...] = ALL_SECTIONS,
        coverage_threshold: float = 0.0,
        coverage_source: Optional[str] = None,
    ) -> FullReport:
        """Run all requested sections concurrently and return a FullReport."""
        report = FullReport(project_root=root)

        runners = {
            "health": lambda: self._run_health(root),
            "security": lambda: self._run_security(root),
            "deadcode": lambda: self._run_deadcode(root),
            "coverage": lambda: self._run_coverage(root, coverage_source, coverage_threshold),
            "testing": lambda: self._run_testing(root),
        }

        # Run selected sections in parallel (max 4 workers)
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = {
                pool.submit(runners[s]): s
                for s in sections
                if s in runners
            }
            results: dict[SectionName, ReportSection] = {}
            for future in as_completed(futures):
                name = futures[future]
                try:
                    section = future.result()
                except Exception as exc:  # noqa: BLE001
                    section = ReportSection(
                        name=name,
                        title=name.title(),
                        passed=False,
                        summary=f"Engine error: {exc}",
                        error=str(exc),
                    )
                results[name] = section

        # Preserve stable section order
        for name in sections:
            if name in results:
                section = results[name]
                report.sections.append(section)
                # Attach raw result object for rich formatting
                if name == "health":
                    report.health = getattr(section, "_raw", None)
                elif name == "security":
                    report.security = getattr(section, "_raw", None)
                elif name == "deadcode":
                    report.deadcode = getattr(section, "_raw", None)
                elif name == "coverage":
                    report.coverage = getattr(section, "_raw", None)
                elif name == "testing":
                    report.testing = getattr(section, "_raw", None)

        return report

    # ── section runners ───────────────────────────────────────────────────────

    def _run_health(self, root: Path) -> ReportSection:
        from pyclean.engine.health import HealthEngine

        t0 = time.monotonic()
        result = HealthEngine(self._config).run(root)
        duration = time.monotonic() - t0

        section = ReportSection(
            name="health",
            title="Project Health",
            passed=result.overall_score >= 70,
            score=result.overall_score,
            summary=f"Score: {result.overall_score:.0f}/100",
            duration_s=duration,
        )
        section._raw = result  # type: ignore[attr-defined]
        return section

    def _run_security(self, root: Path) -> ReportSection:
        from pyclean.engine.security import SecurityEngine

        t0 = time.monotonic()
        result = SecurityEngine(self._config).scan(root)
        duration = time.monotonic() - t0

        section = ReportSection(
            name="security",
            title="Security",
            passed=result.passed,
            summary=result.summary,
            duration_s=duration,
            error=result.error if not result.tool_available else None,
        )
        section._raw = result  # type: ignore[attr-defined]
        return section

    def _run_deadcode(self, root: Path) -> ReportSection:
        from pyclean.engine.deadcode import DeadCodeEngine

        t0 = time.monotonic()
        result = DeadCodeEngine(self._config).scan(root)
        duration = time.monotonic() - t0

        section = ReportSection(
            name="deadcode",
            title="Dead Code",
            passed=result.passed,
            summary=result.summary,
            duration_s=duration,
            error=result.error if not result.tool_available else None,
        )
        section._raw = result  # type: ignore[attr-defined]
        return section

    def _run_coverage(
        self,
        root: Path,
        source: Optional[str],
        threshold: float,
    ) -> ReportSection:
        from pyclean.engine.coverage import CoverageEngine

        t0 = time.monotonic()
        result = CoverageEngine(self._config).run(
            root,
            source=source,
            threshold=threshold,
        )
        duration = time.monotonic() - t0

        score = result.total_pct if result.tool_available else None
        section = ReportSection(
            name="coverage",
            title="Test Coverage",
            passed=result.passed,
            score=score,
            summary=(
                f"{result.total_pct:.1f}% coverage"
                if result.tool_available
                else (result.error or "coverage.py not available")
            ),
            duration_s=duration,
            error=result.error if not result.tool_available else None,
        )
        section._raw = result  # type: ignore[attr-defined]
        return section

    def _run_testing(self, root: Path) -> ReportSection:
        from pyclean.engine.testing import TestEngine

        t0 = time.monotonic()
        result = TestEngine(self._config).run(root)
        duration = time.monotonic() - t0

        section = ReportSection(
            name="testing",
            title="Tests",
            passed=result.success,
            summary=result.summary,
            duration_s=duration,
            error=None if result.tool_available else result.summary,
        )
        section._raw = result  # type: ignore[attr-defined]
        return section
