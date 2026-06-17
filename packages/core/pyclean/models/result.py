"""Shared result and diagnostic models used across all engine modules."""

from __future__ import annotations

from enum import Enum
from pathlib import Path

from pydantic import BaseModel, Field


class DiagnosticSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"
    HINT = "hint"


class Fix(BaseModel):
    """A suggested or auto-applicable fix for a diagnostic."""

    description: str
    patch: str | None = None  # unified diff patch
    is_safe: bool = True
    is_auto_fixable: bool = False


class Diagnostic(BaseModel):
    """A single issue found by an analysis tool."""

    rule: str
    severity: DiagnosticSeverity = DiagnosticSeverity.WARNING
    message: str
    file: Path | None = None
    line: int | None = None
    col: int | None = None
    end_line: int | None = None
    end_col: int | None = None
    fix: Fix | None = None
    tool: str = ""
    url: str | None = None  # link to rule documentation

    @property
    def location(self) -> str:
        parts = []
        if self.file:
            parts.append(str(self.file))
        if self.line is not None:
            parts.append(str(self.line))
            if self.col is not None:
                parts.append(str(self.col))
        return ":".join(parts)


class ToolResult(BaseModel):
    """Raw result from running an external tool."""

    tool: str
    success: bool
    exit_code: int = 0
    stdout: str = ""
    stderr: str = ""
    duration_ms: float = 0.0


class AnalysisResult(BaseModel):
    """Aggregated result from an engine operation."""

    command: str
    status: str = "success"  # "success" | "error" | "warning"
    target: Path | None = None
    diagnostics: list[Diagnostic] = Field(default_factory=list)
    formatted_code: str | None = None  # for clean/fix commands
    original_code: str | None = None
    tool_results: list[ToolResult] = Field(default_factory=list)
    stats: dict[str, int | float] = Field(default_factory=dict)
    error: str | None = None
    version: str = "0.3.0"

    @property
    def has_errors(self) -> bool:
        return any(d.severity == DiagnosticSeverity.ERROR for d in self.diagnostics)

    @property
    def issue_count(self) -> int:
        return len(self.diagnostics)

    @property
    def fixable_count(self) -> int:
        return sum(
            1 for d in self.diagnostics if d.fix and d.fix.is_auto_fixable
        )
