"""
PyClean Plugin base class and hook protocol.

All plugins must subclass :class:`PyCleanPlugin` and implement the hooks they care about.
Unimplemented hooks return ``None`` (no-op), so you only override what you need.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


@dataclass
class PluginMetadata:
    """Static metadata about a plugin."""

    name: str
    """Short identifier, e.g. ``"myorg-pyclean-bandit-extra"``."""

    version: str
    """SemVer string, e.g. ``"1.0.0"``."""

    description: str = ""
    """One-line description shown in ``pyclean doctor``."""

    author: str = ""
    """Plugin author name or org."""

    requires_pyclean: str = ">=1.0.0"
    """Minimum PyClean version this plugin requires."""

    homepage: str = ""
    """URL to the plugin's homepage or docs."""


@dataclass
class HookResult:
    """
    Return value from a plugin hook.

    Plugins return a :class:`HookResult` from each hook to communicate
    success/failure, messages, and optional structured data back to PyClean.
    """

    success: bool = True
    """Whether the hook completed successfully."""

    messages: list[str] = field(default_factory=list)
    """Human-readable messages shown to the user."""

    data: dict[str, Any] = field(default_factory=dict)
    """Structured data that the calling engine may use."""

    exit_code: int = 0
    """Suggested exit code (0 = success, non-zero = failure)."""

    @classmethod
    def ok(cls, message: str = "", **data: Any) -> "HookResult":
        """Convenience constructor for a successful result."""
        return cls(success=True, messages=[message] if message else [], data=data)

    @classmethod
    def fail(cls, message: str, exit_code: int = 1, **data: Any) -> "HookResult":
        """Convenience constructor for a failed result."""
        return cls(success=False, messages=[message], data=data, exit_code=exit_code)


class PyCleanPlugin:
    """
    Base class for all PyClean plugins.

    Subclass this and override the hook methods you need.  All hooks receive
    the project root and a ``config`` dict (the ``[tool.pyclean.plugins.<name>]``
    table from ``pyproject.toml``), making them self-contained.

    Lifecycle::

        plugin = MyPlugin()
        plugin.setup(root, config)
        result = plugin.on_before_clean(root, config)
        # ... PyClean runs clean ...
        result = plugin.on_after_clean(root, config, clean_result)
        plugin.teardown(root, config)

    Hook execution order:
        1. ``setup``
        2. ``on_before_*`` hooks (in command order)
        3. PyClean runs the command
        4. ``on_after_*`` hooks
        5. ``teardown``
    """

    # ── Metadata ──────────────────────────────────────────────────────────────

    @property
    def metadata(self) -> PluginMetadata:
        """Return plugin metadata. Override in subclass."""
        raise NotImplementedError(
            f"{type(self).__name__} must implement the `metadata` property."
        )

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def setup(self, root: Path, config: dict[str, Any]) -> None:
        """Called once when the plugin is loaded. Use for initialisation."""

    def teardown(self, root: Path, config: dict[str, Any]) -> None:
        """Called once after all hooks complete. Use for cleanup."""

    # ── Doctor hook ───────────────────────────────────────────────────────────

    def on_doctor(self, root: Path, config: dict[str, Any]) -> Optional[HookResult]:
        """
        Called by ``pyclean doctor``.

        Return a :class:`HookResult` describing any plugin-specific checks,
        or ``None`` to skip.
        """
        return None

    # ── Clean hooks ───────────────────────────────────────────────────────────

    def on_before_clean(
        self, root: Path, config: dict[str, Any]
    ) -> Optional[HookResult]:
        """Called before ``pyclean clean`` runs."""
        return None

    def on_after_clean(
        self, root: Path, config: dict[str, Any], result: Any
    ) -> Optional[HookResult]:
        """Called after ``pyclean clean`` runs. ``result`` is the CleanResult."""
        return None

    # ── Lint hooks ────────────────────────────────────────────────────────────

    def on_before_lint(
        self, root: Path, config: dict[str, Any]
    ) -> Optional[HookResult]:
        """Called before ``pyclean lint`` runs."""
        return None

    def on_after_lint(
        self, root: Path, config: dict[str, Any], result: Any
    ) -> Optional[HookResult]:
        """Called after ``pyclean lint`` runs. ``result`` is the LintResult."""
        return None

    # ── Security hooks ────────────────────────────────────────────────────────

    def on_before_security(
        self, root: Path, config: dict[str, Any]
    ) -> Optional[HookResult]:
        """Called before ``pyclean security`` runs."""
        return None

    def on_after_security(
        self, root: Path, config: dict[str, Any], result: Any
    ) -> Optional[HookResult]:
        """Called after ``pyclean security`` runs. ``result`` is the SecurityReport."""
        return None

    # ── Report hooks ──────────────────────────────────────────────────────────

    def on_before_report(
        self, root: Path, config: dict[str, Any]
    ) -> Optional[HookResult]:
        """Called before ``pyclean report`` runs."""
        return None

    def on_after_report(
        self, root: Path, config: dict[str, Any], result: Any
    ) -> Optional[HookResult]:
        """
        Called after ``pyclean report`` runs. ``result`` is the FullReport.

        Plugins can use this to ship the report elsewhere — Slack, Jira,
        a custom dashboard, etc.
        """
        return None

    # ── Custom commands ───────────────────────────────────────────────────────

    def get_commands(self) -> list[Any]:
        """
        Return additional Typer commands to register under ``pyclean``.

        Each item should be a callable decorated with ``@app.command(...)``
        or a plain function that PyClean will register.  Return ``[]`` if
        the plugin adds no commands (default).
        """
        return []

    # ── Representation ────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        try:
            m = self.metadata
            return f"<PyCleanPlugin {m.name} v{m.version}>"
        except NotImplementedError:
            return f"<PyCleanPlugin {type(self).__name__}>"
