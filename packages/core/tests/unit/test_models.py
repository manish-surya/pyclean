"""Unit tests for data models."""

from pathlib import Path

import pytest

from pyclean.models.result import (
    AnalysisResult,
    Diagnostic,
    DiagnosticSeverity,
    Fix,
    ToolResult,
)
from pyclean.models.health import CategoryScore, HealthReport


class TestDiagnostic:
    def test_location_with_all_fields(self):
        d = Diagnostic(
            rule="E501",
            message="Line too long",
            file=Path("foo.py"),
            line=42,
            col=89,
        )
        assert d.location == "foo.py:42:89"

    def test_location_file_only(self):
        d = Diagnostic(rule="E501", message="x", file=Path("bar.py"))
        assert d.location == "bar.py"

    def test_location_empty(self):
        d = Diagnostic(rule="E501", message="x")
        assert d.location == ""

    def test_severity_default(self):
        d = Diagnostic(rule="W291", message="trailing whitespace")
        assert d.severity == DiagnosticSeverity.WARNING

    def test_fix_is_auto_fixable(self):
        fix = Fix(description="Remove trailing whitespace", is_auto_fixable=True)
        d = Diagnostic(rule="W291", message="x", fix=fix)
        assert d.fix is not None
        assert d.fix.is_auto_fixable


class TestAnalysisResult:
    def test_has_errors_true(self):
        r = AnalysisResult(
            command="lint",
            diagnostics=[Diagnostic(rule="F", message="x", severity=DiagnosticSeverity.ERROR)],
        )
        assert r.has_errors

    def test_has_errors_false(self):
        r = AnalysisResult(
            command="lint",
            diagnostics=[Diagnostic(rule="W", message="x", severity=DiagnosticSeverity.WARNING)],
        )
        assert not r.has_errors

    def test_issue_count(self):
        r = AnalysisResult(
            command="lint",
            diagnostics=[
                Diagnostic(rule="A", message="x"),
                Diagnostic(rule="B", message="y"),
            ],
        )
        assert r.issue_count == 2

    def test_fixable_count(self):
        r = AnalysisResult(
            command="lint",
            diagnostics=[
                Diagnostic(rule="A", message="x", fix=Fix(description=".", is_auto_fixable=True)),
                Diagnostic(rule="B", message="y", fix=Fix(description=".", is_auto_fixable=False)),
                Diagnostic(rule="C", message="z"),
            ],
        )
        assert r.fixable_count == 1

    def test_empty_result(self):
        r = AnalysisResult(command="clean")
        assert r.issue_count == 0
        assert not r.has_errors
        assert r.status == "success"


class TestCategoryScore:
    def test_score_clamped_high(self):
        s = CategoryScore(name="Formatting", score=150.0)
        assert s.score == 100.0

    def test_score_clamped_low(self):
        s = CategoryScore(name="Formatting", score=-10.0)
        assert s.score == 0.0

    def test_label_excellent(self):
        s = CategoryScore(name="x", score=98.0)
        assert s.label == "Excellent"

    def test_label_poor(self):
        s = CategoryScore(name="x", score=20.0)
        assert s.label == "Poor"

    def test_bar_length(self):
        s = CategoryScore(name="x", score=50.0)
        assert len(s.bar) == 20


class TestHealthReport:
    def test_overall_score_weighted(self):
        r = HealthReport(
            categories=[
                CategoryScore(name="A", score=80.0, weight=2.0),
                CategoryScore(name="B", score=60.0, weight=1.0),
            ]
        )
        # (80*2 + 60*1) / (2+1) = 220/3 ≈ 73.33
        assert abs(r.overall_score - 220 / 3) < 0.01

    def test_overall_score_empty(self):
        r = HealthReport()
        assert r.overall_score == 0.0

    def test_overall_label(self):
        r = HealthReport(
            categories=[CategoryScore(name="x", score=90.0)]
        )
        assert r.overall_label == "Good"
