"""
PyClean — The Python Code Quality Platform.

Orchestrates Ruff, Bandit, Vulture, coverage.py, pytest, and more
into one seamless developer experience.

Public API (stable as of v1.0.0):

    from pyclean import __version__
    from pyclean.config import PyCleanConfig
    from pyclean.plugin import PyCleanPlugin, PluginMetadata, HookResult, PluginRegistry
    from pyclean.engine.health import HealthEngine
    from pyclean.engine.security import SecurityEngine
    from pyclean.engine.deadcode import DeadCodeEngine
    from pyclean.engine.coverage import CoverageEngine
    from pyclean.engine.testing import TestEngine
    from pyclean.engine.report import ReportEngine
    from pyclean.models.health import HealthReport, CategoryScore
    from pyclean.models.security import SecurityReport, SecurityIssue
    from pyclean.models.deadcode import DeadCodeReport, DeadCodeItem
    from pyclean.models.coverage import CoverageReport, FileCoverage
    from pyclean.models.testing import TestReport, TestResult
    from pyclean.models.report import FullReport, ReportSection
"""

__version__ = "1.0.0"
__author__ = "Manish"
__license__ = "MIT"
__url__ = "https://pyclean.dev"

__all__ = [
    "__version__",
    "__author__",
    "__license__",
    "__url__",
]
