"""Load PyClean configuration from pyproject.toml or pyclean.toml."""

from __future__ import annotations

import sys
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    try:
        import tomllib  # type: ignore[no-redef]
    except ImportError:
        try:
            import tomli as tomllib  # type: ignore[no-redef]
        except ImportError:
            tomllib = None  # type: ignore[assignment]

from pyclean.config.schema import PROFILES, PyCleanConfig


def load_config(root: Path | None = None) -> PyCleanConfig:
    """
    Load configuration for the given project root.

    Search order:
    1. pyproject.toml [tool.pyclean]
    2. pyclean.toml
    3. Defaults
    """
    root = root or Path.cwd()
    raw: dict = {}

    # Try pyproject.toml first
    pyproject = root / "pyproject.toml"
    if pyproject.exists() and tomllib is not None:
        with open(pyproject, "rb") as f:
            data = tomllib.load(f)
        raw = data.get("tool", {}).get("pyclean", {})

    # Fall back to pyclean.toml
    if not raw:
        pyclean_toml = root / "pyclean.toml"
        if pyclean_toml.exists() and tomllib is not None:
            with open(pyclean_toml, "rb") as f:
                raw = tomllib.load(f)

    # Apply named profile if specified
    profile_name = raw.pop("profile", None)
    if profile_name and profile_name in PROFILES:
        profile_data = PROFILES[profile_name].copy()
        # Config file overrides profile
        profile_data.update(raw)
        raw = profile_data

    return PyCleanConfig.model_validate(raw)
