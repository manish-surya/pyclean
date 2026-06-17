"""Temp file management and filesystem utilities."""

from __future__ import annotations

import os
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Generator


@contextmanager
def temp_python_file(code: str) -> Generator[Path, None, None]:
    """
    Write code to a temp .py file, yield its Path, then clean up.

    The file is created in a private temp directory so Ruff and Black
    never write cache files into the user's project.
    """
    tmp_dir = Path(tempfile.mkdtemp(prefix="pyclean-"))
    cache_dir = tmp_dir / ".ruff_cache"
    cache_dir.mkdir(exist_ok=True)

    tmp_file = tmp_dir / "input.py"
    tmp_file.write_text(code, encoding="utf-8")
    # Restrict permissions — only owner read/write
    tmp_file.chmod(stat.S_IRUSR | stat.S_IWUSR)

    try:
        yield tmp_file
    finally:
        # Best-effort cleanup
        try:
            import shutil
            shutil.rmtree(tmp_dir, ignore_errors=True)
        except Exception:
            pass


def collect_python_files(
    target: Path,
    exclude: list[str] | None = None,
) -> list[Path]:
    """
    Collect all .py files under target (file or directory).
    """
    exclude = exclude or []

    def is_excluded(p: Path) -> bool:
        return any(part in exclude for part in p.parts)

    if target.is_file():
        return [target]

    files: list[Path] = []
    for path in target.rglob("*.py"):
        if not is_excluded(path):
            files.append(path)
    return sorted(files)
