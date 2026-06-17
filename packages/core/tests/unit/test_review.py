"""Unit tests for the ReviewSession / Change model."""

from pathlib import Path

import pytest

from pyclean.models.review import Change, ChangeStatus, ReviewSession


def _make_change(id: int, rule: str = "E501", fixable: bool = True) -> Change:
    from pyclean.models.result import Diagnostic, DiagnosticSeverity, Fix

    return Change(
        id=id,
        file=Path("test.py"),
        line_start=id,
        rule=rule,
        message=f"Issue {id}",
        tool="ruff",
    )


class TestChange:
    def test_is_pending_initially(self):
        c = _make_change(1)
        assert c.is_pending

    def test_location_with_line(self):
        c = _make_change(1)
        assert "test.py:1" == c.location

    def test_location_without_line(self):
        c = Change(id=1, file=Path("foo.py"), rule="E501", message="x", tool="ruff")
        assert c.location == "foo.py"

    def test_has_replacement_false_when_empty(self):
        c = _make_change(1)
        c.original = ""
        c.replacement = ""
        assert not c.has_replacement

    def test_has_replacement_true(self):
        c = _make_change(1)
        c.original = "x=1"
        c.replacement = "x = 1"
        assert c.has_replacement


class TestReviewSessionNavigation:
    def _session(self, n: int = 3) -> ReviewSession:
        return ReviewSession(changes=[_make_change(i) for i in range(n)])

    def test_current_returns_first_pending(self):
        s = self._session()
        c = s.current()
        assert c is not None
        assert c.id == 0

    def test_next_advances_cursor(self):
        s = self._session()
        s.next()
        assert s.current().id == 1

    def test_prev_wraps_around(self):
        s = self._session(3)
        s.prev()
        # cursor wraps to last
        assert s.current().id == 2

    def test_current_returns_none_when_empty(self):
        s = ReviewSession()
        assert s.current() is None

    def test_next_skips_non_pending(self):
        s = self._session(3)
        s.changes[1].status = ChangeStatus.ACCEPTED
        s.next()
        # cursor should skip the accepted one
        assert s.current() is not None


class TestReviewSessionActions:
    def _session(self, n: int = 3) -> ReviewSession:
        return ReviewSession(changes=[_make_change(i) for i in range(n)])

    def test_accept_current(self):
        s = self._session()
        s.accept()
        assert s.changes[0].status == ChangeStatus.ACCEPTED

    def test_reject_current(self):
        s = self._session()
        s.reject()
        assert s.changes[0].status == ChangeStatus.REJECTED

    def test_accept_by_id(self):
        s = self._session()
        s.accept(change_id=2)
        assert s.changes[2].status == ChangeStatus.ACCEPTED
        assert s.changes[0].status == ChangeStatus.PENDING

    def test_accept_all(self):
        s = self._session()
        count = s.accept_all()
        assert count == 3
        assert all(c.status == ChangeStatus.ACCEPTED for c in s.changes)

    def test_reject_all(self):
        s = self._session()
        count = s.reject_all()
        assert count == 3
        assert all(c.status == ChangeStatus.REJECTED for c in s.changes)

    def test_undo_last_accepted(self):
        s = self._session()
        s.accept()
        undone = s.undo()
        assert undone is not None
        assert undone.status == ChangeStatus.PENDING

    def test_undo_returns_none_when_nothing_to_undo(self):
        s = self._session()
        result = s.undo()
        assert result is None

    def test_is_complete_when_all_decided(self):
        s = self._session()
        s.accept_all()
        assert s.is_complete

    def test_is_complete_false_when_pending(self):
        s = self._session()
        assert not s.is_complete


class TestReviewSessionStats:
    def test_stats_initial(self):
        s = ReviewSession(changes=[_make_change(i) for i in range(4)])
        assert s.stats == {"total": 4, "pending": 4, "accepted": 0, "rejected": 0}

    def test_stats_after_mixed_decisions(self):
        s = ReviewSession(changes=[_make_change(i) for i in range(4)])
        s.accept(0)
        s.accept(1)
        s.reject(2)
        stats = s.stats
        assert stats["accepted"] == 2
        assert stats["rejected"] == 1
        assert stats["pending"] == 1


class TestReviewSessionFromDiagnostics:
    def test_from_ruff_diagnostics_fixable_only(self):
        from pyclean.models.result import Diagnostic, DiagnosticSeverity, Fix

        d1 = Diagnostic(
            rule="E501",
            message="line too long",
            severity=DiagnosticSeverity.WARNING,
            file=Path("f.py"),
            fix=Fix(description="shorten line", is_auto_fixable=True),
        )
        d2 = Diagnostic(
            rule="E302",
            message="expected 2 blank lines",
            severity=DiagnosticSeverity.WARNING,
            file=Path("f.py"),
            fix=None,  # not fixable
        )

        session = ReviewSession.from_ruff_diagnostics([d1, d2])
        assert len(session.changes) == 1
        assert session.changes[0].rule == "E501"

    def test_from_empty_diagnostics(self):
        s = ReviewSession.from_ruff_diagnostics([])
        assert s.changes == []
        assert s.is_complete
