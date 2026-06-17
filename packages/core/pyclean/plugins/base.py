"""Plugin base class — stable API from v0.3 onward."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from pyclean.models.result import AnalysisResult


class PyCleanPlugin(ABC):
    """
    Abstract base for PyClean plugins.

    Install a plugin by:
    1. Creating a Python package that subclasses PyCleanPlugin
    2. Registering it via the 'pyclean.plugins' entry point group:

        [project.entry-points."pyclean.plugins"]
        my-plugin = "pyclean_my_plugin:MyPlugin"

    Note: The plugin API is marked @experimental until v1.0.
    Breaking changes may occur in minor versions.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique plugin identifier, e.g. 'mypy'."""

    @property
    @abstractmethod
    def version(self) -> str:
        """Plugin version string."""

    @property
    @abstractmethod
    def description(self) -> str:
        """One-line plugin description."""

    def analyze(self, target: Path, config: dict) -> AnalysisResult | None:
        """
        Optional: run analysis and return results.
        Return None to skip contributing results.
        """
        return None

    def health_score(self) -> float | None:
        """
        Optional: contribute a 0-100 score to the health report.
        Return None to not contribute.
        """
        return None
