"""Plugin discovery and registry via importlib.metadata entry points."""

from __future__ import annotations

import importlib.metadata
import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pyclean.plugins.base import PyCleanPlugin

logger = logging.getLogger(__name__)

ENTRY_POINT_GROUP = "pyclean.plugins"


class PluginRegistry:
    """Discovers and loads installed PyClean plugins."""

    def __init__(self) -> None:
        self._plugins: dict[str, "PyCleanPlugin"] | None = None

    def discover(self) -> dict[str, "PyCleanPlugin"]:
        """Return a dict of {name: plugin_instance} for all installed plugins."""
        if self._plugins is not None:
            return self._plugins

        plugins: dict[str, "PyCleanPlugin"] = {}
        try:
            eps = importlib.metadata.entry_points(group=ENTRY_POINT_GROUP)
            for ep in eps:
                try:
                    cls = ep.load()
                    instance = cls()
                    plugins[instance.name] = instance
                    logger.debug("Loaded plugin: %s v%s", instance.name, instance.version)
                except Exception as exc:
                    logger.warning("Failed to load plugin %s: %s", ep.name, exc)
        except Exception as exc:
            logger.warning("Plugin discovery failed: %s", exc)

        self._plugins = plugins
        return plugins

    def get(self, name: str) -> "PyCleanPlugin | None":
        return self.discover().get(name)

    @property
    def names(self) -> list[str]:
        return list(self.discover().keys())
