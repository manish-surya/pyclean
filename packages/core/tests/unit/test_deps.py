"""Unit tests for DepsEngine and dependency models."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pyclean.engine.deps import Dependency, DepsEngine, DepsReport, _parse_spec


# ── _parse_spec ───────────────────────────────────────────────────────────────

class TestParseSpec:
    def test_simple_name(self):
        name, ver = _parse_spec("requests")
        assert name == "requests"
        assert ver is None

    def test_with_version(self):
        name, ver = _parse_spec("requests>=2.28.0")
        assert name == "requests"
        assert ver == ">=2.28.0"

    def test_with_spaces(self):
        name, ver = _parse_spec("  Django >= 4.0  ")
        assert name == "Django"
        assert ver == ">= 4.0"

    def test_with_env_marker(self):
        name, ver = _parse_spec("win32-tools>=1.0; sys_platform == 'win32'")
        assert name == "win32-tools"
        assert ver == ">=1.0"

    def test_exact_version(self):
        name, ver = _parse_spec("typer==0.9.0")
        assert name == "typer"
        assert ver == "==0.9.0"

    def test_complex_version(self):
        name, ver = _parse_spec("rich>=10.0,<14.0")
        assert name == "rich"
        assert ">=10.0" in (ver or "")


# ── Dependency ────────────────────────────────────────────────────────────────

class TestDependency:
    def test_display_name_with_version(self):
        dep = Dependency(name="requests", installed_version="2.28.0")
        assert dep.display_name == "requests 2.28.0"

    def test_display_name_no_version(self):
        dep = Dependency(name="requests")
        assert dep.display_name == "requests"

    def test_needs_upgrade_true(self):
        dep = Dependency(name="requests", status="outdated")
        assert dep.needs_upgrade is True

    def test_needs_upgrade_false(self):
        dep = Dependency(name="requests", status="up-to-date")
        assert dep.needs_upgrade is False


# ── DepsReport ────────────────────────────────────────────────────────────────

class TestDepsReport:
    def _report(self, deps: list[Dependency]) -> DepsReport:
        return DepsReport(dependencies=deps, project_root=Path("/tmp"))

    def test_outdated_filter(self):
        deps = [
            Dependency(name="a", status="outdated"),
            Dependency(name="b", status="up-to-date"),
            Dependency(name="c", status="outdated"),
        ]
        report = self._report(deps)
        assert len(report.outdated) == 2
        assert all(d.status == "outdated" for d in report.outdated)

    def test_up_to_date_filter(self):
        deps = [
            Dependency(name="a", status="up-to-date"),
            Dependency(name="b", status="unknown"),
        ]
        report = self._report(deps)
        assert len(report.up_to_date) == 1

    def test_summary_all_good(self):
        deps = [Dependency(name="x", status="up-to-date")]
        report = self._report(deps)
        assert "1 dep" in report.summary
        assert "1 up-to-date" in report.summary
        assert "0 outdated" in report.summary

    def test_summary_empty(self):
        report = DepsReport()
        assert "No dependencies" in report.summary


# ── DepsEngine parsing ────────────────────────────────────────────────────────

class TestDepsEngineParsing:
    def test_parse_requirements_txt(self, tmp_path):
        req = tmp_path / "requirements.txt"
        req.write_text("requests>=2.28.0\nrich==13.0.0\n# comment\n\n-r other.txt\n")

        engine = DepsEngine()
        deps = engine._parse_requirements(req)

        assert len(deps) == 2
        assert deps[0].name == "requests"
        assert deps[0].declared_version == ">=2.28.0"
        assert deps[1].name == "rich"

    def test_parse_pyproject_toml(self, tmp_path):
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            "[project]\n"
            'dependencies = ["requests>=2.0", "typer>=0.9"]\n'
            "[project.optional-dependencies]\n"
            'dev = ["pytest>=7.0"]\n'
        )

        engine = DepsEngine()
        deps = engine._parse_pyproject(pyproject)

        assert len(deps) == 3
        names = {d.name for d in deps}
        assert "requests" in names
        assert "typer" in names
        assert "pytest" in names

        dev_deps = [d for d in deps if d.is_dev]
        assert len(dev_deps) == 1
        assert dev_deps[0].name == "pytest"

    def test_parse_pyproject_empty_deps(self, tmp_path):
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text("[project]\nname = 'myproject'\nversion = '1.0'\n")

        engine = DepsEngine()
        deps = engine._parse_pyproject(pyproject)
        assert deps == []

    def test_parse_requirements_ignores_comments(self, tmp_path):
        req = tmp_path / "requirements.txt"
        req.write_text("# This is a comment\nrequests\n\n")

        engine = DepsEngine()
        deps = engine._parse_requirements(req)
        assert len(deps) == 1
        assert deps[0].name == "requests"

    def test_parse_deps_prefers_pyproject(self, tmp_path):
        (tmp_path / "pyproject.toml").write_text(
            "[project]\n"
            'dependencies = ["requests"]\n'
        )
        (tmp_path / "requirements.txt").write_text("django\n")

        engine = DepsEngine()
        deps, source = engine._parse_deps(tmp_path)
        assert source == "pyproject.toml"
        assert any(d.name == "requests" for d in deps)
        assert not any(d.name == "django" for d in deps)

    def test_parse_deps_fallback_to_requirements(self, tmp_path):
        (tmp_path / "requirements.txt").write_text("django>=4.0\n")

        engine = DepsEngine()
        deps, source = engine._parse_deps(tmp_path)
        assert source == "requirements.txt"
        assert deps[0].name == "django"

    def test_parse_deps_none_found(self, tmp_path):
        engine = DepsEngine()
        deps, source = engine._parse_deps(tmp_path)
        assert deps == []
        assert source == "none"


# ── DepsEngine.run() ──────────────────────────────────────────────────────────

class TestDepsEngineRun:
    def test_run_returns_deps_report(self, tmp_path):
        (tmp_path / "requirements.txt").write_text("requests>=2.0\n")

        engine = DepsEngine()
        # Mock pip calls to avoid network
        from pyclean.utils.subprocess import RunResult  # noqa: F401
        installed_json = json.dumps([{"name": "requests", "version": "2.28.0"}])
        outdated_json = json.dumps([])

        def fake_run(cmd, **kw):
            cmd_str = " ".join(str(c) for c in cmd)
            if "--outdated" in cmd_str:
                return RunResult(exit_code=0, stdout=outdated_json, stderr="")
            elif "list" in cmd_str:
                return RunResult(exit_code=0, stdout=installed_json, stderr="")
            elif "ruff" in cmd_str:
                return RunResult(exit_code=0, stdout="[]", stderr="")
            return RunResult(exit_code=1, stdout="", stderr="")

        with patch.object(engine._runner, "run", side_effect=fake_run):
            report = engine.run(tmp_path)

        assert isinstance(report, DepsReport)
        assert len(report.dependencies) == 1
        assert report.dependencies[0].name == "requests"
        assert report.dependencies[0].installed_version == "2.28.0"
        assert report.dependencies[0].status == "up-to-date"
        assert report.source == "requirements.txt"

    def test_run_detects_outdated(self, tmp_path):
        (tmp_path / "requirements.txt").write_text("requests>=2.0\n")

        engine = DepsEngine()
        from pyclean.utils.subprocess import RunResult  # noqa: F401
        installed_json = json.dumps([{"name": "requests", "version": "2.0.0"}])
        outdated_json = json.dumps([{
            "name": "requests", "version": "2.0.0", "latest_version": "2.99.0"
        }])

        def fake_run(cmd, **kw):
            cmd_str = " ".join(str(c) for c in cmd)
            if "--outdated" in cmd_str:
                return RunResult(exit_code=0, stdout=outdated_json, stderr="")
            elif "list" in cmd_str:
                return RunResult(exit_code=0, stdout=installed_json, stderr="")
            elif "ruff" in cmd_str:
                return RunResult(exit_code=0, stdout="[]", stderr="")
            return RunResult(exit_code=1, stdout="", stderr="")

        with patch.object(engine._runner, "run", side_effect=fake_run):
            report = engine.run(tmp_path)

        assert report.dependencies[0].status == "outdated"
        assert report.dependencies[0].latest_version == "2.99.0"
        assert len(report.outdated) == 1
