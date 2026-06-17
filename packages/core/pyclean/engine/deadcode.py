"""DeadCodeEngine — orchestrates Vulture dead code detection."""

from __future__ import annotations

from pathlib import Path

from pyclean.config.schema import PyCleanConfig
from pyclean.integrations.vulture import VultureIntegration
from pyclean.models.deadcode import DeadCodeReport
from pyclean.utils.subprocess import SafeRunner


class DeadCodeEngine:
    """Run dead code detection via Vulture."""

    def __init__(
        self,
        config: PyCleanConfig | None = None,
        runner: SafeRunner | None = None,
    ) -> None:
        self.config = config or PyCleanConfig()
        self._runner = runner or SafeRunner(timeout_ms=self.config.timeout_ms)
        self._vulture = VultureIntegration(self._runner)

    def scan(self, target: Path, min_confidence: int = 60) -> DeadCodeReport:
        """Scan *target* for dead code."""
        return self._vulture.scan(target=target, min_confidence=min_confidence)

    def is_available(self) -> bool:
        return self._vulture.is_available()
