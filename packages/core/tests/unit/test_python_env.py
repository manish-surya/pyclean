"""Unit tests for Python environment detection."""

import sys
import tempfile
from pathlib import Path

import pytest

from pyclean.utils.python_env import get_python_version, find_venv, resolve_python


class TestResolvePython:
    def test_resolves_current_python(self):
        python = resolve_python()
        assert python  # must return something
        assert Path(python).name in ("python", "python3", "python.exe", "python3.exe") or (
            "python" in python.lower()
        )

    def test_respects_explicit_hint(self):
        python = resolve_python(hint=sys.executable)
        assert python == sys.executable

    def test_ignores_auto_hint(self):
        python = resolve_python(hint="auto")
        assert python != "auto"

    def test_ignores_empty_hint(self):
        python = resolve_python(hint="")
        assert python != ""


class TestGetPythonVersion:
    def test_returns_version_string(self):
        version = get_python_version(sys.executable)
        assert version is not None
        parts = version.split(".")
        assert len(parts) >= 2
        assert parts[0].isdigit()

    def test_returns_none_for_bad_path(self):
        version = get_python_version("_nonexistent_python_xyz_")
        assert version is None


class TestFindVenv:
    def test_finds_venv_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            venv_dir = root / ".venv"
            venv_dir.mkdir()
            (venv_dir / "pyvenv.cfg").write_text("home = /usr/bin\n")
            result = find_venv(root)
            assert result == venv_dir

    def test_finds_venv_named_venv(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            venv_dir = root / "venv"
            venv_dir.mkdir()
            (venv_dir / "pyvenv.cfg").write_text("home = /usr/bin\n")
            result = find_venv(root)
            assert result == venv_dir

    def test_returns_none_when_no_venv(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = find_venv(Path(tmp))
            assert result is None
