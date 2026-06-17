"""Dead code analysis models."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict


DeadCodeType = Literal["attribute", "class", "function", "import", "method", "property", "variable", "unreachable"]


class DeadCodeItem(BaseModel):
    """A single dead code finding from Vulture."""

    model_config = ConfigDict(populate_by_name=True)

    name: str
    kind: DeadCodeType
    filename: str
    line_number: int
    confidence: int  # 60, 80, or 100

    @property
    def location(self) -> str:
        return f"{self.filename}:{self.line_number}"

    @property
    def confidence_color(self) -> str:
        if self.confidence >= 90:
            return "bold red"
        elif self.confidence >= 70:
            return "yellow"
        return "dim"

    @property
    def confidence_label(self) -> str:
        if self.confidence >= 90:
            return "High"
        elif self.confidence >= 70:
            return "Medium"
        return "Low"


class DeadCodeReport(BaseModel):
    """Dead code analysis results."""

    model_config = ConfigDict(populate_by_name=True)

    items: list[DeadCodeItem] = []
    files_scanned: int = 0
    project_root: Path = Path(".")
    tool: str = "vulture"
    tool_available: bool = True
    error: str | None = None

    @property
    def by_kind(self) -> dict[str, list[DeadCodeItem]]:
        result: dict[str, list[DeadCodeItem]] = {}
        for item in self.items:
            result.setdefault(item.kind, []).append(item)
        return result

    @property
    def high_confidence(self) -> list[DeadCodeItem]:
        return [i for i in self.items if i.confidence >= 90]

    @property
    def passed(self) -> bool:
        return len(self.high_confidence) == 0

    @property
    def summary(self) -> str:
        if not self.tool_available:
            return "vulture not installed"
        n = len(self.items)
        if n == 0:
            return "No dead code found ✓"
        high = len(self.high_confidence)
        return f"{n} item(s) found  ({high} high-confidence)"
