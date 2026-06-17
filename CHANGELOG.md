# Changelog

## [v1.0.0] — 2026-06-17 — Production Release 🎉

### Highlights

PyClean 1.0.0 is the first production-stable release. The architecture is complete, the API is stable, and PyClean is ready for enterprise use.

### Plugin SDK

- **`PyCleanPlugin`** base class: override any combination of 11 hooks (`setup`, `teardown`, `on_doctor`, `on_before_clean`, `on_after_clean`, `on_before_lint`, `on_after_lint`, `on_before_security`, `on_after_security`, `on_before_report`, `on_after_report`, `get_commands`)
- **`PluginRegistry`**: loads plugins from `pyclean.plugins` entry point group; `call_hook()` dispatches with full exception isolation (a crashing plugin never crashes PyClean); `count`, `is_loaded()`, `discover()`, `setup_all()`, `teardown_all()`
- **`HookResult`**: `ok()` / `fail()` factory methods; carries messages, typed data dict, exit_code
- **`PluginMetadata`**: name, version, description, author, requires_pyclean, homepage
- Global registry helpers: `get_registry()` (singleton) and `reset_registry()` (for testing)
- Public re-exports from `pyclean.plugin`: `PyCleanPlugin`, `PluginMetadata`, `HookResult`, `PluginRegistry`

### GitHub Actions CI/CD

- **`test.yml`**: matrix over Python 3.10 / 3.11 / 3.12 / 3.13 × ubuntu / macos / windows-latest; concurrency cancel-in-progress; Codecov upload on ubuntu+3.12
- **`lint.yml`**: Ruff check + format via `astral-sh/ruff-action@v1`; `ty` typecheck (non-blocking)
- **`publish.yml`**: tag-triggered (`v*.*.*`); jobs: `test` → `pypi` (trusted publishing, no tokens) + `vscode` (vsce + ovsx) → `github-release` (changelog-section extracted by awk)

### Documentation

- Complete README rewrite with shields.io badges, command table (16 commands), health score weights, interactive review demo, CI YAML example, Plugin SDK example, architecture diagram, roadmap
- MkDocs Material site structure for **pyclean.dev**: dark/light toggle, `docs/index.md`, `docs/getting-started/installation.md`, `docs/plugins/index.md`
- `mkdocs.yml` with full navigation, Material theme, code copy, search, Git revision dates

### Package (`packages/core/pyproject.toml`)

- Version: `1.0.0`
- `Development Status :: 5 - Production/Stable`
- Docs extras (`mkdocs-material`, `mkdocs-git-revision-date-localized-plugin`)
- Changelog URL, `pyclean.plugins` entry-point group scaffold
- Python requires: `>=3.10`

### API Stability

The following modules are now part of the stable public API:
- `pyclean.plugin` — Plugin SDK
- `pyclean.models` — All data models
- `pyclean.engine` — Core engine interfaces

### Testing

- 33 new tests: `test_plugin.py` — TestHookResult (7), TestPluginMetadata (2), TestPyCleanPlugin (5), TestPluginRegistry (14), TestGlobalRegistry (3), TestPluginSdkPublicApi (1)
- Total: **341 passed, 1 skipped** (across all milestones v0.3.0–v1.0.0)

---

## [v0.7.0] — develop/v0.7.0 — Report Engine

### New Command

- **`pyclean report`** — Comprehensive project quality report. Runs health, security, dead code, coverage, and test checks concurrently and outputs results in multiple formats.

  - **`--format terminal`** (default): Rich panels per section with tables, progress bars, colour-coded hotspots
  - **`--format markdown`**: Full Markdown document with summary table and per-section detail tables
  - **`--format html`**: Self-contained dark-theme HTML with block progress bars, severity badges, XSS-safe via `html.escape`
  - **`--format json`**: Enriched JSON with raw section data (categories, issues, items, files, failure lists)
  - **`--output FILE`**: Write report to file instead of stdout
  - **`--include`**: Comma-separated section whitelist (`health,security,deadcode,coverage,testing`)
  - **`--exclude`**: Comma-separated section blacklist
  - **`--coverage-threshold N`**: Minimum coverage % passed through to coverage section
  - **`--coverage-source PKG`**: Source package for coverage measurement
  - Exit 0 when all included sections pass; exit 1 when any section fails

### New Models

- `ReportSection`: per-section name, title, passed, score (optional), summary, duration_s, error
- `FullReport`: aggregates all sections; computed `overall_passed` (all pass), `overall_score` (mean of scored sections), `failed_sections`, `project_name`, `to_dict()`

### New Engine

- `ReportEngine`: `ThreadPoolExecutor(max_workers=4)` runs all 5 section engines concurrently; attaches raw result objects to `FullReport` for rich formatting; preserves stable section order

### New Package: `pyclean.formatters`

- `terminal.py`: Rich-formatted per-section panels
- `markdown.py`: Markdown document with summary and detail tables
- `html.py`: Self-contained dark-theme HTML; `_e()` helper wraps `html.escape`
- `json_fmt.py`: Enriched JSON serialiser over `FullReport.to_dict()`

### Testing

- 49 new tests: `test_report.py` (36 unit), `test_cli_v07.py` (13 CLI)
- Covers: FullReport computed properties, all four formatters, section filtering, file output, coverage options, exit codes
- Total: **308 passed, 1 skipped**

---

## [v0.6.0] — develop/v0.6.0

### New Commands

- **`pyclean security`** — Bandit-backed security scanner. Runs Bandit with JSON output, filters by `--min-severity` (LOW/MEDIUM/HIGH) and `--min-confidence`. Rich table sorted by severity rank (HIGH first). `--json` for editor integration. Exit 1 when HIGH or MEDIUM issues exist.

- **`pyclean deadcode`** — Vulture-backed dead code detector. Parses vulture text output via regex (handles function/class/variable/import/method/attribute/property kinds). `--min-confidence` filter (default 60). Rich table grouped by kind with colour-coded confidence labels. Exit 1 on high-confidence (≥90%) findings.

- **`pyclean coverage`** — pytest-cov-backed coverage measurement. Auto-detects source root (src layout → top-level packages → `.`). `--source` override. `--threshold` enforcement with exit 1 on failure. Per-file table with 20-cell block progress bars and missing-line lists. JSON report written to temp file and cleaned up after parse.

- **`pyclean test`** — pytest runner with Rich summary. Primary path via `pytest-json-report` for structured data; fallback regex-parses `-v` text output (handles `SKIPPED (reason)` annotations). `-k` keyword and `-m` marker filters. `--watch` re-runs every 5 s. Exit 1 on any failure or error.

- **`pyclean benchmark`** — `timeit`-based micro-benchmarking (no external tool). `--stmt` for inline expressions or a file argument for script timing. `--number`/`--repeat` control. Reports best/mean/worst/stdev in auto-scaled µs/ms/s. Visual normalised bar chart (worst = 20 cells). `--json` suppresses Rich output and emits pure JSON.

- **`pyclean profile`** — `cProfile`+`pstats`-based profiler (no external tool). Accepts any `.py` script. `--top N` hotspots, `--sort` by cumulative/tottime/calls/filename. Top 3 rows highlighted red/yellow. `--json` suppresses Rich output and emits pure JSON.

### Models

- `SecurityIssue`, `SecurityReport`: severity/confidence rank, color, location; `passed` = no HIGH or MEDIUM; `summary` string
- `DeadCodeItem`, `DeadCodeReport`: confidence labels/colors; `high_confidence` filter (≥90); `by_kind` dict; `passed` = no high-confidence items
- `FileCoverage`, `CoverageReport`: per-file executed/missing lines, 20-cell block bar, threshold enforcement, `passed` property
- `TestResult`, `TestReport`: `short_id` (last two `::` segments), status icons/colors; `failed` includes both `failed` and `error`; `success` = tool available and no failures

### Integrations

- `BanditIntegration`: `--version` probe for availability; JSON mode scan; filters by `severity_rank` and `confidence_rank`
- `VultureIntegration`: regex parser `r"^(.+?):(\d+): unused (\w+) '([^']+)' \((\d+)% confidence\)$"`; maps vulture kind strings to `DeadCodeType`

### Bug Fixes

- Fixed SKIPPED fallback-parser regex: `SKIPPED (reason)` lines were not matched because regex required `\s+\[` immediately after status
- Fixed benchmark and profile `--json` mode: suppressed `console.print()` calls that contaminated JSON stdout

### Testing

- 79 new tests: `test_security.py` (22), `test_deadcode.py` (20), `test_testing.py` (20), `test_cli_v06.py` (17)
- Total: **259 passed, 1 skipped**

---

## [v0.5.0] — develop/v0.5.0

### New Commands

- **`pyclean health`** — Project Health Dashboard. Runs 5 concurrent quality checks and produces a weighted score (0–100):
  - Formatting (20%) via Ruff format
  - Linting (35%) via Ruff check — issue density per 100 lines
  - Type Safety (20%) via `ty` or annotation heuristic fallback
  - Security (15%) via Bandit severity-weighted scoring
  - Dead Code (10%) via Ruff F4xx unused imports
  - Rich terminal output: ASCII score ring, category bars, per-category labels (Excellent/Good/Fair/Needs Work/Poor), auto-generated recommendations. `--json` for editor integration. `--watch` re-runs every 30s. `--quiet` for CI score-only output.

- **`pyclean deps`** — Dependency Analyser. Parses `pyproject.toml` or `requirements.txt`, enriches with `pip list --outdated`, detects unused imports via Ruff F401.
  - Rich table: package name, declared version, installed, latest, status badge, dev flag
  - `--outdated` to filter to only outdated packages
  - `--json` for structured output; exit code 1 when outdated packages exist
  - Panels for unused imports and upgrade suggestions

### VS Code Dashboard

- **`DashboardPanel`** (`src/ui/dashboard/DashboardPanel.ts`) — full webview panel:
  - Animated SVG health score ring with per-score colour (green/yellow/orange/red)
  - Category breakdown grid with progress bars
  - Quick-action buttons: Clean, Fix, Lint, Modernize, Doctor, Deps — all open a terminal and run the command
  - Auto-generated recommendations list
  - Auto-refreshes on Python file save
  - Graceful fallback HTML for legacy mode (package not installed)
  - Accessible via `pyclean.openDashboard` command and the existing `pyclean.health` command

### Models

- `CategoryScore`: added `total` field, `color` computed property, `model_config`
- `HealthReport`: replaced `project: str` with `project_root: Path`; added `files_scanned`, `duration_ms`, `generated_at`; `recommendations` is now a computed `@property` (not a stored field) — auto-generates from lowest-scoring categories
- `Dependency`, `DepsReport`: new models with `outdated`, `up_to_date`, `unknown` filter properties and `summary` string

### Engine

- `HealthEngine`: `ThreadPoolExecutor(max_workers=4)` runs all 5 scoring methods concurrently. Missing tools return neutral score (50) not 0.
- `DepsEngine`: parse → pip-enrich → Ruff unused-import detection pipeline

### Testing

- 63 new tests: `test_health.py` (29), `test_deps.py` (21), `test_cli_v05.py` (13)
- Covers: CategoryScore clamping/bars/labels/colors, HealthReport weighted average, HealthEngine concurrency, DepsEngine parsing (pyproject + requirements), DepsEngine.run() enrichment, CLI JSON output, exit codes, quiet mode, outdated filtering
- Total: **180 passed, 1 skipped**

---

## [Unreleased] — v0.4.0 (develop/v0.4.0)

### New Commands
- `pyclean modernize` — upgrade Python syntax to a target version using pyupgrade. Supports `--check` (preview), `--python 3.12` (target), `--json`, `--quiet`. Shows per-file table of outdated constructs.
- `pyclean review` — **interactive diff review** (signature feature). Shows each fixable change as a unified diff. Keys: `a`=accept, `r`=reject, `A`=accept all, `R`=reject all, `u`=undo, `e`=explain (opens rule docs), `q`=quit. Applies accepted changes automatically. `--auto-accept` for non-interactive use.

### Enhancements
- `pyclean clean --diff`: shows a Rich syntax-highlighted unified diff before applying formatting changes
- `pyclean fix --unsafe`: enables Ruff unsafe fixes; `--ignore` flag added; per-file results table with fixed count and rules
- `pyclean fix --json`: structured JSON output with `stats.elapsed_ms`
- `RuffIntegration.check()` and `AnalyzerEngine.lint()` now accept `extra_args` for pass-through flags

### Models
- `ReviewSession`, `Change`, `ChangeStatus` Pydantic v2 models for tracking accept/reject state across a review pass
- `ReviewSession.from_ruff_diagnostics()`: builds a session from fixable Diagnostic objects
- `ModernizeEngine`: file + in-memory modernization, graceful fallback when pyupgrade absent

### Testing
- 45 new tests: `test_review.py` (22), `test_modernize.py` (9), `test_cli_v04.py` (14)
- Total: 117 passing, 1 skipped

---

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
