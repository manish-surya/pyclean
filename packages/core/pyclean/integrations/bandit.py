"""Bandit integration — security scanning."""

from __future__ import annotations

import json
from pathlib import Path

from pyclean.models.security import Confidence, SecurityIssue, SecurityReport, Severity
from pyclean.utils.python_env import resolve_python
from pyclean.utils.subprocess import SafeRunner


class BanditIntegration:
    """Wraps Bandit for security scanning."""

    def __init__(self, runner: SafeRunner | None = None) -> None:
        self._runner = runner or SafeRunner()

    def is_available(self, python: str | None = None) -> bool:
        py = python or resolve_python()
        result = self._runner.run([py, "-m", "bandit", "--version"])
        return result.exit_code == 0

    def version(self, python: str | None = None) -> str | None:
        py = python or resolve_python()
        result = self._runner.run([py, "-m", "bandit", "--version"])
        if result.exit_code != 0:
            return None
        # "bandit 1.7.5\n  ..."
        for line in result.stdout.splitlines():
            if line.strip().startswith("bandit"):
                return line.strip().split()[-1]
        return None

    def scan(
        self,
        target: Path,
        min_severity: Severity = "LOW",
        min_confidence: Confidence = "LOW",
        skips: list[str] | None = None,
        python: str | None = None,
    ) -> SecurityReport:
        """Run bandit on *target* (file or directory)."""
        py = python or resolve_python()

        if not self.is_available(py):
            return SecurityReport(
                tool_available=False,
                project_root=target if target.is_dir() else target.parent,
                error="bandit is not installed. Run: pip install bandit",
            )

        cmd = [
            py, "-m", "bandit",
            "-f", "json",
            "-l",  # include low severity
            "-i",  # include low confidence
            "--quiet",
        ]

        if skips:
            cmd += ["--skip", ",".join(skips)]

        cmd.append("-r" if target.is_dir() else "")
        if target.is_dir():
            cmd.append(str(target))
        else:
            cmd.append(str(target))

        # Remove empty string from cmd
        cmd = [c for c in cmd if c]

        result = self._runner.run(cmd)

        # Bandit exits 1 on issues found, 0 on clean — both are valid
        if result.exit_code not in (0, 1):
            return SecurityReport(
                tool_available=True,
                project_root=target if target.is_dir() else target.parent,
                error=f"bandit error (exit {result.exit_code}): {result.stderr[:200]}",
            )

        try:
            data = json.loads(result.stdout or "{}")
        except json.JSONDecodeError:
            return SecurityReport(
                tool_available=True,
                project_root=target if target.is_dir() else target.parent,
                error="Failed to parse bandit JSON output",
            )

        raw_results = data.get("results", [])
        metrics = data.get("metrics", {})

        # Count total files from metrics
        files_scanned = len([k for k in metrics if k != "_totals"])

        sev_order = {"HIGH": 3, "MEDIUM": 2, "LOW": 1, "UNDEFINED": 0}
        min_sev_rank = sev_order.get(min_severity, 0)
        min_conf_rank = sev_order.get(min_confidence, 0)

        issues: list[SecurityIssue] = []
        for item in raw_results:
            sev: Severity = item.get("issue_severity", "UNDEFINED").upper()
            conf: Confidence = item.get("issue_confidence", "UNDEFINED").upper()

            if sev_order.get(sev, 0) < min_sev_rank:
                continue
            if sev_order.get(conf, 0) < min_conf_rank:
                continue

            issues.append(SecurityIssue(
                test_id=item.get("test_id", ""),
                test_name=item.get("test_name", ""),
                severity=sev,
                confidence=conf,
                message=item.get("issue_text", ""),
                filename=item.get("filename", ""),
                line_number=item.get("line_number", 0),
                col_offset=item.get("col_offset", 0),
                code=item.get("code", "").strip(),
            ))

        return SecurityReport(
            issues=issues,
            files_scanned=files_scanned,
            project_root=target if target.is_dir() else target.parent,
            tool_available=True,
        )
