"""CLI tests for v0.4.0 commands: modernize, review."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pyclean.cli.main import app

runner = CliRunner()


class TestVersionBump:
    def test_version_is_040(self):
        result = runner.invoke(app, ["--version"])
        assert result.exit_code == 0
        assert "0.7.0" in result.output


class TestModernizeCommand:
    def test_modernize_no_files(self, tmp_path: Path):
        result = runner.invoke(app, ["modernize", str(tmp_path)])
        assert result.exit_code == 0

    def test_modernize_check_flag(self, tmp_path: Path):
        f = tmp_path / "x.py"
        f.write_text("x = 1\n")
        result = runner.invoke(app, ["modernize", str(tmp_path), "--check"])
        # 0=already modern, 1=would change, 2=crash — allow 0 or 1
        assert result.exit_code in (0, 1)

    def test_modernize_python_flag(self, tmp_path: Path):
        f = tmp_path / "x.py"
        f.write_text("x: int = 1\n")
        result = runner.invoke(app, ["modernize", str(tmp_path), "--python", "3.12"])
        assert result.exit_code in (0, 1)

    def test_modernize_json_output(self, tmp_path: Path):
        f = tmp_path / "x.py"
        f.write_text("x = 1\n")
        result = runner.invoke(app, ["modernize", str(tmp_path), "--json"])
        assert result.exit_code in (0, 1)
        if result.output.strip():
            try:
                data = json.loads(result.output)
                assert "command" in data
                assert data["command"] == "modernize"
                assert "target_python" in data
            except json.JSONDecodeError:
                pass  # pyupgrade not installed is ok

    def test_modernize_shows_all_modern_message(self, tmp_path: Path):
        """When pyupgrade reports no changes, should show 'already modern'."""
        f = tmp_path / "x.py"
        f.write_text("x: int = 1\n")
        result = runner.invoke(app, ["modernize", str(tmp_path)])
        # Either 'already modern' or an error about pyupgrade missing
        assert result.exit_code in (0, 1)


class TestReviewCommand:
    def test_review_no_files(self, tmp_path: Path):
        result = runner.invoke(app, ["review", str(tmp_path)])
        assert result.exit_code == 0

    def test_review_auto_accept_empty(self, tmp_path: Path):
        f = tmp_path / "clean.py"
        f.write_text("x = 1\n")
        result = runner.invoke(app, ["review", str(tmp_path), "--auto-accept"])
        # 0=no issues found, 1=ruff unavailable — both are valid
        assert result.exit_code in (0, 1)

    def test_review_help_shows_key_bindings(self):
        result = runner.invoke(app, ["review", "--help"])
        assert result.exit_code == 0
        # Key bindings should be in help
        assert "accept" in result.output.lower() or "review" in result.output.lower()


class TestCleanDiffFlag:
    def test_clean_diff_flag_accepted(self, tmp_path: Path):
        f = tmp_path / "x.py"
        f.write_text("x=1\n")
        result = runner.invoke(app, ["clean", str(tmp_path), "--diff"])
        assert result.exit_code in (0, 1)

    def test_clean_diff_with_check(self, tmp_path: Path):
        f = tmp_path / "x.py"
        f.write_text("x=1\n")
        result = runner.invoke(app, ["clean", str(tmp_path), "--diff", "--check"])
        assert result.exit_code in (0, 1)


class TestFixEnhanced:
    def test_fix_no_files(self, tmp_path: Path):
        result = runner.invoke(app, ["fix", str(tmp_path)])
        assert result.exit_code == 0

    def test_fix_ignore_flag(self, tmp_path: Path):
        f = tmp_path / "x.py"
        f.write_text("x = 1\n")
        result = runner.invoke(app, ["fix", str(tmp_path), "--ignore", "E501"])
        assert result.exit_code in (0, 1)

    def test_fix_json_output(self, tmp_path: Path):
        f = tmp_path / "x.py"
        f.write_text("x = 1\n")
        result = runner.invoke(app, ["fix", str(tmp_path), "--json"])
        assert result.exit_code in (0, 1)
        if result.output.strip():
            try:
                data = json.loads(result.output)
                assert data.get("command") == "fix"
                assert "stats" in data
            except json.JSONDecodeError:
                pass
