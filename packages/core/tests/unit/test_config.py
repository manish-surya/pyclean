"""Unit tests for the configuration system."""

import tempfile
from pathlib import Path

import pytest

from pyclean.config.schema import PyCleanConfig, PROFILES
from pyclean.config.loader import load_config


class TestPyCleanConfig:
    def test_defaults(self):
        cfg = PyCleanConfig()
        assert cfg.line_length == 88
        assert cfg.target_python == "3.10"
        assert cfg.formatter == "auto"
        assert cfg.timeout_ms == 30_000

    def test_alias_line_length(self):
        cfg = PyCleanConfig.model_validate({"line-length": 100})
        assert cfg.line_length == 100

    def test_alias_target_python(self):
        cfg = PyCleanConfig.model_validate({"target-python": "3.12"})
        assert cfg.target_python == "3.12"

    def test_invalid_python_version(self):
        with pytest.raises(Exception):
            PyCleanConfig.model_validate({"target-python": "bad"})

    def test_ruff_select_alias(self):
        cfg = PyCleanConfig.model_validate({"ruff-select": ["E", "F"]})
        assert cfg.ruff_select == ["E", "F"]


class TestLoadConfig:
    def test_load_defaults_when_no_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = load_config(Path(tmp))
            assert cfg.line_length == 88

    def test_load_from_pyproject_toml(self):
        with tempfile.TemporaryDirectory() as tmp:
            pyproject = Path(tmp) / "pyproject.toml"
            pyproject.write_text(
                '[tool.pyclean]\nline-length = 100\n', encoding="utf-8"
            )
            cfg = load_config(Path(tmp))
            assert cfg.line_length == 100

    def test_load_from_pyclean_toml(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "pyclean.toml").write_text(
                'line-length = 120\n', encoding="utf-8"
            )
            cfg = load_config(Path(tmp))
            assert cfg.line_length == 120

    def test_pyproject_takes_priority_over_pyclean_toml(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "pyproject.toml").write_text(
                '[tool.pyclean]\nline-length = 100\n', encoding="utf-8"
            )
            (Path(tmp) / "pyclean.toml").write_text(
                'line-length = 120\n', encoding="utf-8"
            )
            cfg = load_config(Path(tmp))
            assert cfg.line_length == 100


class TestProfiles:
    def test_profiles_defined(self):
        assert "strict" in PROFILES
        assert "minimal" in PROFILES
        assert "ci" in PROFILES

    def test_strict_profile_has_ruff_select(self):
        assert "ruff-select" in PROFILES["strict"]

    def test_ci_profile_disables_diff(self):
        assert PROFILES["ci"]["show-diff-before-apply"] is False
