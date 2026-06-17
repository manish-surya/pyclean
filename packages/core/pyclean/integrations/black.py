"""Black integration — formatter fallback."""

from __future__ import annotations

import re
from pathlib import Path

from pyclean.integrations.base import ToolIntegration
from pyclean.utils.subprocess import RunResult


class BlackIntegration(ToolIntegration):
    """Wraps Black as a formatting fallback when Ruff format is not available."""

    @property
    def name(self) -> str:
        return "black"

    def is_available(self, python: str) -> bool:
        result = self.runner.run([python, "-m", "black", "--version"])
        return result.exit_code == 0

    def version(self, python: str) -> str | None:
        result = self.runner.run([python, "-m", "black", "--version"])
        if result.exit_code != 0:
            return None
        match = re.search(r"black,?\s+version\s+(\S+)", result.output, re.IGNORECASE)
        if not match:
            match = re.search(r"(\d+\.\d+\S*)", result.output)
        return match.group(1) if match else result.output.strip()

    def format(
        self,
        python: str,
        target: Path,
        line_length: int = 88,
        check_only: bool = False,
    ) -> RunResult:
        """Run `black` on target."""
        cmd = [
            python, "-m", "black",
            "--quiet",
            "--line-length", str(line_length),
        ]
        if check_only:
            cmd.append("--check")
        cmd.append(str(target))
        return self.runner.run(cmd)
