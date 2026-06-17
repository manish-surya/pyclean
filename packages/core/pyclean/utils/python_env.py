"""Python interpreter and virtual environment detection."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def resolve_python(hint: str | None = None) -> str:
    """
    Resolve the Python executable to use.

    Priority:
    1. Explicit hint from config / CLI flag
    2. Active virtual environment
    3. python3 on PATH
    4. python on PATH
    5. sys.executable (current process)
    """
    if hint and hint not in ("auto", ""):
        return hint

    # Active venv
    venv = os.environ.get("VIRTUAL_ENV") or os.environ.get("CONDA_PREFIX")
    if venv:
        candidates = [
            Path(venv) / "bin" / "python3",
            Path(venv) / "bin" / "python",
            Path(venv) / "Scripts" / "python.exe",  # Windows
        ]
        for c in candidates:
            if c.exists():
                return str(c)

    # PATH candidates
    for name in ("python3", "python"):
        found = shutil.which(name)
        if found:
            try:
                result = subprocess.run(
                    [found, "--version"],
                    capture_output=True,
                    timeout=5,
                    shell=False,
                )
                if result.returncode == 0:
                    return found
            except Exception:
                continue

    return sys.executable


def find_venv(root: Path) -> Path | None:
    """Find a virtual environment in the project root."""
    for name in (".venv", "venv", "env", ".env"):
        venv_path = root / name
        marker = venv_path / "pyvenv.cfg"
        if marker.exists():
            return venv_path
    return None


def get_python_version(python: str) -> str | None:
    """Return 'X.Y.Z' version string for the given Python executable."""
    try:
        result = subprocess.run(
            [python, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            shell=False,
        )
        # 'Python 3.12.4' → '3.12.4'
        parts = result.stdout.strip().split()
        if len(parts) >= 2:
            return parts[1]
        # Older pythons print to stderr
        parts = result.stderr.strip().split()
        if len(parts) >= 2:
            return parts[1]
    except Exception:
        pass
    return None
