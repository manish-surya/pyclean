"""CLI tests for v0.7.0 pyclean report command."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from pyclean.cli.main import app
from pyclean.models.report import FullReport, ReportSection

runner = CliRunner()


def _make_report(passed=True, score=85.0, sections=None):
    """Build a minimal FullReport for mocking."""
    r = FullReport(
        project_root=Path("/tmp/proj"),
        generated_at=datetime(2024, 6, 1, 10, 0, 0),
    )
    if sections is None:
        sections = [
            ReportSection(
                name="health",
                title="Health",
                passed=passed,
                score=score,
                summary=f"Score: {score:.0f}/100",
            )
        ]
    r.sections = sections
    return r


class TestReportHelp:
    def test_help(self):
        result = runner.invoke(app, ["report", "--help"])
        assert result.exit_code == 0
        assert "report" in result.output.lower()

    def test_help_shows_format_option(self):
        result = runner.invoke(app, ["report", "--help"])
        assert "--format" in result.output or "format" in result.output.lower()

    def test_help_shows_output_option(self):
        result = runner.invoke(app, ["report", "--help"])
        assert "--output" in result.output or "output" in result.output.lower()


class TestReportJson:
    def test_json_format_exits_0_when_passed(self, tmp_path):
        mock_report = _make_report(passed=True)

        with patch("pyclean.cli.commands.report.ReportEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, ["report", str(tmp_path), "--format", "json"])

        assert result.exit_code == 0

    def test_json_format_exits_1_when_failed(self, tmp_path):
        mock_report = _make_report(passed=False, score=40.0)

        with patch("pyclean.cli.commands.report.ReportEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, ["report", str(tmp_path), "--format", "json"])

        assert result.exit_code == 1

    def test_json_output_is_valid_json(self, tmp_path):
        mock_report = _make_report(passed=True)

        with patch("pyclean.cli.commands.report.ReportEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, ["report", str(tmp_path), "--format", "json"])

        data = json.loads(result.output)
        assert "overall_passed" in data
        assert "sections" in data

    def test_json_structure(self, tmp_path):
        mock_report = _make_report(passed=True, score=90.0)

        with patch("pyclean.cli.commands.report.ReportEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, ["report", str(tmp_path), "--format", "json"])

        data = json.loads(result.output)
        assert data["overall_passed"] is True
        assert data["overall_score"] == 90.0
        assert len(data["sections"]) == 1


class TestReportMarkdown:
    def test_markdown_format_outputs_markdown(self, tmp_path):
        mock_report = _make_report(passed=True)

        with patch("pyclean.cli.commands.report.ReportEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, ["report", str(tmp_path), "--format", "markdown"])

        assert result.exit_code == 0
        assert "# PyClean Report" in result.output

    def test_markdown_written_to_file(self, tmp_path):
        mock_report = _make_report(passed=True)
        out_file = tmp_path / "report.md"

        with patch("pyclean.cli.commands.report.ReportEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, [
                "report", str(tmp_path),
                "--format", "markdown",
                "--output", str(out_file),
            ])

        assert result.exit_code == 0
        assert out_file.exists()
        content = out_file.read_text()
        assert "# PyClean Report" in content


class TestReportHtml:
    def test_html_format_outputs_html(self, tmp_path):
        mock_report = _make_report(passed=True)

        with patch("pyclean.cli.commands.report.ReportEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, ["report", str(tmp_path), "--format", "html"])

        assert result.exit_code == 0
        assert "<!DOCTYPE html>" in result.output

    def test_html_written_to_file(self, tmp_path):
        mock_report = _make_report(passed=True)
        out_file = tmp_path / "report.html"

        with patch("pyclean.cli.commands.report.ReportEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, [
                "report", str(tmp_path),
                "--format", "html",
                "--output", str(out_file),
            ])

        assert result.exit_code == 0
        assert out_file.exists()
        content = out_file.read_text()
        assert "<!DOCTYPE html>" in content


class TestReportSectionFiltering:
    def test_include_single_section(self, tmp_path):
        mock_report = _make_report()

        with patch("pyclean.cli.commands.report.ReportEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, [
                "report", str(tmp_path),
                "--format", "json",
                "--include", "health",
            ])

        assert result.exit_code in (0, 1)
        # Engine called with sections=("health",)
        call_kwargs = MockEngine.return_value.run.call_args
        assert "sections" in call_kwargs.kwargs
        assert call_kwargs.kwargs["sections"] == ("health",)

    def test_exclude_section(self, tmp_path):
        mock_report = _make_report()

        with patch("pyclean.cli.commands.report.ReportEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, [
                "report", str(tmp_path),
                "--format", "json",
                "--exclude", "testing,coverage",
            ])

        assert result.exit_code in (0, 1)
        call_kwargs = MockEngine.return_value.run.call_args
        sections = call_kwargs.kwargs["sections"]
        assert "testing" not in sections
        assert "coverage" not in sections

    def test_invalid_section_exits_1(self, tmp_path):
        result = runner.invoke(app, [
            "report", str(tmp_path),
            "--include", "nonexistent",
        ])
        assert result.exit_code == 1

    def test_exclude_all_exits_1(self, tmp_path):
        from pyclean.models.report import ALL_SECTIONS
        result = runner.invoke(app, [
            "report", str(tmp_path),
            "--exclude", ",".join(ALL_SECTIONS),
        ])
        assert result.exit_code == 1


class TestReportCoverageOptions:
    def test_coverage_threshold_passed_to_engine(self, tmp_path):
        mock_report = _make_report()

        with patch("pyclean.cli.commands.report.ReportEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            runner.invoke(app, [
                "report", str(tmp_path),
                "--format", "json",
                "--coverage-threshold", "80",
            ])

        call_kwargs = MockEngine.return_value.run.call_args
        assert call_kwargs.kwargs.get("coverage_threshold") == 80.0

    def test_coverage_source_passed_to_engine(self, tmp_path):
        mock_report = _make_report()

        with patch("pyclean.cli.commands.report.ReportEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            runner.invoke(app, [
                "report", str(tmp_path),
                "--format", "json",
                "--coverage-source", "mypackage",
            ])

        call_kwargs = MockEngine.return_value.run.call_args
        assert call_kwargs.kwargs.get("coverage_source") == "mypackage"


class TestVersionV07:
    def test_version_shows_0_7_0(self):
        result = runner.invoke(app, ["--version"])
        assert result.exit_code == 0
        assert "0.7.0" in result.output
