"""Unit tests for the PyClean Plugin SDK."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import pytest

from pyclean.plugin.base import HookResult, PluginMetadata, PyCleanPlugin
from pyclean.plugin.registry import PluginRegistry, get_registry, reset_registry


# ── Fixtures / helpers ────────────────────────────────────────────────────────

class MinimalPlugin(PyCleanPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(name="minimal", version="1.0.0")


class HookCapturingPlugin(PyCleanPlugin):
    """Records which hooks were called and what args they received."""

    def __init__(self):
        self.calls: list[str] = []
        self.setup_called = False
        self.teardown_called = False

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(name="hook-capturing", version="1.0.0", description="Test plugin")

    def setup(self, root, config):
        self.setup_called = True

    def teardown(self, root, config):
        self.teardown_called = True

    def on_doctor(self, root, config) -> HookResult:
        self.calls.append("on_doctor")
        return HookResult.ok("Doctor hook ran")

    def on_before_clean(self, root, config) -> HookResult:
        self.calls.append("on_before_clean")
        return HookResult.ok()

    def on_after_report(self, root, config, result) -> HookResult:
        self.calls.append("on_after_report")
        return HookResult(success=True, messages=["report done"], data={"root": str(root)})


class FailingPlugin(PyCleanPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(name="failing", version="0.1.0")

    def on_doctor(self, root, config) -> HookResult:
        return HookResult.fail("Something is wrong", exit_code=1)


class RaisingPlugin(PyCleanPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(name="raising", version="0.1.0")

    def on_doctor(self, root, config):
        raise RuntimeError("Plugin exploded")


# ── HookResult ────────────────────────────────────────────────────────────────

class TestHookResult:
    def test_ok_default(self):
        r = HookResult.ok()
        assert r.success is True
        assert r.exit_code == 0
        assert r.messages == []

    def test_ok_with_message(self):
        r = HookResult.ok("all good")
        assert r.messages == ["all good"]
        assert r.success is True

    def test_ok_with_data(self):
        r = HookResult.ok("ok", score=95)
        assert r.data["score"] == 95

    def test_fail_default_exit_code(self):
        r = HookResult.fail("broken")
        assert r.success is False
        assert r.exit_code == 1
        assert r.messages == ["broken"]

    def test_fail_custom_exit_code(self):
        r = HookResult.fail("broken", exit_code=2)
        assert r.exit_code == 2

    def test_fail_with_data(self):
        r = HookResult.fail("broken", count=5)
        assert r.data["count"] == 5

    def test_direct_construction(self):
        r = HookResult(success=True, messages=["a", "b"], data={"x": 1}, exit_code=0)
        assert len(r.messages) == 2
        assert r.data["x"] == 1


# ── PluginMetadata ────────────────────────────────────────────────────────────

class TestPluginMetadata:
    def test_required_fields(self):
        m = PluginMetadata(name="test", version="1.0.0")
        assert m.name == "test"
        assert m.version == "1.0.0"

    def test_optional_defaults(self):
        m = PluginMetadata(name="test", version="1.0.0")
        assert m.description == ""
        assert m.author == ""
        assert m.homepage == ""
        assert m.requires_pyclean == ">=1.0.0"


# ── PyCleanPlugin ─────────────────────────────────────────────────────────────

class TestPyCleanPlugin:
    def test_metadata_required(self):
        class NoMetadata(PyCleanPlugin):
            pass
        p = NoMetadata()
        with pytest.raises(NotImplementedError):
            _ = p.metadata

    def test_all_hooks_return_none_by_default(self):
        p = MinimalPlugin()
        root = Path("/tmp")
        cfg: dict = {}
        assert p.on_before_clean(root, cfg) is None
        assert p.on_after_clean(root, cfg, None) is None
        assert p.on_before_lint(root, cfg) is None
        assert p.on_after_lint(root, cfg, None) is None
        assert p.on_before_security(root, cfg) is None
        assert p.on_after_security(root, cfg, None) is None
        assert p.on_before_report(root, cfg) is None
        assert p.on_after_report(root, cfg, None) is None
        assert p.on_doctor(root, cfg) is None

    def test_get_commands_returns_empty_list(self):
        assert MinimalPlugin().get_commands() == []

    def test_repr(self):
        assert "minimal" in repr(MinimalPlugin())

    def test_setup_and_teardown_are_no_ops(self):
        p = MinimalPlugin()
        p.setup(Path("/tmp"), {})   # should not raise
        p.teardown(Path("/tmp"), {})


# ── PluginRegistry ────────────────────────────────────────────────────────────

class TestPluginRegistry:
    def setup_method(self):
        self.registry = PluginRegistry()

    def test_load_plugin_class(self):
        instance = self.registry.load(MinimalPlugin)
        assert isinstance(instance, MinimalPlugin)
        assert self.registry.count == 1

    def test_load_duplicate_raises(self):
        self.registry.load(MinimalPlugin)
        with pytest.raises(ValueError, match="already loaded"):
            self.registry.load(MinimalPlugin)

    def test_load_non_plugin_raises(self):
        with pytest.raises(TypeError):
            self.registry.load(object)  # type: ignore[arg-type]

    def test_is_loaded(self):
        assert not self.registry.is_loaded(MinimalPlugin)
        self.registry.load(MinimalPlugin)
        assert self.registry.is_loaded(MinimalPlugin)

    def test_unload_existing(self):
        self.registry.load(MinimalPlugin)
        removed = self.registry.unload(MinimalPlugin)
        assert removed is True
        assert self.registry.count == 0
        assert not self.registry.is_loaded(MinimalPlugin)

    def test_unload_nonexistent_returns_false(self):
        assert self.registry.unload(MinimalPlugin) is False

    def test_plugins_property_is_copy(self):
        self.registry.load(MinimalPlugin)
        plugins = self.registry.plugins
        plugins.clear()
        assert self.registry.count == 1  # original unaffected

    def test_call_hook_returns_results(self):
        self.registry.load(HookCapturingPlugin)
        results = self.registry.call_hook("on_doctor", root=Path("/tmp"))
        assert len(results) == 1
        assert results[0].success is True
        assert "Doctor hook ran" in results[0].messages

    def test_call_hook_skips_none_returns(self):
        self.registry.load(MinimalPlugin)   # returns None from on_doctor
        results = self.registry.call_hook("on_doctor", root=Path("/tmp"))
        assert results == []

    def test_call_hook_with_kwargs(self):
        self.registry.load(HookCapturingPlugin)
        results = self.registry.call_hook(
            "on_after_report", root=Path("/tmp"), result=None
        )
        assert len(results) == 1

    def test_raising_plugin_does_not_crash(self):
        """Exceptions in plugins must never crash PyClean."""
        self.registry.load(RaisingPlugin)
        results = self.registry.call_hook("on_doctor", root=Path("/tmp"))
        assert results == []   # exception swallowed, no result

    def test_setup_all(self):
        self.registry.load(HookCapturingPlugin)
        plugin = self.registry.plugins[0]
        self.registry.setup_all(Path("/tmp"))
        assert plugin.setup_called is True  # type: ignore[attr-defined]

    def test_teardown_all(self):
        self.registry.load(HookCapturingPlugin)
        plugin = self.registry.plugins[0]
        self.registry.teardown_all(Path("/tmp"))
        assert plugin.teardown_called is True  # type: ignore[attr-defined]

    def test_multiple_plugins_all_called(self):
        self.registry.load(MinimalPlugin)
        self.registry.load(HookCapturingPlugin)
        results = self.registry.call_hook("on_doctor", root=Path("/tmp"))
        # MinimalPlugin returns None, HookCapturingPlugin returns HookResult
        assert len(results) == 1

    def test_get_all_commands_empty_by_default(self):
        self.registry.load(MinimalPlugin)
        assert self.registry.get_all_commands() == []


# ── Global registry ───────────────────────────────────────────────────────────

class TestGlobalRegistry:
    def setup_method(self):
        reset_registry()

    def teardown_method(self):
        reset_registry()

    def test_get_registry_creates_fresh(self):
        r = get_registry()
        assert isinstance(r, PluginRegistry)
        assert r.count == 0

    def test_get_registry_returns_same_instance(self):
        r1 = get_registry()
        r2 = get_registry()
        assert r1 is r2

    def test_reset_clears_registry(self):
        get_registry().load(MinimalPlugin)
        reset_registry()
        assert get_registry().count == 0


# ── Plugin SDK public imports ─────────────────────────────────────────────────

class TestPluginSdkPublicApi:
    def test_all_public_symbols_importable(self):
        from pyclean.plugin import (
            HookResult,
            PluginMetadata,
            PluginRegistry,
            PyCleanPlugin,
        )
        assert PyCleanPlugin
        assert PluginMetadata
        assert HookResult
        assert PluginRegistry
