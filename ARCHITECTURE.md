# PyClean 2.0 — Software Architecture Document

> **Status:** Pre-implementation design. Awaiting approval before any code changes.
> **Current version:** v0.2.3 (VS Code extension only)
> **Target release:** v0.3.0 (architecture foundation)

---

## Table of Contents

1. [Vision & Guiding Principles](#1-vision--guiding-principles)
2. [Current State Analysis (v0.2.3)](#2-current-state-analysis-v023)
3. [Target Architecture](#3-target-architecture)
4. [Folder Structure](#4-folder-structure)
5. [Technology Decisions](#5-technology-decisions)
6. [CLI Design](#6-cli-design)
7. [VS Code Extension UI Design](#7-vs-code-extension-ui-design)
8. [UI Mockups (ASCII)](#8-ui-mockups-ascii)
9. [Integration Strategy](#9-integration-strategy)
10. [Plugin Architecture](#10-plugin-architecture)
11. [Testing Strategy](#11-testing-strategy)
12. [CI/CD Pipeline](#12-cicd-pipeline)
13. [Migration Strategy (v0.2.3 → v0.3.0)](#13-migration-strategy-v023--v030)
14. [Release Strategy](#14-release-strategy)
15. [Risk Analysis](#15-risk-analysis)
16. [Development Milestones](#16-development-milestones)

---

## 1. Vision & Guiding Principles

PyClean is **The Python Code Quality Platform** — not another formatter, not another linter. It is the single place where Python developers improve, inspect, understand, modernize, and maintain their projects.

Internally, PyClean orchestrates best-in-class ecosystem tools (Ruff, Ty, Bandit, Vulture, coverage.py, pytest, uv, pyupgrade) into one seamless experience delivered via:

- A **Python package** with a **Core Engine** — all business logic lives here
- A **modern CLI** — beautiful terminal UX powered by Rich
- A **VS Code extension** — graphical control center, zero business logic
- Future frontends (Cursor, JetBrains, MCP Server, Web UI) reuse the Core Engine unchanged

**Guiding principles** (in priority order):
1. Beautiful UX and UI
2. Safety — never modify code without explicit user consent
3. Speed — reuse Ruff/Ty wherever possible, parallelize, cache
4. Simplicity — one tool, one CLI, one config, one VS Code experience
5. Reliability and cross-platform support (Windows, macOS, Linux)
6. Extensibility — plugin-ready from day one
7. Production-grade architecture and maintainability

---

## 2. Current State Analysis (v0.2.3)

### What exists

- **VS Code extension only** — no Python package, no CLI, no tests, no CI
- `src/extension.ts` — activation, command registration, sidebar webview (≈240 lines)
- `src/pythonTools.ts` — subprocess orchestration for Black + Ruff via `python -m` (≈285 lines)
- `src/preview.ts` — interactive diff review with per-block accept/reject (≈490 lines)
- `src/utils.ts` — VS Code editor helpers (≈40 lines)
- **164+ VS Code installations** (real users, backward compat is mandatory)
- Tools used: Black (formatter), Ruff (linter + fixer)

### What is missing

- No Python package / Core Engine (all logic in TS extension)
- No CLI
- No tests of any kind
- No CI/CD
- No `pyproject.toml` configuration support
- No Doctor / Health / Dashboard / Reports
- No security scanning, dead code, coverage, modernization
- No plugin system
- Business logic mixed directly into the extension

### Strengths to preserve

- Interactive diff review (per-block accept/reject) — this is the signature feature
- Privacy-first: code never leaves the machine
- Safe subprocess execution (no `shell: true`, temp file isolation)
- Python interpreter auto-detection (VS Code extension → python3 → python)
- Existing settings schema (must remain backward compatible)

---

## 3. Target Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      PyClean Frontends                          │
│                                                                 │
│   VS Code Extension   │   CLI (pyclean)   │  Future: JetBrains  │
│   (TypeScript/Node)   │   (Python/Rich)   │  Cursor, MCP, Web   │
└───────────┬───────────┴────────┬──────────┴──────────────────────┘
            │                    │
            │   JSON-RPC / CLI subprocess calls                    │
            ▼                    ▼
┌─────────────────────────────────────────────────────────────────┐
│                     PyClean Core Engine                         │
│                    (Python Package: pyclean)                    │
│                                                                 │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────┐   │
│  │ Analyzer │  │ Formatter│  │  Fixer   │  │  Modernizer  │   │
│  └──────────┘  └──────────┘  └──────────┘  └──────────────┘   │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────┐   │
│  │ Security │  │DeadCode  │  │ Coverage │  │   Reporter   │   │
│  └──────────┘  └──────────┘  └──────────┘  └──────────────┘   │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────┐   │
│  │  Doctor  │  │  Deps    │  │  Tests   │  │  Benchmarks  │   │
│  └──────────┘  └──────────┘  └──────────┘  └──────────────┘   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │               Plugin System                             │   │
│  └─────────────────────────────────────────────────────────┘   │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │               Configuration Engine                      │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
            │
            ▼
┌─────────────────────────────────────────────────────────────────┐
│                   External Tool Integrations                    │
│   Ruff │ Ty │ Bandit │ Vulture │ coverage.py │ pytest │ uv      │
│   pyupgrade │ isort (fallback) │ radon                          │
└─────────────────────────────────────────────────────────────────┘
```

### Communication Protocol

The VS Code extension communicates with the Core Engine by spawning `pyclean` as a subprocess and parsing its structured JSON output. This keeps the extension thin, testable, and language-agnostic. The Core Engine can also be used directly from other tools via its Python API.

Long-term (post-v1.0), a local JSON-RPC server mode (`pyclean serve`) will allow the extension to maintain a persistent connection for faster repeated calls.

---

## 4. Folder Structure

```
pyclean/                              ← git repository root
│
├── packages/
│   ├── core/                         ← Python package (PyPI: pyclean)
│   │   ├── pyclean/
│   │   │   ├── __init__.py
│   │   │   ├── cli/                  ← CLI entry point (Typer + Rich)
│   │   │   │   ├── __init__.py
│   │   │   │   ├── main.py           ← `pyclean` root command
│   │   │   │   ├── commands/
│   │   │   │   │   ├── clean.py
│   │   │   │   │   ├── lint.py
│   │   │   │   │   ├── fix.py
│   │   │   │   │   ├── doctor.py
│   │   │   │   │   ├── report.py
│   │   │   │   │   ├── modernize.py
│   │   │   │   │   ├── deadcode.py
│   │   │   │   │   ├── security.py
│   │   │   │   │   ├── health.py
│   │   │   │   │   ├── benchmark.py
│   │   │   │   │   ├── profile.py
│   │   │   │   │   ├── deps.py
│   │   │   │   │   ├── test.py
│   │   │   │   │   ├── coverage.py
│   │   │   │   │   └── init.py
│   │   │   │   └── console.py        ← Rich console singleton
│   │   │   ├── engine/               ← Core Engine (pure Python, no CLI deps)
│   │   │   │   ├── __init__.py
│   │   │   │   ├── analyzer.py       ← Static analysis orchestration
│   │   │   │   ├── formatter.py      ← Ruff format + Black fallback
│   │   │   │   ├── fixer.py          ← Ruff --fix + pyupgrade
│   │   │   │   ├── modernizer.py     ← pyupgrade, syntax modernization
│   │   │   │   ├── security.py       ← Bandit integration
│   │   │   │   ├── deadcode.py       ← Vulture integration
│   │   │   │   ├── coverage.py       ← coverage.py integration
│   │   │   │   ├── deps.py           ← uv/pip dependency analysis
│   │   │   │   ├── doctor.py         ← Environment health checks
│   │   │   │   ├── health.py         ← Project health scoring
│   │   │   │   ├── reporter.py       ← Report generation (MD/HTML/JSON)
│   │   │   │   ├── benchmarks.py     ← Performance benchmarking
│   │   │   │   └── profiler.py       ← Code complexity profiling
│   │   │   ├── integrations/         ← Tool wrappers
│   │   │   │   ├── __init__.py
│   │   │   │   ├── base.py           ← Abstract tool interface
│   │   │   │   ├── ruff.py
│   │   │   │   ├── black.py
│   │   │   │   ├── ty.py
│   │   │   │   ├── bandit.py
│   │   │   │   ├── vulture.py
│   │   │   │   ├── coverage.py
│   │   │   │   ├── pytest.py
│   │   │   │   ├── uv.py
│   │   │   │   └── pyupgrade.py
│   │   │   ├── config/               ← Configuration engine
│   │   │   │   ├── __init__.py
│   │   │   │   ├── schema.py         ← Pydantic config model
│   │   │   │   ├── loader.py         ← pyproject.toml / pyclean.toml loader
│   │   │   │   └── profiles.py       ← Built-in profiles (strict, minimal, ci)
│   │   │   ├── plugins/              ← Plugin system
│   │   │   │   ├── __init__.py
│   │   │   │   ├── registry.py
│   │   │   │   ├── loader.py
│   │   │   │   └── base.py           ← Plugin ABC
│   │   │   ├── models/               ← Shared data models
│   │   │   │   ├── __init__.py
│   │   │   │   ├── result.py         ← AnalysisResult, Diagnostic, Fix
│   │   │   │   ├── report.py
│   │   │   │   └── health.py
│   │   │   └── utils/
│   │   │       ├── __init__.py
│   │   │       ├── python_env.py     ← Python/venv detection
│   │   │       ├── subprocess.py     ← Safe subprocess runner
│   │   │       ├── fs.py             ← Temp file management
│   │   │       └── version.py
│   │   ├── tests/
│   │   │   ├── unit/
│   │   │   ├── integration/
│   │   │   ├── cli/
│   │   │   └── fixtures/
│   │   ├── pyproject.toml
│   │   └── README.md
│   │
│   └── vscode-extension/             ← VS Code extension (TypeScript)
│       ├── src/
│       │   ├── extension.ts          ← Activation, command registration
│       │   ├── engine/
│       │   │   ├── client.ts         ← Core Engine subprocess client
│       │   │   └── protocol.ts       ← JSON protocol types
│       │   ├── ui/
│       │   │   ├── dashboard/        ← Project Dashboard webview
│       │   │   ├── review/           ← Interactive diff review (evolved)
│       │   │   ├── sidebar/          ← Activity bar sidebar
│       │   │   ├── statusbar/        ← Status bar provider
│       │   │   └── notifications/    ← Notification helpers
│       │   ├── providers/
│       │   │   ├── diagnostics.ts    ← VS Code DiagnosticsCollection
│       │   │   ├── codeActions.ts    ← Quick Fix provider
│       │   │   └── hover.ts          ← Hover info provider
│       │   └── utils/
│       │       ├── python.ts         ← Python interpreter resolution
│       │       └── config.ts         ← Extension config helpers
│       ├── tests/
│       ├── media/
│       │   └── icon.png
│       ├── package.json
│       ├── tsconfig.json
│       └── .vscodeignore
│
├── docs/                             ← Documentation (MkDocs-ready)
│   ├── index.md
│   ├── getting-started.md
│   ├── cli-reference.md
│   ├── configuration.md
│   ├── vscode.md
│   ├── plugins.md
│   ├── contributing.md
│   └── mkdocs.yml
│
├── .github/
│   ├── workflows/
│   │   ├── ci.yml                    ← Tests on every PR
│   │   ├── release.yml               ← Tag → publish PyPI + VS Code + OVSX
│   │   └── nightly.yml               ← Nightly integration tests
│   └── PULL_REQUEST_TEMPLATE.md
│
├── ARCHITECTURE.md                   ← This document
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE
└── README.md
```

---

## 5. Technology Decisions

### Core Engine (Python Package)

| Concern | Decision | Rationale |
|---|---|---|
| Language | Python 3.10+ | Target audience, type unions, structural pattern matching |
| CLI framework | **Typer** | Built on Click, excellent auto-completion, great with Rich |
| Terminal UI | **Rich** | Industry standard; panels, tables, progress bars, trees, spinners |
| Config schema | **Pydantic v2** | Fast validation, excellent error messages, IDE support |
| Config format | **pyproject.toml** `[tool.pyclean]` | Standard, single config file, no proliferation |
| Formatter | **Ruff format** (primary), Black (fallback) | Ruff format is 10-100x faster; Black as opt-in fallback |
| Linter | **Ruff** | Replaces flake8, isort, pyupgrade rules; extremely fast |
| Type checker | **Ty** (Astral) | New, fast; falls back gracefully if not installed |
| Security | **Bandit** | Industry standard Python security scanner |
| Dead code | **Vulture** | Best dead code detector for Python |
| Coverage | **coverage.py** | Standard; integrates with pytest |
| Modernization | **pyupgrade** + Ruff UP rules | Automated Python version upgrades |
| Package manager | **uv** (primary), pip (fallback) | 10-100x faster than pip |
| Testing | **pytest** + **pytest-cov** | Standard; rich plugin ecosystem |
| Subprocess safety | Custom safe runner (no `shell=True`) | Security, consistency, timeout support |

### VS Code Extension (TypeScript)

| Concern | Decision | Rationale |
|---|---|---|
| Language | TypeScript 5+ | Type safety, VS Code API compatibility |
| Build | `tsc` (keep existing) | No bundler needed for extension-only TS |
| Extension API | VS Code 1.90+ | Current baseline; broad compatibility |
| Webview UI | Vanilla HTML/CSS/JS | No React needed; VS Code CSS variables sufficient |
| Extension → Engine | JSON subprocess calls | Thin, testable, language-agnostic |
| Testing | `@vscode/test-electron` | Official VS Code extension test runner |

### CI/CD & Publishing

| Concern | Decision |
|---|---|
| CI | GitHub Actions |
| Python packaging | `pyproject.toml` + `hatchling` build backend |
| PyPI publishing | `pypa/gh-action-pypi-publish` |
| VS Code publishing | `@vscode/vsce` via `HaaS-Workflow` |
| Open VSX | `ovsx` CLI |
| Release trigger | Git tag `v*.*.*` triggers all three publishers |

---

## 6. CLI Design

### Command Overview

```
pyclean [OPTIONS] COMMAND [ARGS]...

Commands:
  clean       Format and fix code (Ruff format + Ruff fix)
  lint        Report lint issues without modifying code
  fix         Auto-fix lint issues (Ruff --fix)
  doctor      Check development environment health
  report      Generate project quality report
  modernize   Upgrade Python syntax to target version
  deadcode    Find unused code (Vulture)
  security    Security vulnerability scan (Bandit)
  health      Overall project health score
  benchmark   Benchmark code performance
  profile     Complexity and profiling analysis
  deps        Dependency analysis and vulnerability check
  test        Run test suite (pytest)
  coverage    Run tests with coverage report
  init        Initialize PyClean config in current project

Options:
  --version   Show version and exit
  --help      Show this message and exit
```

### Detailed Command Specs

#### `pyclean clean [PATH] [OPTIONS]`

Formats and fixes code. The "do everything" command for most users.

```
Options:
  --check          Dry-run: report changes without applying them
  --diff           Show unified diff of proposed changes
  --select RULES   Ruff rule codes to apply (default: ALL)
  --ignore RULES   Ruff rule codes to ignore
  --line-length N  Line length (default: from config or 88)
  --python VER     Target Python version (e.g. 3.11)
  --no-ruff        Skip Ruff, use Black only
  --no-black       Skip Black, use Ruff format only
  --quiet          Suppress output except errors
  --json           Output results as JSON (for editor integrations)
```

#### `pyclean doctor`

Flutter Doctor-style environment check. Checks: Python, venv, pip, uv, Ruff, Ty, Bandit, Vulture, coverage.py, pytest, Git, pyclean config, workspace structure. Offers `--fix` flag to auto-install missing tools.

```
  ✔ Python 3.12.4 (/usr/local/bin/python3)
  ✔ Virtual environment (.venv)
  ✔ pip 24.0
  ✔ uv 0.4.0
  ✔ Ruff 0.6.1
  ✗ Ty not found
    → Fix: pip install ty
  ✔ Bandit 1.7.9
  ✔ coverage.py 7.6.0
  ✔ pytest 8.2.0
  ✔ Git 2.45.2
  ✔ pyproject.toml [tool.pyclean] section found
```

#### `pyclean health`

Project health scorecard. Aggregates results from multiple tools into a single health score (0–100) with per-category breakdowns.

```
  ┌─────────────────────────────────────────────────────┐
  │  PyClean Health Report — my_project                 │
  │  Overall Score: 82/100  ████████░░  Good            │
  ├─────────────────────────────────────────────────────┤
  │  Formatting       100/100  ████████████  Perfect    │
  │  Linting           88/100  ██████████░░  Good       │
  │  Type Safety       71/100  ████████░░░░  Fair       │
  │  Security          95/100  ███████████░  Excellent  │
  │  Coverage          62/100  ███████░░░░░  Needs Work │
  │  Dead Code         90/100  ██████████░░  Good       │
  │  Dependencies      75/100  █████████░░░  Fair       │
  └─────────────────────────────────────────────────────┘
```

#### `pyclean report [OPTIONS]`

Generates a comprehensive project quality report.

```
Options:
  --format FORMAT   Output format: terminal (default), markdown, html, json
  --output PATH     Write report to file (default: stdout)
  --open            Open HTML report in browser after generation
```

### Terminal Output Style

All commands use Rich for output. Key patterns:

- **Progress operations**: `rich.progress.Progress` with spinners and time elapsed
- **Tables**: `rich.table.Table` with VS Code-inspired dark theme colors
- **Errors**: Red panel with emoji ❌ and clear remediation steps
- **Success**: Green panel with ✅ and summary stats
- **Warnings**: Yellow panel with ⚠️
- **Doctor checks**: Tree view with ✔/✗ indicators
- **Reports**: Rich panels with nested tables

---

## 7. VS Code Extension UI Design

### Architecture: Thin Shell

The extension contains **zero business logic**. Every operation calls the Core Engine:

```typescript
// Extension calls engine like this:
const result = await engineClient.run('clean', {
  path: document.uri.fsPath,
  options: { check: true, json: true }
});
// Result is a typed JSON response parsed from Core Engine stdout
```

### UI Components

#### Activity Bar & Sidebar

A new, full-featured sidebar replacing the current minimal implementation:

```
PyClean                                    [↺] [⚙]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

PROJECT HEALTH                        82/100 ██░
  Formatting   ████████████  100
  Linting      ██████████░░   88
  Security     ████████████   95
  Coverage     ███████░░░░░   62

QUICK ACTIONS
  [⚡ Clean File]    [🔍 Lint File]
  [🛡 Security]      [💀 Dead Code]
  [🔬 Health Score]  [📊 Report]

ANALYSIS
  [🩺 Doctor]        [📦 Deps]

TESTING
  [▶ Run Tests]      [📈 Coverage]

CHANGES (3 pending)
  ▶ review_block_1.py   +3 / -2
  ▶ utils.py            +1 / -0
  ▶ models.py           +5 / -4
```

#### Status Bar

Shows real-time health score for the active Python file:

```
[ ⚡ PyClean  82/100 ]    (clickable → open dashboard)
```

#### Dashboard Webview (new)

Full project dashboard, opened via `PyClean: Open Dashboard` command or clicking the status bar:

- Overall health score with animated gauge
- Per-category scores with trend (vs. last run)
- Recent issues list (clickable → jump to line)
- Recent reports
- Quick action buttons
- Python environment info

#### Enhanced Interactive Review (signature feature)

Evolved from the current block-accept/reject system:

```
PYCLEAN: INTERACTIVE REVIEW                    File: utils.py

  [← Prev]  Change 2 of 7  [Next →]          [Undo] [Explain]

  ┌── BEFORE ──────────────────┬── AFTER ──────────────────┐
  │ def foo(x):                │ def process_item(item):   │
  │     print(x)              │     logger.info(item)      │
  │     return x * 2          │     return item * 2        │
  └────────────────────────────┴───────────────────────────┘

  Ruff: PIE807 — Use `logger.info` instead of `print`         ℹ
  Safety: Safe. Reversible.                                    ✔

  [✓ Accept]  [✕ Reject]  [✓✓ Accept All]  [✕✕ Reject All]
  [📋 Copy Patch]  [📤 Export Patch]  [📖 Rule Docs]
```

New features vs. current:
- Previous/Next navigation between changes
- Undo last accept/reject
- Explain button (AI-ready hook, no-op in v0.3)
- Rule documentation link
- Safety indicator (Safe / Caution / Manual review)
- Copy/Export patch
- Keyboard shortcuts (→/←, A/R, U for undo)

#### Code Actions (Quick Fixes)

Inline lightbulb actions in the editor:
- "Fix with PyClean (Ruff)"
- "Fix all auto-fixable issues in file"
- "Ignore this rule (add # noqa)"
- "Show rule documentation"

#### Hover Provider

Hovering over a Ruff diagnostic shows:
- Rule code and description
- Severity
- Fix available indicator
- Link to rule documentation

---

## 8. UI Mockups (ASCII)

### Sidebar (Activity Bar Panel)

```
┌─────────────────────────────────────────┐
│ PYCLEAN                     [↺] [⚙️]    │
├─────────────────────────────────────────┤
│                                         │
│  PROJECT HEALTH              82 / 100   │
│  ████████████████░░░░░░░░░░             │
│                                         │
│  Formatting    ████████████  100        │
│  Linting       ██████████░░   88  ▲+3   │
│  Security      ████████████   95        │
│  Coverage      ███████░░░░░   62  ▼-4   │
│  Dead Code     ██████████░░   90        │
│                                         │
├─────────────────────────────────────────┤
│  QUICK ACTIONS                          │
│  [⚡ Clean]     [🔍 Lint]              │
│  [🛡 Security]  [💀 Dead Code]         │
│  [🩺 Doctor]    [📊 Full Report]       │
├─────────────────────────────────────────┤
│  TESTING                                │
│  [▶ Run Tests]  [📈 Coverage]          │
├─────────────────────────────────────────┤
│  PENDING REVIEW  (3)          [Review]  │
│  › utils.py         +3 / -2            │
│  › models.py        +5 / -4            │
│  › api.py           +1 / -0            │
└─────────────────────────────────────────┘
```

### Doctor Output (Terminal)

```
╭──────────────────────────────────────────╮
│  PyClean Doctor  ·  Environment Report   │
╰──────────────────────────────────────────╯

  Runtime
  ✅  Python          3.12.4   /usr/local/bin/python3
  ✅  Virtual Env     .venv    (active)
  ✅  pip             24.0

  Package Managers
  ✅  uv              0.4.0
  ⚠️  pip-audit       not found
      → pip install pip-audit

  Quality Tools
  ✅  Ruff            0.6.1
  ❌  Ty              not found
      → pip install ty
  ✅  Bandit          1.7.9
  ✅  Vulture         2.11
  ✅  coverage.py     7.6.0
  ✅  pytest          8.2.0

  Project
  ✅  Git             2.45.2   (main branch, clean)
  ✅  pyproject.toml  [tool.pyclean] section found
  ✅  Workspace       /Users/manish/my_project

  Summary: 1 error, 1 warning
  Run `pyclean doctor --fix` to auto-install missing tools.
```

### Health Score (Terminal)

```
╭──────────────────────────────────────────────────────────────╮
│  PyClean Health  ·  my_project                               │
╰──────────────────────────────────────────────────────────────╯

  Overall Score
  ┌──────────────────────────────────────────────────────────┐
  │  82 / 100    ██████████████████████░░░░░   Good  🟢      │
  └──────────────────────────────────────────────────────────┘

  Category Breakdown
  ┌─────────────────┬───────┬──────────────────────┬────────┐
  │ Category        │ Score │ Progress             │ Trend  │
  ├─────────────────┼───────┼──────────────────────┼────────┤
  │ Formatting      │  100  │ ████████████████████ │ —      │
  │ Linting         │   88  │ █████████████████░░░ │ ▲ +3   │
  │ Type Safety     │   71  │ ██████████████░░░░░░ │ ▼ -2   │
  │ Security        │   95  │ ███████████████████░ │ —      │
  │ Test Coverage   │   62  │ ████████████░░░░░░░░ │ ▼ -4   │
  │ Dead Code       │   90  │ ██████████████████░░ │ ▲ +5   │
  │ Dependencies    │   75  │ ███████████████░░░░░ │ —      │
  │ Complexity      │   84  │ ████████████████░░░░ │ —      │
  └─────────────────┴───────┴──────────────────────┴────────┘

  Top Recommendations
  ① Increase test coverage (currently 62%) → pyclean coverage
  ② Fix 4 type errors → pyclean lint --select TY
  ③ Review 2 security warnings → pyclean security
```

---

## 9. Integration Strategy

### Tool Integration Approach

Each external tool is wrapped by a dedicated integration module in `pyclean/integrations/`. All integrations share a common abstract interface:

```python
class ToolIntegration(ABC):
    @abstractmethod
    async def is_available(self) -> bool: ...

    @abstractmethod
    async def run(self, target: Path, options: ToolOptions) -> ToolResult: ...

    @abstractmethod
    def version(self) -> str | None: ...
```

This ensures every tool can be mocked in tests and swapped without changing callers.

### Tool Priority & Fallback Strategy

| Function | Primary | Fallback | Notes |
|---|---|---|---|
| Format | Ruff format | Black | Ruff is 10-100x faster |
| Lint | Ruff check | — | Ruff replaces flake8/pylint |
| Type check | Ty | mypy (future) | Ty still maturing |
| Security | Bandit | — | Required, not optional |
| Dead code | Vulture | — | |
| Modernize | pyupgrade + Ruff UP | — | |
| Coverage | coverage.py | — | |
| Tests | pytest | — | |
| Packages | uv | pip | uv much faster |

### VS Code ↔ Engine Protocol

Extension calls engine via subprocess with `--json` flag. All engine output with `--json` is a single JSON object on stdout:

```json
{
  "version": "0.3.0",
  "command": "clean",
  "status": "success",
  "target": "/path/to/file.py",
  "diagnostics": [
    {
      "rule": "E501",
      "severity": "warning",
      "message": "Line too long (92 > 88 characters)",
      "line": 42,
      "col": 88,
      "fixable": true,
      "patch": "..."
    }
  ],
  "stats": {
    "files_checked": 1,
    "issues_found": 3,
    "issues_fixed": 2,
    "duration_ms": 142
  }
}
```

---

## 10. Plugin Architecture

### Design Goals

- Plugins extend PyClean without modifying core
- Plugins are installed as Python packages (`pyclean-plugin-*`)
- Plugin API is stable from v0.3 onward
- The VS Code extension auto-discovers registered plugins

### Plugin Interface (v0.3 Foundation)

```python
from pyclean.plugins.base import PyCleanPlugin, PluginResult

class MyPlugin(PyCleanPlugin):
    name = "my-tool"
    version = "1.0.0"
    description = "Adds MyTool analysis to PyClean"

    def commands(self) -> list[CliCommand]:
        """Register new CLI commands."""
        return [CliCommand(name="mytool", fn=self.run_mytool)]

    async def analyze(self, target: Path, config: dict) -> PluginResult:
        """Run analysis and return structured results."""
        ...

    def health_contribution(self) -> HealthMetric | None:
        """Optional: contribute to the health score."""
        return HealthMetric(name="MyTool Score", weight=0.05, score=...)
```

### Plugin Discovery

PyClean uses Python's `importlib.metadata` entry points:

```toml
# In plugin's pyproject.toml
[project.entry-points."pyclean.plugins"]
my-plugin = "pyclean_my_plugin:MyPlugin"
```

### Built-in vs. Plugin Tools

The v0.3 architecture ships with Ruff, Black, Bandit, Vulture, coverage.py, pytest, and uv as **built-in integrations**. Future tools (e.g., mypy, prospector, pylint) can be added as plugins without modifying core.

---

## 11. Testing Strategy

### Test Pyramid

```
                    ┌─────────┐
                    │   E2E   │  ← 5%  (full install, real tools)
                  ┌─┴─────────┴─┐
                  │ Integration │  ← 25% (engine + tools, real subprocess)
                ┌─┴─────────────┴─┐
                │   Unit Tests    │  ← 70% (mocked deps, fast)
                └─────────────────┘
```

### Core Engine Tests

**Unit tests** (`tests/unit/`):
- Config loading and validation
- Model serialization/deserialization
- Each engine module with mocked tool integrations
- Plugin discovery and loading
- Report generation
- Safe subprocess runner

**Integration tests** (`tests/integration/`):
- Actual Ruff execution on fixture files
- Actual Black execution on fixture files
- Actual Bandit execution on fixture files
- Configuration file loading from real pyproject.toml
- Doctor checks against real environment

**CLI tests** (`tests/cli/`):
- Every command with `click.testing.CliRunner`
- Exit codes and output for all scenarios
- JSON output format correctness
- Error handling and messaging

### VS Code Extension Tests

- `@vscode/test-electron` for extension activation
- Webview rendering tests
- Command registration tests
- Engine client protocol tests (mocked engine)

### Fixtures

Maintained in `tests/fixtures/`:
- `clean.py` — well-formatted, no issues
- `dirty.py` — needs formatting, lint issues
- `security_issues.py` — known Bandit findings
- `dead_code.py` — unused functions, Vulture findings
- `old_syntax.py` — Python 2 patterns, pyupgrade candidates

### Coverage Target

- Core Engine: **90%+ line coverage**
- CLI commands: **85%+ line coverage**
- VS Code Extension: **70%+ (limited by VS Code API mocking)**

### CI Gates

No merge to main unless:
- All tests pass on Python 3.10, 3.11, 3.12, 3.13
- All tests pass on Windows, macOS, Linux (GitHub Actions matrix)
- Coverage does not drop below targets
- Ruff check passes on all source files
- Ty check passes on core engine

---

## 12. CI/CD Pipeline

### GitHub Actions Workflows

#### `ci.yml` — Triggered on every PR

```yaml
Strategy:
  matrix:
    os: [ubuntu-latest, windows-latest, macos-latest]
    python: ['3.10', '3.11', '3.12', '3.13']

Steps:
  1. Checkout
  2. Setup Python (matrix version)
  3. Install uv
  4. Install pyclean[dev] with uv
  5. Run pyclean check on source (dogfooding)
  6. Run pytest with coverage
  7. Upload coverage to Codecov
  8. Build VS Code extension (npm install, tsc)
  9. Run extension tests
  10. Check no uncommitted changes (clean build)
```

#### `release.yml` — Triggered on `v*.*.*` tag

```yaml
Steps:
  1. Checkout
  2. Run full CI matrix (must pass)
  3. Build Python wheel
  4. Publish to PyPI via trusted publisher
  5. Build VS Code .vsix
  6. Publish to VS Code Marketplace
  7. Publish to Open VSX Registry
  8. Create GitHub Release with changelog
  9. Upload .vsix as release asset
```

#### `nightly.yml` — Runs at 02:00 UTC daily

```yaml
Steps:
  1. Full CI matrix
  2. Integration tests with latest tool versions
  3. Performance benchmarks (track regressions)
  4. Notify on failure via GitHub issue
```

### Dogfooding

The CI pipeline runs `pyclean clean --check` on the pyclean source code itself. If the source doesn't pass its own checks, CI fails. This is enforced from v0.3 onward.

---

## 13. Migration Strategy (v0.2.3 → v0.3.0)

### Principles

1. **Existing users must not notice breakage.** The extension must continue to work even if the Python package is not installed.
2. **Graceful degradation.** If `pyclean` CLI is not found, the extension falls back to direct Black/Ruff subprocess calls (current behavior).
3. **No breaking config changes.** All existing `pyclean.*` VS Code settings remain valid.
4. **Migration is opt-in.** Users are notified about the new Python package and invited to install it, but it is not required for basic formatting.

### Compatibility Layer (v0.3.0 only)

```typescript
// extension/src/engine/client.ts
async function getEngineMode(): Promise<'native' | 'legacy'> {
  const cliAvailable = await checkCliAvailable();
  return cliAvailable ? 'native' : 'legacy';
}
```

In `'legacy'` mode, the extension uses the existing `pythonTools.ts` subprocess approach. In `'native'` mode, it calls the Core Engine via `pyclean --json`.

The legacy mode is removed in v0.5.0 once adoption of the Python package is sufficient.

### Git Workflow

1. Current code (v0.2.3) is committed and tagged on `main`
2. All development happens on `develop/v0.3.0`
3. Feature branches branch from and merge back to `develop/v0.3.0`
4. `develop/v0.3.0` merges to `main` only when stable and all tests pass

---

## 14. Release Strategy

### Versioning

PyClean follows **Semantic Versioning** (semver). The Python package and VS Code extension share the same version number. A single git tag publishes both.

### Release Channels

| Channel | Audience | Cadence |
|---|---|---|
| `stable` | All users | Major milestones (see roadmap) |
| `pre-release` | Early adopters | Monthly or per-feature |
| `nightly` | Contributors | Automatic on main merge |

### Coordinated Publishing

One git tag `v0.3.0` triggers:
1. `pyclean` to PyPI
2. `pyclean` to VS Code Marketplace
3. `pyclean` to Open VSX Registry
4. GitHub Release with auto-generated changelog

### CHANGELOG format

Follows [Keep a Changelog](https://keepachangelog.com/) format. Sections: Added, Changed, Deprecated, Removed, Fixed, Security.

---

## 15. Risk Analysis

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Ruff API changes break integration | Medium | High | Pin minimum Ruff version; integration tests against multiple versions |
| Ty still immature / API unstable | High | Medium | Treat as optional; graceful fallback if Ty not available |
| Black deprecation | Low | Medium | Ruff format is the primary; Black already optional |
| Windows path/subprocess issues | Medium | High | CI matrix includes Windows; careful path handling with `pathlib` |
| User base migration resistance | Medium | Medium | Legacy mode ensures zero forced migration |
| Python 3.10 deprecation of syntax | Low | Low | Test matrix includes 3.10 explicitly |
| VS Code API breaking changes | Low | High | Pin to ^1.90.0; monitor deprecation notices |
| Plugin API stability | Medium | Medium | Mark plugin API as `@experimental` until v1.0 |
| Performance on large repos | Medium | High | Incremental analysis; parallelize; cache results |
| Extension size regression | Low | Medium | `.vscodeignore` review; no bundled Python deps in extension |

---

## 16. Development Milestones

### v0.3.0 — Architecture Foundation (Target: ~8 weeks)

**Goal:** Core Engine exists, CLI foundation works, extension uses compatibility layer, full CI in place.

**Deliverables:**
- [ ] Monorepo structure established (packages/core, packages/vscode-extension)
- [ ] Python package `pyclean` on PyPI (pre-release)
- [ ] `pyclean clean`, `pyclean lint`, `pyclean fix` working
- [ ] `pyclean doctor` working (Flutter Doctor style)
- [ ] `pyclean init` working
- [ ] Rich terminal output for all commands
- [ ] JSON output mode (`--json`) for all commands
- [ ] VS Code extension compatibility layer (native + legacy mode)
- [ ] Updated sidebar with health score and quick actions
- [ ] Full test suite: unit + integration + CLI
- [ ] GitHub Actions CI (3 OS × 4 Python versions)
- [ ] Automated publishing pipeline
- [ ] `pyclean` dogfoods itself in CI

**Not in scope:** Dashboard webview, full review UI overhaul, Doctor --fix, security/dead code commands.

### v0.4.0 — Core Quality Commands (~4 weeks after v0.3)

- Enhanced `clean`, `fix`, `lint` with full options
- Enhanced Interactive Review (navigation, undo, explain hook, keyboard shortcuts)
- `pyclean modernize` (pyupgrade + Ruff UP rules)
- `pyclean doctor --fix` (auto-install missing tools)

### v0.5.0 — Health & Dashboard (~4 weeks after v0.4)

- `pyclean health` with full scoring
- `pyclean deps` (uv/pip dependency analysis)
- VS Code Dashboard Webview
- Legacy compatibility layer removed
- Updated README with GIFs and screenshots

### v0.6.0 — Advanced Analysis (~6 weeks after v0.5)

- `pyclean security` (Bandit)
- `pyclean deadcode` (Vulture)
- `pyclean coverage` (coverage.py + pytest)
- `pyclean test` (pytest integration)
- `pyclean benchmark` and `pyclean profile`

### v0.7.0 — Reports & CI Integration (~4 weeks after v0.6)

- `pyclean report --format markdown/html/json`
- GitHub Actions integration guide
- Pre-commit hook support
- Documentation website (MkDocs)

### v1.0.0 — Production Release (~8 weeks after v0.7)

- All features stable and tested
- Plugin SDK stable and documented
- Polished Dashboard and Review UI
- Full documentation website live at pyclean.dev
- Marketplace polish (screenshots, demo GIFs, ratings)
- Open VSX Registry support
- Stable public Python API
- Excellent test coverage (90%+ core, 85%+ CLI)

---

## Approval Checklist

Before implementation begins, please confirm:

- [ ] Architecture document reviewed and approved
- [ ] Folder structure approved
- [ ] CLI command names approved (or propose alternatives)
- [ ] Technology choices approved (Typer, Rich, Pydantic, Ruff format)
- [ ] Compatibility layer approach approved
- [ ] v0.3.0 scope approved
- [ ] Git workflow approved (`develop/v0.3.0` branch strategy)

---

*Document authored by Claude (Staff Engineer mode) — PyClean 2.0 Design Phase*
*Date: 2026-06-17*
