"""Test run result models."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict


TestStatus = Literal["passed", "failed", "error", "skipped", "xfailed", "xpassed"]


class TestResult(BaseModel):
    """A single test case result."""

    model_config = ConfigDict(populate_by_name=True)

    node_id: str          # e.g. "tests/unit/test_foo.py::TestFoo::test_bar"
    status: TestStatus
    duration_s: float = 0.0
    message: str | None = None   # failure message / traceback excerpt

    @property
    def short_id(self) -> str:
        """Last two parts of node_id for display."""
        parts = self.node_id.split("::")
        return "::".join(parts[-2:]) if len(parts) >= 2 else self.node_id

    @property
    def status_color(self) -> str:
        return {
            "passed": "bold green",
            "failed": "bold red",
            "error": "bold red",
            "skipped": "dim",
            "xfailed": "dim cyan",
            "xpassed": "bold yellow",
        }.get(self.status, "dim")

    @property
    def status_icon(self) -> str:
        return {
            "passed": "✓",
            "failed": "✗",
            "error": "E",
            "skipped": "s",
            "xfailed": "x",
            "xpassed": "X",
        }.get(self.status, "?")


class TestReport(BaseModel):
    """Aggregated test run results."""

    model_config = ConfigDict(populate_by_name=True)

    results: list[TestResult] = []
    project_root: Path = Path(".")
    duration_s: float = 0.0
    tool_available: bool = True
    error: str | None = None

    @property
    def passed(self) -> list[TestResult]:
        return [r for r in self.results if r.status == "passed"]

    @property
    def failed(self) -> list[TestResult]:
        return [r for r in self.results if r.status in ("failed", "error")]

    @property
    def skipped(self) -> list[TestResult]:
        return [r for r in self.results if r.status in ("skipped", "xfailed")]

    @property
    def success(self) -> bool:
        return self.tool_available and len(self.failed) == 0

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def summary(self) -> str:
        if not self.tool_available:
            return "pytest not installed"
        p, f, s = len(self.passed), len(self.failed), len(self.skipped)
        dur = f"{self.duration_s:.2f}s"
        parts = []
        if p:
            parts.append(f"{p} passed")
        if f:
            parts.append(f"{f} failed")
        if s:
            parts.append(f"{s} skipped")
        return f"{', '.join(parts)} in {dur}" if parts else f"0 tests in {dur}"
