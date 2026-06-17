# 🐍 PyClean — The Python Code Quality Platform

<div align="center">

[![VS Code Marketplace](https://img.shields.io/visual-studio-marketplace/v/manish-surya-r.pyclean?label=VS%20Code&logo=visualstudiocode&color=0078d7)](https://marketplace.visualstudio.com/items?itemName=manish-surya-r.pyclean)
[![Installs](https://img.shields.io/visual-studio-marketplace/i/manish-surya-r.pyclean?color=0078d7)](https://marketplace.visualstudio.com/items?itemName=manish-surya-r.pyclean)
[![PyPI](https://img.shields.io/pypi/v/pyclean?logo=pypi&color=3776ab)](https://pypi.org/project/pyclean/)
[![Python](https://img.shields.io/pypi/pyversions/pyclean?logo=python)](https://pypi.org/project/pyclean/)
[![Tests](https://img.shields.io/github/actions/workflow/status/manish-surya/pyclean/test.yml?label=tests&logo=github)](https://github.com/manish-surya/pyclean/actions)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Open VSX](https://img.shields.io/open-vsx/v/manish-surya-r/pyclean?label=Open%20VSX)](https://open-vsx.org/extension/manish-surya-r/pyclean)

**Format. Lint. Analyse. Modernize. Report. All in one tool.**

[Installation](#installation) · [Quick Start](#quick-start) · [Commands](#commands) · [VS Code](#vs-code-extension) · [Plugins](#plugin-sdk) · [Docs](https://pyclean.dev)

</div>

---

## What is PyClean?

PyClean is not another formatter. It's not another linter. It's **the single place where Python developers improve, inspect, understand, modernize, and maintain their projects**.

Internally, PyClean orchestrates the best tools in the Python ecosystem — **Ruff, Bandit, Vulture, coverage.py, pytest, pyupgrade, uv** — into one seamless experience with a beautiful terminal UI and a graphical VS Code panel.

```
$ pyclean report

╭──────────────────────────── PyClean Report — myproject ────────────────────────────╮
│ ✅ PASSED   Score: 87/100                                                           │
╰─────────────────────────────────────────────────────────────────────────────────────╯

  Section        Status   Score     Summary                              Time
 ─────────────────────────────────────────────────────────────────────────────────────
  Health         ✅        87/100   Score: 87/100                        0.41s
  Security       ✅        —        No security issues found ✓           0.12s
  Dead Code      ✅        —        No dead code detected ✓              0.08s
  Test Coverage  ✅       91.2%     91.2% coverage                       1.34s
  Tests          ✅        —        42 passed in 1.34s                   1.34s
```

---

## Installation

### VS Code Extension

Search for **PyClean** in the VS Code Extensions panel, or install directly:

```bash
code --install-extension manish-surya-r.pyclean
```

### Python CLI

```bash
pip install pyclean
```

Or with [uv](https://github.com/astral-sh/uv):

```bash
uv tool install pyclean
```

### Requirements

- Python 3.10+
- [Ruff](https://github.com/astral-sh/ruff) (for clean, lint, fix, health)
- Optional: Bandit, Vulture, pytest, coverage.py, pyupgrade (auto-detected)

---

## Quick Start

```bash
# Check what's wrong
pyclean doctor

# Format and fix
pyclean clean

# Full project report
pyclean report

# Generate an HTML report for your CI artifacts
pyclean report --format html --output report.html

# Interactive review of changes before applying
pyclean review
```

---

## Commands

| Command | Description |
|---------|-------------|
| `pyclean clean` | Format and fix Python code (Ruff format + fix) |
| `pyclean lint` | Report lint issues without modifying code |
| `pyclean fix` | Auto-fix lint issues in place |
| `pyclean modernize` | Upgrade Python syntax to a target version (pyupgrade) |
| `pyclean review` | Interactively review changes before applying |
| `pyclean health` | Project health dashboard with weighted score (0–100) |
| `pyclean security` | Scan for vulnerabilities via Bandit |
| `pyclean deadcode` | Detect dead code via Vulture |
| `pyclean coverage` | Measure test coverage via coverage.py |
| `pyclean test` | Run tests via pytest with Rich summary |
| `pyclean benchmark` | Micro-benchmark Python code via timeit |
| `pyclean profile` | Profile a Python script via cProfile |
| `pyclean deps` | Analyse dependencies — versions, outdated, unused |
| `pyclean report` | Comprehensive quality report (terminal/Markdown/HTML/JSON) |
| `pyclean doctor` | Check your Python environment (Flutter-style) |
| `pyclean init` | Initialise PyClean config in the current project |

### Global Flags

Every command supports:
- `--json` — Machine-readable JSON output (for editor integration)
- `--quiet` / `-q` — Minimal output for CI pipelines
- `--help` — Full documentation

---

## VS Code Extension

The PyClean VS Code extension turns your editor into a graphical quality control centre.

### Features

- **Activity Bar panel** — one-click access to all commands
- **Project Dashboard** — animated health score ring, category breakdown, recommendations
- **Status Bar** — live health score with colour coding
- **Quick Fixes** — in-editor fix suggestions via code actions
- **Diagnostics** — Ruff issues surfaced directly in the Problems panel
- **Interactive Review** — diff-based change review with Accept/Reject/Explain
- **Auto-refresh** — dashboard refreshes on Python file save

### Requirements

- VS Code 1.85+
- Python extension
- `pyclean` installed in your project's Python environment

---

## Health Scoring

`pyclean health` runs 5 concurrent checks and produces a weighted score:

| Category | Weight | Tool | What it measures |
|----------|--------|------|-----------------|
| Linting | 35% | Ruff | Issue density per 100 lines |
| Formatting | 20% | Ruff | Format compliance |
| Type Safety | 20% | ty / annotation heuristic | Annotation coverage |
| Security | 15% | Bandit | Severity-weighted issue count |
| Dead Code | 10% | Ruff F4xx | Unused imports density |

Missing tools return a neutral score (50) rather than failing, so the score is always meaningful.

---

## Interactive Review

PyClean's signature feature. Instead of blindly applying changes, review every diff:

```
╭─── Change 1 / 12 ──────────────────────────── Safety: Safe ───────────────────────╮
│  Rule: E501 · Line too long (92 > 88)                                               │
│  File: src/myapp/views.py:47                                                        │
│                                                                                     │
│  - return render(request, "template.html", {"user": request.user, "data": data})   │
│  + return render(                                                                   │
│  +     request, "template.html", {"user": request.user, "data": data}              │
│  + )                                                                                │
╰─────────────────────────────────────────────────────────────────────────────────────╯
  [a] Accept  [r] Reject  [A] Accept All  [R] Reject All  [e] Explain  [?] Help
```

---

## Report Formats

`pyclean report` outputs in four formats:

```bash
pyclean report                              # Rich terminal output
pyclean report --format markdown -o r.md   # Markdown document
pyclean report --format html -o r.html     # Self-contained HTML
pyclean report --format json               # Structured JSON for CI
```

Section filtering:
```bash
pyclean report --include security,deadcode
pyclean report --exclude testing
pyclean report --coverage-threshold 80
```

---

## CI Integration

Add PyClean to your CI pipeline:

```yaml
# GitHub Actions
- name: PyClean Quality Check
  run: |
    pip install pyclean
    pyclean report --format json --output pyclean-report.json
    pyclean report --format html --output pyclean-report.html

- name: Upload Report
  uses: actions/upload-artifact@v4
  with:
    name: pyclean-report
    path: pyclean-report.html
```

Exit codes:
- `0` — All checks passed
- `1` — One or more checks failed

---

## Configuration

PyClean reads from `pyproject.toml`:

```toml
[tool.pyclean]
target_python = "3.12"
timeout_ms = 30000
exclude = ["build/", "dist/", ".venv/"]

[tool.pyclean.security]
min_severity = "MEDIUM"
min_confidence = "MEDIUM"
skip = ["B101"]

[tool.pyclean.coverage]
threshold = 80.0
source = "src"

[tool.pyclean.health]
weights = { linting = 0.35, formatting = 0.20, type_safety = 0.20, security = 0.15, dead_code = 0.10 }
```

---

## Plugin SDK

PyClean is extensible. Build your own plugin:

```python
from pathlib import Path
from pyclean.plugin import PyCleanPlugin, PluginMetadata, HookResult

class SlackNotifierPlugin(PyCleanPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="pyclean-slack",
            version="1.0.0",
            description="Send PyClean reports to Slack",
        )

    def on_after_report(self, root, config, result) -> HookResult:
        webhook = config.get("webhook_url", "")
        # post result to Slack...
        return HookResult.ok("Report sent to Slack ✓")
```

Register via entry point in `pyproject.toml`:

```toml
[project.entry-points."pyclean.plugins"]
pyclean-slack = "my_plugin.plugin:SlackNotifierPlugin"
```

---

## Architecture

```
pyclean/
├── packages/
│   ├── core/                    # Python package (PyPI)
│   │   └── pyclean/
│   │       ├── cli/             # Typer CLI + Rich terminal
│   │       ├── engine/          # Business logic per feature
│   │       ├── integrations/    # External tool wrappers
│   │       ├── models/          # Pydantic data models
│   │       ├── formatters/      # Report output formatters
│   │       ├── plugin/          # Plugin SDK
│   │       ├── config.py        # Configuration
│   │       └── utils/           # Shared utilities
│   └── vscode-extension/        # VS Code extension (TypeScript)
└── .github/
    └── workflows/               # CI/CD (test, lint, publish)
```

**Design principles:**
- The VS Code extension contains **no business logic** — it delegates to the Core Engine
- The Core Engine is **frontend-agnostic** — usable from CLI, VS Code, JetBrains, MCP, Web UI
- All tools are **optional** — PyClean degrades gracefully when tools are unavailable
- All commands support **`--json`** for machine-readable output

---

## Roadmap

- [x] v0.3.0 — Architecture, Core Engine, CLI foundation, Rich terminal
- [x] v0.4.0 — Clean, Fix, Lint, Modernize, Interactive Review
- [x] v0.5.0 — Health Dashboard, Dependencies, VS Code Dashboard
- [x] v0.6.0 — Security, Dead Code, Coverage, Testing, Benchmark, Profile
- [x] v0.7.0 — Reports (Markdown, HTML, JSON, Terminal)
- [x] **v1.0.0 — Production Release, Plugin SDK, Stable API, CI/CD**
- [ ] v1.1.0 — MCP Server for AI agent integration
- [ ] v1.2.0 — JetBrains plugin
- [ ] v1.3.0 — AI-powered explain & suggest (opt-in)
- [ ] v2.0.0 — Web UI dashboard

---

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) first.

```bash
git clone https://github.com/manish-surya/pyclean
cd pyclean/packages/core
pip install -e ".[dev]"
python -m pytest --no-cov -q
```

**Branch strategy:** `main` is stable releases only. All development happens on `develop/vX.Y.Z` branches. Never commit directly to `main`.

---

## License

MIT © [Manish](https://github.com/manish-surya)

---

<div align="center">
Built with ❤️ for the Python community.<br>
<a href="https://marketplace.visualstudio.com/items?itemName=manish-surya-r.pyclean">VS Code Marketplace</a> ·
<a href="https://pypi.org/project/pyclean/">PyPI</a> ·
<a href="https://pyclean.dev">Documentation</a>
</div>
