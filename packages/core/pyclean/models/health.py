"""Health score models for project-level quality reporting."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class CategoryScore(BaseModel):
    """Score for a single quality category."""

    name: str
    score: float  # 0–100
    weight: float = 1.0
    details: str = ""
    trend: float | None = None  # +/- change vs. last run
    issues: int = 0

    @field_validator("score")
    @classmethod
    def clamp(cls, v: float) -> float:
        return max(0.0, min(100.0, v))

    @property
    def bar(self) -> str:
        """ASCII progress bar for terminal output."""
        filled = int(self.score / 5)
        return "█" * filled + "░" * (20 - filled)

    @property
    def label(self) -> str:
        if self.score >= 95:
            return "Excellent"
        elif self.score >= 85:
            return "Good"
        elif self.score >= 70:
            return "Fair"
        elif self.score >= 50:
            return "Needs Work"
        return "Poor"


class HealthReport(BaseModel):
    """Overall project health report aggregated from all categories."""

    project: str = "."
    categories: list[CategoryScore] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    version: str = "0.3.0"

    @property
    def overall_score(self) -> float:
        if not self.categories:
            return 0.0
        total_weight = sum(c.weight for c in self.categories)
        if total_weight == 0:
            return 0.0
        return sum(c.score * c.weight for c in self.categories) / total_weight

    @property
    def overall_label(self) -> str:
        score = self.overall_score
        if score >= 95:
            return "Excellent"
        elif score >= 85:
            return "Good"
        elif score >= 70:
            return "Fair"
        elif score >= 50:
            return "Needs Work"
        return "Poor"

    @property
    def overall_bar(self) -> str:
        filled = int(self.overall_score / 5)
        return "█" * filled + "░" * (20 - filled)
