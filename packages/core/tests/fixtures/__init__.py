"""Test fixtures package."""
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent

CLEAN_PY = FIXTURES_DIR / "clean.py"
DIRTY_PY = FIXTURES_DIR / "dirty.py"
SYNTAX_ERROR_PY = FIXTURES_DIR / "syntax_error.py"
