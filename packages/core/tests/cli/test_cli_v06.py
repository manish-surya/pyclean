"""CLI tests for v0.6.0 commands: security, deadcode, coverage, test, benchmark, profile."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from pyclean.cli.main import app

runner = CliRunner()


# ── pyclean security ──────────────────────────────────────────────────────────

class TestSecurityCommand:
    def test_help(self):
        result = runner.invoke(app, ["security", "--help"])
        assert result.exit_code == 0
        assert "security" in result.output.lower() or "bandit" in result.output.lower()

    def test_unavailable_tool(self, tmp_path):
        from pyclean.models.security import SecurityReport
        mock_report = SecurityReport(tool_available=False, error="bandit not installed")

        with patch("pyclean.cli.commands.security.SecurityEngine") as MockEngine:
            MockEngine.return_value.scan.return_value = mock_report
            result = runner.invoke(app, ["security", str(tmp_path)])

        assert result.exit_code in (0, 1)
        assert "bandit" in result.output.lower()

    def test_clean_scan_exits_0(self, tmp_path):
        from pyclean.models.security import SecurityReport
        mock_report = SecurityReport(tool_available=True, files_scanned=5)

        with patch("pyclean.cli.commands.security.SecurityEngine") as MockEngine:
            MockEngine.return_value.scan.return_value = mock_report
            result = runner.invoke(app, ["security", str(tmp_path), "--json"])

        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["passed"] is True

    def test_high_severity_exits_1(self, tmp_path):
        from pyclean.models.security import SecurityIssue, SecurityReport
        issue = SecurityIssue(
            test_id="B102", test_name="exec_used", severity="HIGH",
            confidence="HIGH", message="exec() detected", filename="f.py", line_number=1,
        )
        mock_report = SecurityReport(tool_available=True, issues=[issue], files_scanned=1)

        with patch("pyclean.cli.commands.security.SecurityEngine") as MockEngine:
            MockEngine.return_value.scan.return_value = mock_report
            result = runner.invoke(app, ["security", str(tmp_path), "--json"])

        assert result.exit_code == 1
        data = json.loads(result.output)
        assert data["counts"]["high"] == 1

    def test_json_output_structure(self, tmp_path):
        from pyclean.models.security import SecurityReport
        mock_report = SecurityReport(tool_available=True, files_scanned=2)

        with patch("pyclean.cli.commands.security.SecurityEngine") as MockEngine:
            MockEngine.return_value.scan.return_value = mock_report
            result = runner.invoke(app, ["security", str(tmp_path), "--json"])

        data = json.loads(result.output)
        assert "tool" in data
        assert "issues" in data
        assert "counts" in data


# ── pyclean deadcode ──────────────────────────────────────────────────────────

class TestDeadcodeCommand:
    def test_help(self):
        result = runner.invoke(app, ["deadcode", "--help"])
        assert result.exit_code == 0

    def test_clean_scan_exits_0(self, tmp_path):
        from pyclean.models.deadcode import DeadCodeReport
        mock_report = DeadCodeReport(tool_available=True, files_scanned=3)

        with patch("pyclean.cli.commands.deadcode.DeadCodeEngine") as MockEngine:
            MockEngine.return_value.scan.return_value = mock_report
            result = runner.invoke(app, ["deadcode", str(tmp_path), "--json"])

        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["passed"] is True

    def test_high_confidence_exits_1(self, tmp_path):
        from pyclean.models.deadcode import DeadCodeItem, DeadCodeReport
        item = DeadCodeItem(name="old_func", kind="function", filename="f.py",
                            line_number=1, confidence=100)
        mock_report = DeadCodeReport(tool_available=True, items=[item])

        with patch("pyclean.cli.commands.deadcode.DeadCodeEngine") as MockEngine:
            MockEngine.return_value.scan.return_value = mock_report
            result = runner.invoke(app, ["deadcode", str(tmp_path), "--json"])

        assert result.exit_code == 1
        data = json.loads(result.output)
        assert data["counts"]["high_confidence"] == 1

    def test_unavailable_tool(self, tmp_path):
        from pyclean.models.deadcode import DeadCodeReport
        mock_report = DeadCodeReport(tool_available=False, error="vulture not installed")

        with patch("pyclean.cli.commands.deadcode.DeadCodeEngine") as MockEngine:
            MockEngine.return_value.scan.return_value = mock_report
            result = runner.invoke(app, ["deadcode", str(tmp_path)])

        assert "vulture" in result.output.lower()


# ── pyclean coverage ──────────────────────────────────────────────────────────

class TestCoverageCommand:
    def test_help(self):
        result = runner.invoke(app, ["coverage", "--help"])
        assert result.exit_code == 0

    def test_passes_threshold(self, tmp_path):
        from pyclean.models.coverage import CoverageReport
        mock_report = CoverageReport(tool_available=True, total_pct=85.0, threshold=80.0)

        with patch("pyclean.cli.commands.coverage.CoverageEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, ["coverage", str(tmp_path), "--threshold", "80", "--json"])

        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["passed"] is True

    def test_fails_threshold(self, tmp_path):
        from pyclean.models.coverage import CoverageReport
        mock_report = CoverageReport(tool_available=True, total_pct=65.0, threshold=80.0)

        with patch("pyclean.cli.commands.coverage.CoverageEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, ["coverage", str(tmp_path), "--threshold", "80", "--json"])

        assert result.exit_code == 1
        data = json.loads(result.output)
        assert data["passed"] is False

    def test_unavailable(self, tmp_path):
        from pyclean.models.coverage import CoverageReport
        mock_report = CoverageReport(tool_available=False, error="coverage.py not installed")

        with patch("pyclean.cli.commands.coverage.CoverageEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, ["coverage", str(tmp_path)])

        assert "coverage" in result.output.lower()


# ── pyclean test ──────────────────────────────────────────────────────────────

class TestTestCommand:
    def test_help(self):
        result = runner.invoke(app, ["test", "--help"])
        assert result.exit_code == 0

    def test_all_pass_exits_0(self, tmp_path):
        from pyclean.models.testing import TestReport, TestResult
        mock_report = TestReport(
            results=[TestResult(node_id="test_a", status="passed"),
                     TestResult(node_id="test_b", status="passed")],
            project_root=tmp_path,
            duration_s=0.5,
        )

        with patch("pyclean.cli.commands.test.TestEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, ["test", str(tmp_path), "--json"])

        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["success"] is True
        assert data["passed"] == 2

    def test_failure_exits_1(self, tmp_path):
        from pyclean.models.testing import TestReport, TestResult
        mock_report = TestReport(
            results=[TestResult(node_id="test_a", status="failed", message="AssertionError")],
            project_root=tmp_path,
            duration_s=0.1,
        )

        with patch("pyclean.cli.commands.test.TestEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, ["test", str(tmp_path), "--json"])

        assert result.exit_code == 1
        data = json.loads(result.output)
        assert data["success"] is False
        assert len(data["failures"]) == 1

    def test_json_structure(self, tmp_path):
        from pyclean.models.testing import TestReport
        mock_report = TestReport(project_root=tmp_path, tool_available=True, duration_s=0.0)

        with patch("pyclean.cli.commands.test.TestEngine") as MockEngine:
            MockEngine.return_value.run.return_value = mock_report
            result = runner.invoke(app, ["test", str(tmp_path), "--json"])

        data = json.loads(result.output)
        assert "success" in data
        assert "total" in data
        assert "passed" in data
        assert "failed" in data


# ── pyclean benchmark ──────────────────────────────────────────────────────────

class TestBenchmarkCommand:
    def test_help(self):
        result = runner.invoke(app, ["benchmark", "--help"])
        assert result.exit_code == 0

    def test_simple_stmt(self):
        result = runner.invoke(app, ["benchmark", "--stmt", "1+1", "--number", "10", "--repeat", "2"])
        assert result.exit_code == 0

    def test_json_output(self):
        result = runner.invoke(app, [
            "benchmark", "--stmt", "sum(range(10))",
            "--number", "100", "--repeat", "3", "--json"
        ])
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert "per_iteration_us" in data
        assert "best" in data["per_iteration_us"]

    def test_no_args_exits_1(self):
        result = runner.invoke(app, ["benchmark"])
        assert result.exit_code == 1


# ── pyclean profile ───────────────────────────────────────────────────────────

class TestProfileCommand:
    def test_help(self):
        result = runner.invoke(app, ["profile", "--help"])
        assert result.exit_code == 0

    def test_profiles_simple_script(self, tmp_path):
        script = tmp_path / "hello.py"
        script.write_text("x = sum(range(100))\n")
        result = runner.invoke(app, ["profile", str(script)])
        assert result.exit_code == 0

    def test_json_output(self, tmp_path):
        script = tmp_path / "hello.py"
        script.write_text("x = [i**2 for i in range(50)]\n")
        result = runner.invoke(app, ["profile", str(script), "--json"])
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert "hotspots" in data
        assert "target" in data

    def test_nonexistent_file_exits_1(self, tmp_path):
        result = runner.invoke(app, ["profile", str(tmp_path / "nonexistent.py")])
        assert result.exit_code == 1


# ── Version bump ──────────────────────────────────────────────────────────────

class TestVersionV06:
    def test_version_shows_0_6_0(self):
        result = runner.invoke(app, ["--version"])
        assert result.exit_code == 0
        assert "0.6.0" in result.output
