# Installation

## Python CLI

=== "pip"

    ```bash
    pip install pyclean
    ```

=== "uv (recommended)"

    ```bash
    uv tool install pyclean
    ```

=== "pipx"

    ```bash
    pipx install pyclean
    ```

### Requirements

- Python 3.10 or later
- [Ruff](https://github.com/astral-sh/ruff) — used by `clean`, `lint`, `fix`, `health`

All other tools are **optional** and auto-detected:

| Tool | Used by | Install |
|------|---------|---------|
| Bandit | `security`, `health` | `pip install bandit` |
| Vulture | `deadcode`, `health` | `pip install vulture` |
| pytest | `test`, `coverage` | `pip install pytest` |
| coverage.py | `coverage` | `pip install coverage pytest-cov` |
| pyupgrade | `modernize` | `pip install pyupgrade` |

Run `pyclean doctor` to check which tools are available.

## VS Code Extension

=== "VS Code Marketplace"

    1. Open VS Code
    2. Press `Ctrl+Shift+X` (or `Cmd+Shift+X` on macOS)
    3. Search for **PyClean**
    4. Click **Install**

=== "Command line"

    ```bash
    code --install-extension manish-surya-r.pyclean
    ```

=== "Open VSX"

    Available at [open-vsx.org](https://open-vsx.org/extension/manish-surya-r/pyclean)
    for VSCodium and other compatible editors.

### Extension Requirements

- VS Code 1.85+
- [Python extension](https://marketplace.visualstudio.com/items?itemName=ms-python.python)
- `pyclean` installed in the active Python environment
