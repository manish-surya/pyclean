"""Vulture integration — dead code detection."""

from __future__ import annotations

import re
from pathlib import Path

from pyclean.models.deadcode import DeadCodeItem, DeadCodeReport, DeadCodeType
from pyclean.utils.python_env import resolve_python
from pyclean.utils.subprocess import SafeRunner


# Vulture output line:
# path/to/file.py:42: unused variable 'x' (60% confidence)
_LINE_RE = re.compile(
    r"^(.+?):(\d+): unused (\w+) '([^']+)' \((\d+)% confidence\)$"
)

_KIND_MAP: dict[str, DeadCodeType] = {
    "attribute": "attribute",
    "class": "class",
    "function": "function",
    "import": "import",
    "method": "method",
    "property": "property",
    "variable": "variable",
    "code": "unreachable",
}


class VultureIntegration:
    """Wraps Vulture for dead code detection."""

    def __init__(self, runner: SafeRunner | None = None) -> None:
        self._runner = runner or SafeRunner()

    def is_available(self, python: str | None = None) -> bool:
        py = python or resolve_python()
        result = self._runner.run([py, "-m", "vulture", "--version"])
        return result.exit_code == 0

    def version(self, python: str | None = None) -> str | None:
        py = python or resolve_python()
        result = self._runner.run([py, "-m", "vulture", "--version"])
        if result.exit_code != 0:
            return None
        for line in result.stdout.splitlines():
            if "vulture" in line.lower():
                parts = line.strip().split()
                return parts[-1] if parts else None
        return None

    def scan(
        self,
        target: Path,
        min_confidence: int = 60,
        python: str | None = None,
    ) -> DeadCodeReport:
        """Run vulture on *target*."""
        py = python or resolve_python()

        if not self.is_available(py):
            return DeadCodeReport(
                tool_available=False,
                project_root=target if target.is_dir() else target.parent,
                error="vulture is not installed. Run: pip install vulture",
            )

        cmd = [py, "-m", "vulture", f"--min-confidence={min_confidence}", str(target)]
        result = self._runner.run(cmd)

        # vulture exits 1 when dead code found, 0 when clean
        if result.exit_code not in (0, 1):
            return DeadCodeReport(
                tool_available=True,
                project_root=target if target.is_dir() else target.parent,
                error=f"vulture error (exit {result.exit_code}): {result.stderr[:200]}",
            )

        items = self._parse_output(result.stdout)
        files_scanned = len({i.filename for i in items})

        return DeadCodeReport(
            items=items,
            files_scanned=files_scanned,
            project_root=target if target.is_dir() else target.parent,
            tool_available=True,
        )

    def _parse_output(self, output: str) -> list[DeadCodeItem]:
        items: list[DeadCodeItem] = []
        for line in output.splitlines():
            line = line.strip()
            if not line:
                continue
            m = _LINE_RE.match(line)
            if not m:
                continue
            filename, lineno, raw_kind, name, confidence = m.groups()
            kind: DeadCodeType = _KIND_MAP.get(raw_kind, "variable")
            items.append(DeadCodeItem(
                name=name,
                kind=kind,
                filename=filename,
                line_number=int(lineno),
                confidence=int(confidence),
            ))
        return items
