"""Health score models for project-level quality reporting."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CategoryScore(BaseModel):
    """Score for a single quality category (0–100)."""

    model_config = ConfigDict(populate_by_name=True)

    name: str
    score: float  # 0–100, clamped
    weight: float = 1.0
    details: str = ""
    trend: float | None = None  # +/- vs last run
    issues: int = 0
    total: int = 0  # files or lines scanned for this category

    @field_validator("score")
    @classmethod
    def clamp(cls, v: float) -> float:
        return max(0.0, min(100.0, v))

    @property
    def bar(self) -> str:
        """20-cell block progress bar."""
        filled = int(self.score / 5)
        return "█" * filled + "░" * (20 - filled)

    @property
    def label(self) -> str:
        s = self.score
        if s >= 95:
            return "Excellent"
        elif s >= 85:
            return "Good"
        elif s >= 70:
            return "Fair"
        elif s >= 50:
            return "Needs Work"
        return "Poor"

    @property
    def color(self) -> str:
        """Rich color for terminal output."""
        s = self.score
        if s >= 85:
            return "bold green"
        elif s >= 70:
            return "yellow"
        elif s >= 50:
            return "bold yellow"
        return "bold red"


class HealthReport(BaseModel):
    """Overall project health report aggregated from all categories."""

    model_config = ConfigDict(populate_by_name=True)

    categories: list[CategoryScore] = Field(default_factory=list)
    project_root: Path = Field(default_factory=Path)
    files_scanned: int = 0
    duration_ms: int = 0
    version: str = "0.5.0"
    generated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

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
        s = self.overall_score
        if s >= 95:
            return "Excellent"
        elif s >= 85:
            return "Good"
        elif s >= 70:
            return "Fair"
        elif s >= 50:
            return "Needs Work"
        return "Poor"

    @property
    def overall_color(self) -> str:
        s = self.overall_score
        if s >= 85:
            return "bold green"
        elif s >= 70:
            return "yellow"
        elif s >= 50:
            return "bold yellow"
        return "bold red"

    @property
    def overall_bar(self) -> str:
        filled = int(self.overall_score / 5)
        return "█" * filled + "░" * (20 - filled)

    @property
    def recommendations(self) -> list[str]:
        """Auto-generate recommendations from category scores."""
        recs: list[str] = []
        for cat in sorted(self.categories, key=lambda c: c.score):
            if cat.score < 70:
                if cat.name == "Formatting":
                    recs.append("Run `pyclean clean` to fix formatting issues")
                elif cat.name == "Linting":
                    recs.append("Run `pyclean fix` to auto-fix lint issues, then `pyclean review` for manual review")
                elif cat.name == "Type Safety":
                    recs.append("Add type annotations and run `pip install ty` for type checking")
                elif cat.name == "Security":
                    recs.append("Run `pip install bandit && pyclean security` to audit security issues")
                elif cat.name == "Dead Code":
                    recs.append("Run `pyclean fix --select F4` to remove unused imports")
        return recs[:3]  # top 3 most impactful
