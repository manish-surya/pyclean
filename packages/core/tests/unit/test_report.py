"""Unit tests for FullReport model and report formatters."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from pyclean.models.report import ALL_SECTIONS, FullReport, ReportSection


# ── Helpers ───────────────────────────────────────────────────────────────────

def _section(name="health", passed=True, score=80.0, summary="ok"):
    return ReportSection(name=name, title=name.title(), passed=passed, score=score, summary=summary)


def _report(sections=None):
    r = FullReport(
        project_root=Path("/tmp/myproject"),
        generated_at=datetime(2024, 1, 15, 12, 0, 0),
    )
    if sections is not None:
        r.sections = sections
    return r


# ── ReportSection ─────────────────────────────────────────────────────────────

class TestReportSection:
    def test_basic_fields(self):
        s = _section()
        assert s.name == "health"
        assert s.title == "Health"
        assert s.passed is True
        assert s.score == 80.0

    def test_error_section(self):
        s = ReportSection(name="security", title="Security", passed=False, error="bandit not found")
        assert s.error == "bandit not found"
        assert s.passed is False


# ── FullReport ────────────────────────────────────────────────────────────────

class TestFullReport:
    def test_overall_passed_all_pass(self):
        r = _report([_section("health", True), _section("security", True)])
        assert r.overall_passed is True

    def test_overall_passed_one_fails(self):
        r = _report([_section("health", True), _section("security", False)])
        assert r.overall_passed is False

    def test_overall_passed_empty(self):
        r = _report([])
        assert r.overall_passed is True  # vacuously true

    def test_overall_score_average(self):
        r = _report([
            _section("health", True, score=80.0),
            _section("security", True, score=60.0),
        ])
        assert r.overall_score == 70.0

    def test_overall_score_none_when_no_scores(self):
        s = ReportSection(name="health", title="Health", passed=True, score=None)
        r = _report([s])
        assert r.overall_score is None

    def test_failed_sections_filter(self):
        r = _report([
            _section("health", True),
            _section("security", False),
            _section("deadcode", False),
        ])
        assert len(r.failed_sections) == 2
        assert all(not s.passed for s in r.failed_sections)

    def test_project_name(self):
        r = _report()
        assert r.project_name == "myproject"

    def test_to_dict_keys(self):
        r = _report([_section()])
        d = r.to_dict()
        assert "project" in d
        assert "overall_passed" in d
        assert "overall_score" in d
        assert "sections" in d
        assert len(d["sections"]) == 1

    def test_to_dict_section_keys(self):
        r = _report([_section("health", True, 75.0, "Score: 75/100")])
        d = r.to_dict()
        sec = d["sections"][0]
        assert sec["name"] == "health"
        assert sec["passed"] is True
        assert sec["score"] == 75.0

    def test_all_sections_constant(self):
        assert "health" in ALL_SECTIONS
        assert "security" in ALL_SECTIONS
        assert "deadcode" in ALL_SECTIONS
        assert "coverage" in ALL_SECTIONS
        assert "testing" in ALL_SECTIONS


# ── Markdown formatter ────────────────────────────────────────────────────────

class TestMarkdownFormatter:
    def _make(self, passed=True):
        r = _report([
            _section("health", passed, 80.0, "Score: 80/100"),
            _section("security", True, None, "No security issues found ✓"),
        ])
        return r

    def test_contains_project_name(self):
        from pyclean.formatters.markdown import format_markdown
        md = format_markdown(self._make())
        assert "myproject" in md

    def test_passed_status(self):
        from pyclean.formatters.markdown import format_markdown
        md = format_markdown(self._make(passed=True))
        assert "PASSED" in md

    def test_failed_status(self):
        from pyclean.formatters.markdown import format_markdown
        md = format_markdown(self._make(passed=False))
        assert "FAILED" in md

    def test_contains_summary_table(self):
        from pyclean.formatters.markdown import format_markdown
        md = format_markdown(self._make())
        assert "| Section |" in md
        assert "| Health |" in md

    def test_contains_section_headers(self):
        from pyclean.formatters.markdown import format_markdown
        md = format_markdown(self._make())
        assert "## " in md

    def test_failed_sections_listed(self):
        from pyclean.formatters.markdown import format_markdown
        r = _report([
            _section("health", False, 40.0, "Score: 40/100"),
            _section("security", True, None, "Clean"),
        ])
        md = format_markdown(r)
        assert "Failed Sections" in md

    def test_no_failed_sections_block_when_all_pass(self):
        from pyclean.formatters.markdown import format_markdown
        md = format_markdown(self._make(passed=True))
        assert "Failed Sections" not in md

    def test_generated_at_present(self):
        from pyclean.formatters.markdown import format_markdown
        md = format_markdown(self._make())
        assert "2024-01-15" in md


# ── JSON formatter ────────────────────────────────────────────────────────────

class TestJsonFormatter:
    def _make(self):
        r = _report([_section("health", True, 80.0, "Score: 80/100")])
        return r

    def test_valid_json(self):
        from pyclean.formatters.json_fmt import format_json
        out = format_json(self._make())
        data = json.loads(out)
        assert isinstance(data, dict)

    def test_top_level_keys(self):
        from pyclean.formatters.json_fmt import format_json
        data = json.loads(format_json(self._make()))
        assert "project" in data
        assert "overall_passed" in data
        assert "sections" in data

    def test_section_present(self):
        from pyclean.formatters.json_fmt import format_json
        data = json.loads(format_json(self._make()))
        assert len(data["sections"]) == 1
        assert data["sections"][0]["name"] == "health"

    def test_overall_score_in_json(self):
        from pyclean.formatters.json_fmt import format_json
        data = json.loads(format_json(self._make()))
        assert data["overall_score"] == 80.0

    def test_generated_at_present(self):
        from pyclean.formatters.json_fmt import format_json
        data = json.loads(format_json(self._make()))
        assert "2024-01-15" in data["generated_at"]


# ── HTML formatter ────────────────────────────────────────────────────────────

class TestHtmlFormatter:
    def _make(self, passed=True):
        r = _report([_section("health", passed, 80.0, "Score: 80/100")])
        return r

    def test_is_valid_html_fragment(self):
        from pyclean.formatters.html import format_html
        html = format_html(self._make())
        assert "<!DOCTYPE html>" in html
        assert "</html>" in html

    def test_contains_project_name(self):
        from pyclean.formatters.html import format_html
        html = format_html(self._make())
        assert "myproject" in html

    def test_passed_badge(self):
        from pyclean.formatters.html import format_html
        html = format_html(self._make(passed=True))
        assert "PASSED" in html

    def test_failed_badge(self):
        from pyclean.formatters.html import format_html
        html = format_html(self._make(passed=False))
        assert "FAILED" in html

    def test_contains_table(self):
        from pyclean.formatters.html import format_html
        html = format_html(self._make())
        assert "<table>" in html

    def test_html_escape_helper_escapes_lt_gt(self):
        """_e() must escape < and > to prevent XSS."""
        from pyclean.formatters.html import _e
        assert "&lt;" in _e("<")
        assert "&gt;" in _e(">")
        assert "&amp;" in _e("&")
        assert "<" not in _e("<script>")
        assert ">" not in _e("</script>")
