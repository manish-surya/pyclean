"""SecurityEngine — orchestrates Bandit security scanning."""

from __future__ import annotations

from pathlib import Path

from pyclean.config.schema import PyCleanConfig
from pyclean.integrations.bandit import BanditIntegration
from pyclean.models.security import Confidence, SecurityReport, Severity
from pyclean.utils.subprocess import SafeRunner


class SecurityEngine:
    """Run security checks via Bandit."""

    def __init__(
        self,
        config: PyCleanConfig | None = None,
        runner: SafeRunner | None = None,
    ) -> None:
        self.config = config or PyCleanConfig()
        self._runner = runner or SafeRunner(timeout_ms=self.config.timeout_ms)
        self._bandit = BanditIntegration(self._runner)

    def scan(
        self,
        target: Path,
        min_severity: Severity = "LOW",
        min_confidence: Confidence = "LOW",
        skips: list[str] | None = None,
    ) -> SecurityReport:
        """Scan *target* for security issues."""
        return self._bandit.scan(
            target=target,
            min_severity=min_severity,
            min_confidence=min_confidence,
            skips=skips,
        )

    def is_available(self) -> bool:
        return self._bandit.is_available()
