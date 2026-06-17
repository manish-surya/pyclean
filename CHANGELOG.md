# Changelog

## [Unreleased] — v0.3.0 (develop/v0.3.0)

### Architecture
- Monorepo restructure: `packages/core` (Python package) + `packages/vscode-extension` (TypeScript)
- Core engine is now a standalone Python package (`pip install pyclean`)
- VS Code extension communicates with core via JSON protocol; no business logic in extension
- Plugin architecture via `importlib.metadata` entry points (`pyclean.plugins` group)

### Python Package (`packages/core`)
- **Models**: `Diagnostic`, `AnalysisResult`, `HealthReport`, `CategoryScore` — all Pydantic v2
- **Config**: `PyCleanConfig` with `pyproject.toml [tool.pyclean]` support, aliases (`line-length`, `target-python`), and built-in profiles (`strict`, `minimal`, `ci`)
- **SafeRunner**: Subprocess wrapper that never uses `shell=True`; supports timeout, async
- **RuffIntegration**: JSON output mode (`--output-format json`) → typed `Diagnostic` objects
- **BlackIntegration**: Fallback formatter
- **FormatterEngine**: Auto-selects Ruff → Black; supports check-only and in-memory modes
- **AnalyzerEngine**: Lint with optional auto-fix; syntax check via `py_compile`
- **DoctorEngine**: Flutter Doctor-style checks for Python, venv, pip, uv, ruff, black, ty, bandit, vulture, coverage, pytest, git, config

### CLI (`pyclean` command)
- `pyclean clean` — format + fix with Rich progress spinner and summary table
- `pyclean lint` — structured lint output with severity colors and fix indicators
- `pyclean fix` — auto-fix lint issues in place
- `pyclean doctor [--fix]` — environment check with auto-install for missing tools
- `pyclean init [--yes]` — interactive or non-interactive `pyproject.toml` bootstrap
- All commands support `--json` for editor integrations
- `pyclean --version` — Rich panel version display

### VS Code Extension (`packages/vscode-extension`)
- **Compatibility layer**: auto-detects `native` mode (pyclean CLI installed) vs `legacy` mode (direct Black/Ruff subprocess). Existing 164+ users continue working unchanged.
- **New sidebar**: health score panel, quick-action button grid, native/legacy mode badge
- **New commands**: `pyclean.fixFile`, `pyclean.doctor`, `pyclean.health`, `pyclean.report`
- Version bumped to `0.3.0`, display name updated to "Python Code Quality Platform"

### CI/CD
- GitHub Actions matrix: Ubuntu × macOS × Windows × Python 3.10/3.11/3.12/3.13
- Tag-triggered release: publishes to PyPI, VS Code Marketplace, and Open VSX simultaneously
- TypeScript compile check on every PR

### Testing
- 72 tests: 13 unit (models) + 15 unit (config/subprocess/python_env) + 8 integration (formatter/analyzer) + 13 CLI tests
- All 72 passing on Python 3.10

### Migration
- All v0.2.x users: **no action required** — extension auto-falls back to legacy mode
- To enable native mode: `pip install pyclean` in your project environment

## 0.1.0
- Fixed: beautify no longer blocked by ruff lint issues before formatting
- Fixed: Python auto-detection (VS Code extension → python3 → python)
- Fixed: ruff exit code 1 no longer treated as hard error
- Updated: uses @vscode/vsce (replaces deprecated vsce package)

## 0.0.1
- Initial release
