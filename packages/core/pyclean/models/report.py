"""Models for pyclean report — aggregated project quality report."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, computed_field

from pyclean.models.coverage import CoverageReport
from pyclean.models.deadcode import DeadCodeReport
from pyclean.models.security import SecurityReport
from pyclean.models.testing import TestReport

# Re-use health model for the overall score
from pyclean.models.health import HealthReport

ReportFormat = Literal["terminal", "markdown", "html", "json"]
SectionName = Literal["health", "security", "deadcode", "coverage", "testing"]

ALL_SECTIONS: tuple[SectionName, ...] = (
    "health",
    "security",
    "deadcode",
    "coverage",
    "testing",
)


class ReportSection(BaseModel):
    """Metadata about a single section in the report."""

    model_config = ConfigDict(populate_by_name=True)

    name: SectionName
    title: str
    passed: bool
    score: Optional[float] = None          # 0–100, None if not applicable
    summary: str = ""
    duration_s: float = 0.0
    error: Optional[str] = None


class FullReport(BaseModel):
    """Top-level aggregated report for a project."""

    model_config = ConfigDict(populate_by_name=True)

    project_root: Path
    generated_at: datetime = Field(default_factory=datetime.now)
    pyclean_version: str = "0.7.0"

    # Per-section results (None = not included/run)
    health: Optional[HealthReport] = None
    security: Optional[SecurityReport] = None
    deadcode: Optional[DeadCodeReport] = None
    coverage: Optional[CoverageReport] = None
    testing: Optional[TestReport] = None

    sections: list[ReportSection] = Field(default_factory=list)

    @computed_field  # type: ignore[misc]
    @property
    def overall_passed(self) -> bool:
        """True if every included section passed."""
        return all(s.passed for s in self.sections)

    @computed_field  # type: ignore[misc]
    @property
    def overall_score(self) -> Optional[float]:
        """Average score across sections that have a score."""
        scores = [s.score for s in self.sections if s.score is not None]
        if not scores:
            return None
        return round(sum(scores) / len(scores), 1)

    @computed_field  # type: ignore[misc]
    @property
    def failed_sections(self) -> list[ReportSection]:
        return [s for s in self.sections if not s.passed]

    @computed_field  # type: ignore[misc]
    @property
    def project_name(self) -> str:
        return self.project_root.name

    def to_dict(self) -> dict[str, Any]:
        """Serialise to a JSON-safe dict."""
        return {
            "project": str(self.project_root),
            "project_name": self.project_name,
            "generated_at": self.generated_at.isoformat(),
            "pyclean_version": self.pyclean_version,
            "overall_passed": self.overall_passed,
            "overall_score": self.overall_score,
            "sections": [
                {
                    "name": s.name,
                    "title": s.title,
                    "passed": s.passed,
                    "score": s.score,
                    "summary": s.summary,
                    "duration_s": round(s.duration_s, 3),
                    "error": s.error,
                }
                for s in self.sections
            ],
        }
