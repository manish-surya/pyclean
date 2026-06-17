"""
PyClean Plugin SDK.

To build a PyClean plugin, subclass :class:`PyCleanPlugin` and register it via
an entry point in your ``pyproject.toml``::

    [project.entry-points."pyclean.plugins"]
    my_plugin = "my_package.plugin:MyPlugin"

Your plugin class will be discovered automatically when PyClean starts.
"""

from pyclean.plugin.base import HookResult, PluginMetadata, PyCleanPlugin
from pyclean.plugin.registry import PluginRegistry

__all__ = [
    "PyCleanPlugin",
    "PluginMetadata",
    "HookResult",
    "PluginRegistry",
]
