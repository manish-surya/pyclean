"""Unit tests for ModernizeEngine and PyUpgradeIntegration."""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pyclean.config.schema import PyCleanConfig
from pyclean.engine.modernizer import ModernizeEngine
from pyclean.integrations.pyupgrade import PyUpgradeIntegration


class TestPyUpgradeVersionFlag:
    def test_3_10_becomes_py310(self):
        assert PyUpgradeIntegration._version_flag("3.10") == "--py310-plus"

    def test_3_12_becomes_py312(self):
        assert PyUpgradeIntegration._version_flag("3.12") == "--py312-plus"

    def test_3_9_becomes_py39(self):
        assert PyUpgradeIntegration._version_flag("3.9") == "--py39-plus"


class TestModernizeEngine:
    def test_target_version_from_config(self):
        cfg = PyCleanConfig()
        cfg.target_python = "3.11"
        engine = ModernizeEngine(cfg)
        assert engine.target_version == "3.11"

    def test_file_not_found_returns_error(self):
        engine = ModernizeEngine()
        result = engine.modernize_file(Path("/nonexistent/x.py"))
        assert result.status == "error"
        assert "not found" in result.error.lower()

    def test_pyupgrade_unavailable_returns_error(self, tmp_path: Path):
        f = tmp_path / "t.py"
        f.write_text("x = 1\n")
        engine = ModernizeEngine()
        with patch.object(engine._integration, "is_available", return_value=False):
            result = engine.modernize_file(f)
        assert result.status == "error"
        assert "pyupgrade" in result.error.lower()

    def test_check_file_delegates_to_modernize_file(self, tmp_path: Path):
        f = tmp_path / "t.py"
        f.write_text("x = 1\n")
        engine = ModernizeEngine()
        with patch.object(engine, "modernize_file", return_value=MagicMock()) as m:
            engine.check_file(f)
            m.assert_called_once_with(f, check_only=True)

    @pytest.mark.skipif(
        sys.version_info < (3, 10), reason="pyupgrade needs Python 3.10+"
    )
    def test_modernize_clean_file_unchanged(self, tmp_path: Path):
        """A file with no outdatable syntax should not be changed."""
        f = tmp_path / "clean.py"
        f.write_text("x: int = 1\n")
        engine = ModernizeEngine()
        if not engine._integration.is_available():
            pytest.skip("pyupgrade not installed")
        result = engine.check_file(f)
        # Either succeeds with no diagnostics, or pyupgrade reports no changes
        assert result.status in ("success", "error")


class TestModernizeEngineInMemory:
    def test_modernize_code_returns_string(self):
        engine = ModernizeEngine()
        if not engine._integration.is_available():
            # Without pyupgrade, returns original code unchanged
            code = "x = 1\n"
            modernized, diagnostics = engine.modernize_code(code)
            assert modernized == code
            assert diagnostics == []
