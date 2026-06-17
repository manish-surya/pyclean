"""Coverage report models."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict


class FileCoverage(BaseModel):
    """Coverage data for a single file."""

    model_config = ConfigDict(populate_by_name=True)

    filename: str
    executed_lines: int
    missing_lines: int
    excluded_lines: int
    coverage_pct: float  # 0.0–100.0
    missing_line_numbers: list[int] = []

    @property
    def total_lines(self) -> int:
        return self.executed_lines + self.missing_lines

    @property
    def color(self) -> str:
        if self.coverage_pct >= 90:
            return "bold green"
        elif self.coverage_pct >= 70:
            return "yellow"
        elif self.coverage_pct >= 50:
            return "bold yellow"
        return "bold red"

    @property
    def bar(self) -> str:
        filled = int(self.coverage_pct / 5)
        return "█" * filled + "░" * (20 - filled)


class CoverageReport(BaseModel):
    """Aggregated coverage results."""

    model_config = ConfigDict(populate_by_name=True)

    files: list[FileCoverage] = []
    total_pct: float = 0.0
    project_root: Path = Path(".")
    tool_available: bool = True
    error: str | None = None
    threshold: float = 0.0  # configured minimum; 0 means no threshold

    @property
    def passed(self) -> bool:
        if not self.tool_available:
            return False
        if self.threshold > 0 and self.total_pct < self.threshold:
            return False
        return True

    @property
    def summary(self) -> str:
        if not self.tool_available:
            return "coverage.py not installed"
        return f"{self.total_pct:.1f}% total coverage  ({len(self.files)} file(s))"

    @property
    def overall_color(self) -> str:
        if self.total_pct >= 90:
            return "bold green"
        elif self.total_pct >= 70:
            return "yellow"
        elif self.total_pct >= 50:
            return "bold yellow"
        return "bold red"
