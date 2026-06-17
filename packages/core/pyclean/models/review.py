"""Review session models — track accept/reject state for proposed changes."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, computed_field


class ChangeStatus(str, Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    SKIPPED = "skipped"


class Change(BaseModel):
    """A single proposed change to a file."""

    model_config = ConfigDict(populate_by_name=True)

    id: int
    file: Path
    line_start: int | None = None
    line_end: int | None = None
    rule: str = ""
    message: str = ""
    original: str = ""      # original code snippet
    replacement: str = ""   # proposed code snippet
    status: ChangeStatus = ChangeStatus.PENDING
    tool: str = "ruff"      # which tool proposed this change
    rule_url: str | None = None  # documentation link

    @computed_field  # type: ignore[misc]
    @property
    def is_pending(self) -> bool:
        return self.status == ChangeStatus.PENDING

    @computed_field  # type: ignore[misc]
    @property
    def location(self) -> str:
        """Human-readable file:line location."""
        if self.line_start:
            return f"{self.file.name}:{self.line_start}"
        return str(self.file.name)

    @computed_field  # type: ignore[misc]
    @property
    def has_replacement(self) -> bool:
        return bool(self.replacement and self.replacement != self.original)


class ReviewSession(BaseModel):
    """
    Tracks all proposed changes for an interactive review pass.

    Supports accept / reject / undo / accept-all / reject-all workflows.
    """

    model_config = ConfigDict(populate_by_name=True)

    changes: list[Change] = Field(default_factory=list)
    _cursor: int = 0  # private, managed via methods

    # ── Navigation ──────────────────────────────────────────────────

    def current(self) -> Change | None:
        """Return the change at the current cursor position."""
        pending = self.pending_changes
        if not pending:
            return None
        idx = self._cursor % len(pending)
        return pending[idx]

    def next(self) -> Change | None:
        """Advance to the next pending change."""
        pending = self.pending_changes
        if not pending:
            return None
        self._cursor = (self._cursor + 1) % len(pending)
        return self.current()

    def prev(self) -> Change | None:
        """Go back to the previous pending change."""
        pending = self.pending_changes
        if not pending:
            return None
        self._cursor = (self._cursor - 1) % len(pending)
        return self.current()

    # ── Actions ─────────────────────────────────────────────────────

    def accept(self, change_id: int | None = None) -> None:
        """Accept a change by ID, or the current change if id is None."""
        target_id = change_id if change_id is not None else (
            self.current().id if self.current() else None
        )
        if target_id is None:
            return
        for c in self.changes:
            if c.id == target_id:
                c.status = ChangeStatus.ACCEPTED
                return

    def reject(self, change_id: int | None = None) -> None:
        """Reject a change by ID, or the current change if id is None."""
        target_id = change_id if change_id is not None else (
            self.current().id if self.current() else None
        )
        if target_id is None:
            return
        for c in self.changes:
            if c.id == target_id:
                c.status = ChangeStatus.REJECTED
                return

    def accept_all(self) -> int:
        """Accept all pending changes. Returns count accepted."""
        count = 0
        for c in self.changes:
            if c.status == ChangeStatus.PENDING:
                c.status = ChangeStatus.ACCEPTED
                count += 1
        return count

    def reject_all(self) -> int:
        """Reject all pending changes. Returns count rejected."""
        count = 0
        for c in self.changes:
            if c.status == ChangeStatus.PENDING:
                c.status = ChangeStatus.REJECTED
                count += 1
        return count

    def undo(self) -> Change | None:
        """Reset the last accepted or rejected change back to pending."""
        for c in reversed(self.changes):
            if c.status in (ChangeStatus.ACCEPTED, ChangeStatus.REJECTED):
                c.status = ChangeStatus.PENDING
                return c
        return None

    # ── Queries ─────────────────────────────────────────────────────

    @property
    def pending_changes(self) -> list[Change]:
        return [c for c in self.changes if c.status == ChangeStatus.PENDING]

    @property
    def accepted_changes(self) -> list[Change]:
        return [c for c in self.changes if c.status == ChangeStatus.ACCEPTED]

    @property
    def rejected_changes(self) -> list[Change]:
        return [c for c in self.changes if c.status == ChangeStatus.REJECTED]

    @property
    def is_complete(self) -> bool:
        return len(self.pending_changes) == 0

    @property
    def stats(self) -> dict[str, int]:
        return {
            "total": len(self.changes),
            "pending": len(self.pending_changes),
            "accepted": len(self.accepted_changes),
            "rejected": len(self.rejected_changes),
        }

    # ── Construction ────────────────────────────────────────────────

    @classmethod
    def from_ruff_diagnostics(
        cls, diagnostics: list[Any], base_path: Path | None = None
    ) -> "ReviewSession":
        """
        Build a ReviewSession from a list of Diagnostic objects.

        Only includes diagnostics that have an auto-fixable Fix.
        """
        changes: list[Change] = []
        for i, d in enumerate(diagnostics):
            if d.fix and d.fix.is_auto_fixable:
                changes.append(
                    Change(
                        id=i,
                        file=d.file or (base_path or Path(".")),
                        line_start=d.line,
                        rule=d.rule,
                        message=d.message,
                        original="",  # populated by caller if needed
                        replacement="",
                        tool="ruff",
                        rule_url=d.url,
                    )
                )
        return cls(changes=changes)
