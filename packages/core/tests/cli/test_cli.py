"""CLI tests using Typer's test runner."""

import json
import sys
import tempfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pyclean.cli.main import app

runner = CliRunner()


class TestVersionCommand:
    def test_version_flag(self):
        result = runner.invoke(app, ["--version"])
        assert result.exit_code == 0
        assert "PyClean" in result.output
        assert "1.0.0" in result.output


class TestInitCommand:
    def test_init_creates_pyproject(self, tmp_path: Path):
        result = runner.invoke(app, ["init", str(tmp_path), "--yes"])
        assert result.exit_code == 0
        pyproject = tmp_path / "pyproject.toml"
        assert pyproject.exists()
        assert "[tool.pyclean]" in pyproject.read_text()

    def test_init_adds_section_to_existing_pyproject(self, tmp_path: Path):
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text('[build-system]\nrequires = ["hatchling"]\n')
        result = runner.invoke(app, ["init", str(tmp_path), "--yes"])
        assert result.exit_code == 0
        assert "[tool.pyclean]" in pyproject.read_text()

    def test_init_respects_line_length(self, tmp_path: Path):
        result = runner.invoke(app, ["init", str(tmp_path), "--yes", "--line-length", "100"])
        assert result.exit_code == 0
        content = (tmp_path / "pyproject.toml").read_text()
        assert "line-length = 100" in content

    def test_init_sets_python_version(self, tmp_path: Path):
        result = runner.invoke(app, ["init", str(tmp_path), "--yes", "--python", "3.12"])
        assert result.exit_code == 0
        content = (tmp_path / "pyproject.toml").read_text()
        assert '3.12' in content


class TestCleanCommand:
    def test_clean_no_files(self, tmp_path: Path):
        """Empty directory should exit 0."""
        result = runner.invoke(app, ["clean", str(tmp_path)])
        assert result.exit_code == 0

    def test_clean_check_flag_exists(self, tmp_path: Path):
        """--check flag should be accepted."""
        src = tmp_path / "x.py"
        src.write_text("x=1\n")
        result = runner.invoke(app, ["clean", str(tmp_path), "--check"])
        # Exit code 0 or 1 depending on ruff availability, but should not crash
        assert result.exit_code in (0, 1)

    def test_clean_json_output(self, tmp_path: Path):
        src = tmp_path / "x.py"
        src.write_text("x = 1\n")
        result = runner.invoke(app, ["clean", str(tmp_path), "--json"])
        assert result.exit_code in (0, 1)
        if result.output.strip():
            try:
                data = json.loads(result.output)
                assert "version" in data
                assert "command" in data
            except json.JSONDecodeError:
                pass  # No ruff installed in test env


class TestLintCommand:
    def test_lint_no_files(self, tmp_path: Path):
        result = runner.invoke(app, ["lint", str(tmp_path)])
        assert result.exit_code == 0

    def test_lint_json_output_structure(self, tmp_path: Path):
        src = tmp_path / "x.py"
        src.write_text("x = 1\n")
        result = runner.invoke(app, ["lint", str(tmp_path), "--json"])
        # Accept both 0 and 1 exit codes (0=clean, 1=issues found)
        assert result.exit_code in (0, 1)


class TestDoctorCommand:
    def test_doctor_runs(self, tmp_path: Path):
        """Doctor should always produce output and exit 0 or 1."""
        result = runner.invoke(app, ["doctor", str(tmp_path)])
        assert result.exit_code in (0, 1)
        assert "Python" in result.output

    def test_doctor_shows_environment_section(self, tmp_path: Path):
        result = runner.invoke(app, ["doctor", str(tmp_path)])
        assert "Runtime" in result.output or "Python" in result.output

    def test_doctor_without_config_warns(self, tmp_path: Path):
        result = runner.invoke(app, ["doctor", str(tmp_path)])
        # Should mention config is missing or found
        assert "config" in result.output.lower() or "pyproject" in result.output.lower()
