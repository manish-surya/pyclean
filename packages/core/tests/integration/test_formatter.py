"""Integration tests for FormatterEngine (requires Ruff installed)."""

import shutil
import sys
import tempfile
from pathlib import Path

import pytest

from pyclean.config.schema import PyCleanConfig
from pyclean.engine.formatter import FormatterEngine

pytestmark = pytest.mark.skipif(
    not __import__("subprocess").run(
        [sys.executable, "-m", "ruff", "--version"],
        capture_output=True
    ).returncode == 0,
    reason="Ruff not installed",
)


@pytest.fixture
def config() -> PyCleanConfig:
    return PyCleanConfig()


@pytest.fixture
def engine(config: PyCleanConfig) -> FormatterEngine:
    return FormatterEngine(config)


MESSY_CODE = 'x=1\ny =2\ndef foo( a,b ):\n    return a+b\n'
CLEAN_CODE = 'def add(a: int, b: int) -> int:\n    return a + b\n'


class TestFormatterIntegration:
    def test_format_file_produces_output(self, engine: FormatterEngine, tmp_path: Path):
        src = tmp_path / "messy.py"
        src.write_text(MESSY_CODE)
        result = engine.format_file(src)
        assert result.status == "success"
        assert result.formatted_code is not None
        # Ruff format should fix spacing around =
        assert "x = 1" in result.formatted_code

    def test_format_already_clean_file(self, engine: FormatterEngine, tmp_path: Path):
        src = tmp_path / "clean.py"
        src.write_text(CLEAN_CODE)
        result = engine.format_file(src)
        assert result.status == "success"
        assert result.formatted_code == CLEAN_CODE

    def test_check_mode_does_not_modify_file(self, engine: FormatterEngine, tmp_path: Path):
        src = tmp_path / "messy.py"
        src.write_text(MESSY_CODE)
        original_mtime = src.stat().st_mtime
        engine.format_file(src, check_only=True)
        # File must be unchanged
        assert src.read_text() == MESSY_CODE

    def test_format_file_not_found_returns_error(self, engine: FormatterEngine):
        from unittest.mock import patch
        with patch.object(engine.ruff, "is_available", return_value=False), \
             patch.object(engine.black, "is_available", return_value=False):
            result = engine.format_file(Path("/nonexistent/file.py"))
        assert result.status == "error"

    def test_format_respects_line_length(self, engine: FormatterEngine, tmp_path: Path):
        engine.config.line_length = 40
        long_line = "x = " + "1 + " * 20 + "0\n"
        src = tmp_path / "long.py"
        src.write_text(long_line)
        result = engine.format_file(src)
        assert result.status == "success"
        # With line-length=40, formatted output should wrap
        if result.formatted_code:
            lines = result.formatted_code.splitlines()
            assert any(len(ln) <= 40 for ln in lines)
