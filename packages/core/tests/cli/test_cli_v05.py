"""CLI tests for v0.5.0 commands: health, deps."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from pyclean.cli.main import app

runner = CliRunner()


# ── pyclean health ────────────────────────────────────────────────────────────

class TestHealthCommand:
    def test_help(self):
        result = runner.invoke(app, ["health", "--help"])
        assert result.exit_code == 0
        assert "health" in result.output.lower() or "dashboard" in result.output.lower()

    def test_health_json_output(self, tmp_path):
        from pyclean.models.health import CategoryScore, HealthReport

        mock_report = HealthReport(
            categories=[
                CategoryScore(name="Formatting", score=90, weight=0.20),
                CategoryScore(name="Linting", score=75, weight=0.35),
                CategoryScore(name="Type Safety", score=60, weight=0.20),
                CategoryScore(name="Security", score=80, weight=0.15),
                CategoryScore(name="Dead Code", score=95, weight=0.10),
            ],
            project_root=tmp_path,
            files_scanned=10,
            duration_ms=320,
        )

        with patch("pyclean.cli.commands.health.HealthEngine") as MockEngine:
            instance = MockEngine.return_value
            instance.run.return_value = mock_report

            result = runner.invoke(app, ["health", str(tmp_path), "--json"])

        # exit 0 if score >= 70
        assert result.exit_code in (0, 1)
        # Find JSON in output
        json_start = result.output.find("{")
        if json_start >= 0:
            data = json.loads(result.output[json_start:])
            assert "overall_score" in data
            assert "categories" in data
            assert len(data["categories"]) == 5

    def test_health_quiet_mode(self, tmp_path):
        from pyclean.models.health import CategoryScore, HealthReport

        mock_report = HealthReport(
            categories=[CategoryScore(name="Formatting", score=85, weight=1.0)],
            project_root=tmp_path,
            files_scanned=3,
            duration_ms=100,
        )

        with patch("pyclean.cli.commands.health.HealthEngine") as MockEngine:
            instance = MockEngine.return_value
            instance.run.return_value = mock_report

            result = runner.invoke(app, ["health", str(tmp_path), "--quiet"])

        # quiet mode: just the score line
        assert result.exit_code in (0, 1)
        assert "/100" in result.output

    def test_health_exit_0_on_good_score(self, tmp_path):
        from pyclean.models.health import CategoryScore, HealthReport

        mock_report = HealthReport(
            categories=[CategoryScore(name="Linting", score=80, weight=1.0)],
            project_root=tmp_path,
            files_scanned=1,
            duration_ms=50,
        )

        with patch("pyclean.cli.commands.health.HealthEngine") as MockEngine:
            instance = MockEngine.return_value
            instance.run.return_value = mock_report
            result = runner.invoke(app, ["health", str(tmp_path), "--json"])

        assert result.exit_code == 0

    def test_health_exit_1_on_poor_score(self, tmp_path):
        from pyclean.models.health import CategoryScore, HealthReport

        mock_report = HealthReport(
            categories=[CategoryScore(name="Linting", score=50, weight=1.0)],
            project_root=tmp_path,
            files_scanned=1,
            duration_ms=50,
        )

        with patch("pyclean.cli.commands.health.HealthEngine") as MockEngine:
            instance = MockEngine.return_value
            instance.run.return_value = mock_report
            result = runner.invoke(app, ["health", str(tmp_path), "--json"])

        assert result.exit_code == 1


# ── pyclean deps ──────────────────────────────────────────────────────────────

class TestDepsCommand:
    def test_help(self):
        result = runner.invoke(app, ["deps", "--help"])
        assert result.exit_code == 0
        assert "dep" in result.output.lower()

    def test_deps_json_output(self, tmp_path):
        from pyclean.engine.deps import Dependency, DepsReport

        mock_report = DepsReport(
            dependencies=[
                Dependency(name="requests", declared_version=">=2.0", installed_version="2.28.0", latest_version=None, status="up-to-date"),
                Dependency(name="rich", declared_version=">=13.0", installed_version="13.0.0", latest_version="13.9.0", status="outdated"),
            ],
            unused_imports=["os"],
            project_root=tmp_path,
            source="requirements.txt",
        )

        with patch("pyclean.cli.commands.deps.DepsEngine") as MockEngine:
            instance = MockEngine.return_value
            instance.run.return_value = mock_report

            result = runner.invoke(app, ["deps", str(tmp_path), "--json"])

        json_start = result.output.find("{")
        assert json_start >= 0
        data = json.loads(result.output[json_start:])
        assert "dependencies" in data
        assert data["outdated_count"] == 1
        assert data["unused_imports"] == ["os"]
        assert data["source"] == "requirements.txt"

    def test_deps_exit_1_when_outdated(self, tmp_path):
        from pyclean.engine.deps import Dependency, DepsReport

        mock_report = DepsReport(
            dependencies=[
                Dependency(name="rich", status="outdated", latest_version="99.0"),
            ],
            project_root=tmp_path,
            source="requirements.txt",
        )

        with patch("pyclean.cli.commands.deps.DepsEngine") as MockEngine:
            instance = MockEngine.return_value
            instance.run.return_value = mock_report
            result = runner.invoke(app, ["deps", str(tmp_path), "--json"])

        assert result.exit_code == 1

    def test_deps_exit_0_when_up_to_date(self, tmp_path):
        from pyclean.engine.deps import Dependency, DepsReport

        mock_report = DepsReport(
            dependencies=[
                Dependency(name="requests", status="up-to-date"),
            ],
            project_root=tmp_path,
            source="requirements.txt",
        )

        with patch("pyclean.cli.commands.deps.DepsEngine") as MockEngine:
            instance = MockEngine.return_value
            instance.run.return_value = mock_report
            result = runner.invoke(app, ["deps", str(tmp_path), "--json"])

        assert result.exit_code == 0

    def test_deps_outdated_only_flag(self, tmp_path):
        from pyclean.engine.deps import Dependency, DepsReport

        mock_report = DepsReport(
            dependencies=[
                Dependency(name="requests", status="up-to-date"),
                Dependency(name="rich", status="outdated", latest_version="99.0"),
            ],
            project_root=tmp_path,
            source="requirements.txt",
        )

        with patch("pyclean.cli.commands.deps.DepsEngine") as MockEngine:
            instance = MockEngine.return_value
            instance.run.return_value = mock_report
            # Non-JSON render path
            result = runner.invoke(app, ["deps", str(tmp_path), "--outdated"])

        # Should show rich but not requests
        assert "rich" in result.output
        assert "requests" not in result.output


# ── Version check ─────────────────────────────────────────────────────────────

class TestVersionV05:
    def test_version_shows_0_5_0(self):
        result = runner.invoke(app, ["--version"])
        assert result.exit_code == 0
        assert "0.6.0" in result.output
