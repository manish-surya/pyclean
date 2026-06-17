"""Security analysis models."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict


Severity = Literal["HIGH", "MEDIUM", "LOW", "UNDEFINED"]
Confidence = Literal["HIGH", "MEDIUM", "LOW", "UNDEFINED"]


class SecurityIssue(BaseModel):
    """A single security finding from Bandit."""

    model_config = ConfigDict(populate_by_name=True)

    test_id: str          # e.g. "B101"
    test_name: str        # e.g. "assert_used"
    severity: Severity
    confidence: Confidence
    message: str
    filename: str
    line_number: int
    col_offset: int = 0
    code: str = ""        # snippet of offending code

    @property
    def severity_rank(self) -> int:
        return {"HIGH": 3, "MEDIUM": 2, "LOW": 1, "UNDEFINED": 0}.get(self.severity, 0)

    @property
    def severity_color(self) -> str:
        return {
            "HIGH": "bold red",
            "MEDIUM": "bold yellow",
            "LOW": "yellow",
            "UNDEFINED": "dim",
        }.get(self.severity, "dim")

    @property
    def location(self) -> str:
        return f"{self.filename}:{self.line_number}"


class SecurityReport(BaseModel):
    """Aggregated security scan results."""

    model_config = ConfigDict(populate_by_name=True)

    issues: list[SecurityIssue] = []
    files_scanned: int = 0
    project_root: Path = Path(".")
    tool: str = "bandit"
    tool_available: bool = True
    error: str | None = None

    @property
    def high(self) -> list[SecurityIssue]:
        return [i for i in self.issues if i.severity == "HIGH"]

    @property
    def medium(self) -> list[SecurityIssue]:
        return [i for i in self.issues if i.severity == "MEDIUM"]

    @property
    def low(self) -> list[SecurityIssue]:
        return [i for i in self.issues if i.severity == "LOW"]

    @property
    def passed(self) -> bool:
        return len(self.high) == 0 and len(self.medium) == 0

    @property
    def summary(self) -> str:
        h, m, l = len(self.high), len(self.medium), len(self.low)
        if not self.tool_available:
            return "bandit not installed"
        if h == 0 and m == 0 and l == 0:
            return "No security issues found ✓"
        return f"HIGH: {h}  MEDIUM: {m}  LOW: {l}"
