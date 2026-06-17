"""Abstract base class for all tool integrations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from pyclean.models.result import ToolResult
from pyclean.utils.subprocess import SafeRunner


class ToolIntegration(ABC):
    """
    Abstract interface for every external tool PyClean wraps.

    Implementations must be:
    - Stateless (no mutable instance state between calls)
    - Mockable (accept a SafeRunner in __init__ for test injection)
    - Safe (never shell=True, never execute user code)
    """

    def __init__(self, runner: SafeRunner) -> None:
        self.runner = runner

    @property
    @abstractmethod
    def name(self) -> str:
        """Short identifier, e.g. 'ruff', 'black'."""

    @abstractmethod
    def is_available(self, python: str) -> bool:
        """Return True if the tool is installed and executable."""

    @abstractmethod
    def version(self, python: str) -> str | None:
        """Return version string, or None if not available."""

    def _module_cmd(self, python: str, args: list[str]) -> list[str]:
        """Build a 'python -m <tool> ...' command."""
        return [python, "-m", self.name, *args]
