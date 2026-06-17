"""
Plugin registry — discovers, loads, and manages PyClean plugins.

Plugins are discovered via Python entry points under the group
``"pyclean.plugins"``.  They can also be loaded explicitly by path
for development/testing.
"""

from __future__ import annotations

import importlib
import importlib.metadata
import logging
from pathlib import Path
from typing import Any, Optional, Type

from pyclean.plugin.base import HookResult, PyCleanPlugin

logger = logging.getLogger(__name__)

_ENTRY_POINT_GROUP = "pyclean.plugins"


class PluginRegistry:
    """
    Singleton-style registry that holds all loaded plugin instances.

    Usage::

        registry = PluginRegistry()
        registry.discover()           # load from entry points
        registry.load(MyPlugin)       # or load explicitly

        results = registry.call_hook("on_after_report", root=Path("."), config={}, result=report)
    """

    def __init__(self) -> None:
        self._plugins: list[PyCleanPlugin] = []
        self._loaded_classes: set[Type[PyCleanPlugin]] = set()

    # ── Discovery ─────────────────────────────────────────────────────────────

    def discover(self) -> list[str]:
        """
        Discover and load plugins via ``pyclean.plugins`` entry points.

        Returns a list of successfully loaded plugin names.
        """
        loaded: list[str] = []
        try:
            eps = importlib.metadata.entry_points(group=_ENTRY_POINT_GROUP)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Entry point discovery failed: %s", exc)
            return loaded

        for ep in eps:
            try:
                plugin_cls: Type[PyCleanPlugin] = ep.load()
                if not (isinstance(plugin_cls, type) and issubclass(plugin_cls, PyCleanPlugin)):
                    logger.warning("Entry point %r is not a PyCleanPlugin subclass", ep.name)
                    continue
                self.load(plugin_cls)
                loaded.append(ep.name)
                logger.debug("Loaded plugin %r from entry point", ep.name)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed to load plugin %r: %s", ep.name, exc)

        return loaded

    def load(self, plugin_cls: Type[PyCleanPlugin]) -> PyCleanPlugin:
        """
        Explicitly load a plugin class into the registry.

        Raises ``TypeError`` if ``plugin_cls`` is not a ``PyCleanPlugin`` subclass.
        Raises ``ValueError`` if the class has already been loaded.
        """
        if not (isinstance(plugin_cls, type) and issubclass(plugin_cls, PyCleanPlugin)):
            raise TypeError(f"{plugin_cls!r} must be a subclass of PyCleanPlugin")
        if plugin_cls in self._loaded_classes:
            raise ValueError(f"Plugin class {plugin_cls.__name__!r} already loaded")

        instance = plugin_cls()
        self._plugins.append(instance)
        self._loaded_classes.add(plugin_cls)
        return instance

    def unload(self, plugin_cls: Type[PyCleanPlugin]) -> bool:
        """Remove a plugin. Returns True if removed, False if not found."""
        before = len(self._plugins)
        self._plugins = [p for p in self._plugins if type(p) is not plugin_cls]
        self._loaded_classes.discard(plugin_cls)
        return len(self._plugins) < before

    # ── Hook dispatch ─────────────────────────────────────────────────────────

    def call_hook(
        self,
        hook_name: str,
        root: Path,
        config: Optional[dict[str, Any]] = None,
        **kwargs: Any,
    ) -> list[HookResult]:
        """
        Call ``hook_name`` on every registered plugin that implements it.

        Plugins that raise exceptions are logged and skipped (no crash).
        Returns a list of non-None :class:`HookResult` objects.
        """
        config = config or {}
        results: list[HookResult] = []
        for plugin in self._plugins:
            hook = getattr(plugin, hook_name, None)
            if hook is None or not callable(hook):
                continue
            try:
                result = hook(root=root, config=config, **kwargs)
                if result is not None:
                    results.append(result)
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Plugin %r raised in hook %r: %s",
                    type(plugin).__name__,
                    hook_name,
                    exc,
                )
        return results

    def setup_all(self, root: Path, config: Optional[dict[str, Any]] = None) -> None:
        """Call ``setup()`` on every registered plugin."""
        config = config or {}
        for plugin in self._plugins:
            try:
                plugin.setup(root, config)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Plugin %r raised in setup: %s", type(plugin).__name__, exc)

    def teardown_all(self, root: Path, config: Optional[dict[str, Any]] = None) -> None:
        """Call ``teardown()`` on every registered plugin."""
        config = config or {}
        for plugin in self._plugins:
            try:
                plugin.teardown(root, config)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Plugin %r raised in teardown: %s", type(plugin).__name__, exc)

    # ── Introspection ─────────────────────────────────────────────────────────

    @property
    def plugins(self) -> list[PyCleanPlugin]:
        """All currently loaded plugin instances (read-only view)."""
        return list(self._plugins)

    @property
    def count(self) -> int:
        return len(self._plugins)

    def is_loaded(self, plugin_cls: Type[PyCleanPlugin]) -> bool:
        return plugin_cls in self._loaded_classes

    def get_all_commands(self) -> list[Any]:
        """Collect all custom CLI commands from all plugins."""
        commands: list[Any] = []
        for plugin in self._plugins:
            try:
                commands.extend(plugin.get_commands())
            except Exception as exc:  # noqa: BLE001
                logger.warning("Plugin %r raised in get_commands: %s", type(plugin).__name__, exc)
        return commands

    def __repr__(self) -> str:
        return f"<PluginRegistry plugins={self.count}>"


# Global default registry — used by the CLI
_default_registry: Optional[PluginRegistry] = None


def get_registry() -> PluginRegistry:
    """Return the global default registry, creating it if needed."""
    global _default_registry
    if _default_registry is None:
        _default_registry = PluginRegistry()
    return _default_registry


def reset_registry() -> None:
    """Reset the global registry (useful in tests)."""
    global _default_registry
    _default_registry = None
