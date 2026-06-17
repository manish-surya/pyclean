# Contributing to PyClean

Thank you for your interest in contributing to PyClean! Whether you're fixing a bug, improving documentation, writing tests, or building a new feature — you're helping build a tool that Python developers use every day.

This guide is intentionally short. We respect your time.

---

## Quick Start

```bash
# 1. Fork and clone
git clone https://github.com/<your-username>/pyclean.git
cd pyclean

# 2. Create a branch
git checkout -b feat/my-improvement
# or: fix/the-bug-description, docs/update-readme

# 3. Make your changes

# 4. Run tests (once the test suite is in place — v0.3.0+)
pytest

# 5. Commit with a clear message
git commit -m "feat: add pyclean health command"

# 6. Push and open a Pull Request
git push origin feat/my-improvement
```

---

## What Can I Contribute?

### Great first contributions

- Fix a typo or clarify documentation
- Add a test for an existing feature
- Report a bug with a clear reproduction case
- Suggest an improvement in [Discussions](https://github.com/manish-surya/pyclean/discussions)

Look for issues labeled [`good first issue`](https://github.com/manish-surya/pyclean/labels/good%20first%20issue) or [`help wanted`](https://github.com/manish-surya/pyclean/labels/help%20wanted).

### Bigger contributions

For larger features or architectural changes, **open a Discussion or Issue first** to align before investing significant time. This avoids duplicated effort and keeps the project coherent.

---

## Development Setup

### VS Code Extension

Requirements: Node.js 20+, npm

```bash
cd packages/vscode-extension   # once monorepo is set up (v0.3.0+)
npm install
npm run compile
# Press F5 in VS Code to launch Extension Development Host
```

### Python Package (v0.3.0+)

Requirements: Python 3.10+, uv (recommended)

```bash
cd packages/core
uv sync --dev
uv run pytest
```

For the current v0.2.x codebase (extension only):

```bash
npm install
npm run compile
# Launch via .vscode/launch.json
```

---

## Code Style

### TypeScript (Extension)

- ESLint config is in `.eslintrc.json`
- Run `npm run lint` before committing
- Prefer explicit types over `any`
- Keep functions small and well-named

### Python (Core Engine — v0.3.0+)

- Formatted with Ruff format (dogfooding!)
- Linted with Ruff
- Type hints required for all public functions
- Docstrings for public APIs

The CI pipeline runs `pyclean clean --check` on the source. Your code must pass before merging.

---

## Commit Messages

We follow [Conventional Commits](https://www.conventionalcommits.org/):

```
type(scope): short description

Optional longer body.
```

**Types:** `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `chore`, `ci`

Examples:

```
feat(cli): add pyclean doctor command
fix(extension): handle missing python interpreter gracefully
docs: clarify installation instructions
test(engine): add unit tests for formatter module
```

---

## Pull Request Process

1. **One PR per concern.** Small, focused PRs are reviewed faster.
2. **Fill out the PR template** — describe the change and how to test it.
3. **Tests required** for bug fixes and new features.
4. **CI must pass** — the PR cannot be merged with failing tests.
5. **Keep the diff clean** — avoid unrelated formatting changes.
6. A maintainer will review within a few days. We will suggest changes or approve.

---

## Issue Reporting

Use the [issue templates](https://github.com/manish-surya/pyclean/issues/new/choose):

- **Bug report** — include PyClean version, OS, Python version, and reproduction steps.
- **Feature request** — describe the problem you're solving, not just the solution.

If you're unsure whether something is a bug or a feature, open a [Discussion](https://github.com/manish-surya/pyclean/discussions) first.

---

## Community Standards

All contributors are expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md). We want PyClean to be a welcoming, respectful, and inclusive community.

---

## Questions?

- **GitHub Discussions** — [Q&A category](https://github.com/manish-surya/pyclean/discussions/categories/q-a) for anything
- **GitHub Issues** — for confirmed bugs only
- **Discord / Slack** — coming as the community grows

---

Thank you for contributing. Every improvement, however small, matters. 🐍⚡
