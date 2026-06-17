"""Integration tests for AnalyzerEngine (requires Ruff installed)."""

import shutil
import sys
import tempfile
from pathlib import Path

import pytest

from pyclean.config.schema import PyCleanConfig
from pyclean.engine.analyzer import AnalyzerEngine
from pyclean.utils.subprocess import SafeRunner

pytestmark = pytest.mark.skipif(
    shutil.which("ruff") is None
    and not __import__("subprocess").run(
        [sys.executable, "-m", "ruff", "--version"],
        capture_output=True
    ).returncode == 0,
    reason="Ruff not installed",
)


@pytest.fixture
def config() -> PyCleanConfig:
    return PyCleanConfig()


@pytest.fixture
def engine(config: PyCleanConfig) -> AnalyzerEngine:
    return AnalyzerEngine(config)


class TestAnalyzerIntegration:
    def test_lint_clean_file_returns_no_issues(
        self, engine: AnalyzerEngine, tmp_path: Path
    ):
        src = tmp_path / "clean.py"
        src.write_text('def add(a: int, b: int) -> int:\n    return a + b\n')
        result = engine.lint(src)
        assert result.status == "success"
        assert result.issue_count == 0

    def test_lint_dirty_file_returns_issues(
        self, engine: AnalyzerEngine, tmp_path: Path
    ):
        src = tmp_path / "dirty.py"
        src.write_text("import os\nimport os\nx=1\n")
        result = engine.lint(src)
        assert result.status == "success"
        assert result.issue_count > 0

    def test_syntax_check_valid_code(self, engine: AnalyzerEngine):
        result = engine.check_syntax("x = 1\nprint(x)\n")
        assert result.status == "success"
        assert result.issue_count == 0

    def test_syntax_check_invalid_code(self, engine: AnalyzerEngine):
        result = engine.check_syntax("def broken(\n  x: int\n  y: int\n")
        assert result.status == "error"
        assert result.issue_count > 0

    def test_lint_nonexistent_tool_returns_error(self, tmp_path: Path):
        """When Ruff is unavailable, AnalyzerEngine returns an error result."""
        from unittest.mock import patch
        cfg = PyCleanConfig()
        engine = AnalyzerEngine(cfg)
        src = tmp_path / "x.py"
        src.write_text("x = 1\n")

        with patch.object(engine.ruff, "is_available", return_value=False):
            result = engine.lint(src)
        assert result.status == "error"
        assert result.error is not None
