# PyClean — The Python Code Quality Platform

!!! tip "v1.0.0 is here"
    PyClean 1.0.0 is the first production release. [See what's new](changelog.md).

PyClean is not another formatter. It's not another linter.
It's **the single place where Python developers improve, inspect, understand, modernize, and maintain their projects**.

## What makes PyClean different?

| Other tools | PyClean |
|-------------|---------|
| You run 5+ different tools | One command |
| Plain text output | Beautiful Rich terminal UI |
| Blindly apply changes | Interactive diff review |
| No project overview | Health score dashboard |
| Separate CI steps | Single `pyclean report` |
| Hard to extend | Plugin SDK |

## Architecture

```mermaid
graph TD
    CLI[pyclean CLI] --> Engine[Core Engine]
    VSCode[VS Code Extension] --> Engine
    Engine --> Ruff[Ruff]
    Engine --> Bandit[Bandit]
    Engine --> Vulture[Vulture]
    Engine --> Coverage[coverage.py]
    Engine --> Pytest[pytest]
    Engine --> Pyupgrade[pyupgrade]
    Engine --> Plugins[Plugins]
```

## Get Started

=== "pip"

    ```bash
    pip install pyclean
    pyclean doctor
    ```

=== "uv"

    ```bash
    uv tool install pyclean
    pyclean doctor
    ```

=== "VS Code"

    Search for **PyClean** in the Extensions panel.

## Quick Demo

```bash
# See your project health at a glance
pyclean health

# Full report saved as HTML
pyclean report --format html --output report.html

# Review proposed changes before accepting
pyclean review
```
