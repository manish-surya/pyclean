# Plugin SDK

PyClean is designed to be extended. The Plugin SDK lets you:

- Add custom analysis steps before or after any built-in command
- Ship reports to external systems (Slack, Jira, dashboards)
- Add entirely new `pyclean` sub-commands
- Integrate proprietary or internal tools into the PyClean ecosystem

## Minimal Example

```python
# my_package/plugin.py
from pathlib import Path
from pyclean.plugin import PyCleanPlugin, PluginMetadata, HookResult

class MyPlugin(PyCleanPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="my-pyclean-plugin",
            version="1.0.0",
            description="My custom plugin",
        )

    def on_after_report(self, root, config, result) -> HookResult:
        """Called after pyclean report completes."""
        print(f"Report done! Score: {result.overall_score}")
        return HookResult.ok("Plugin finished")
```

## Registration

Register your plugin via a Python entry point:

```toml
# pyproject.toml
[project.entry-points."pyclean.plugins"]
my-plugin = "my_package.plugin:MyPlugin"
```

After installing your package, PyClean discovers it automatically. Verify with:

```bash
pyclean doctor
```

## Available Hooks

| Hook | Called when |
|------|-------------|
| `setup` | Plugin is loaded |
| `teardown` | Session ends |
| `on_doctor` | `pyclean doctor` runs |
| `on_before_clean` | Before `pyclean clean` |
| `on_after_clean` | After `pyclean clean` |
| `on_before_lint` | Before `pyclean lint` |
| `on_after_lint` | After `pyclean lint` |
| `on_before_security` | Before `pyclean security` |
| `on_after_security` | After `pyclean security` |
| `on_before_report` | Before `pyclean report` |
| `on_after_report` | After `pyclean report` |
| `get_commands` | Returns custom CLI commands |

All hooks are optional — only override what you need.

## HookResult

```python
# Success
return HookResult.ok("Everything looks good", extra_data={"key": "value"})

# Failure
return HookResult.fail("Something went wrong", exit_code=1)

# Custom
return HookResult(
    success=True,
    messages=["Line 1", "Line 2"],
    data={"items": [...]},
    exit_code=0,
)
```

## Plugin Configuration

Users configure your plugin in their `pyproject.toml`:

```toml
[tool.pyclean.plugins.my-plugin]
webhook_url = "https://hooks.slack.com/services/..."
channel = "#code-quality"
```

Your hook receives this as the `config` dict:

```python
def on_after_report(self, root, config, result):
    webhook = config.get("webhook_url", "")
    channel = config.get("channel", "#general")
    # ...
```
