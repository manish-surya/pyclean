"""
DepsEngine — analyse project dependencies.

Parses pyproject.toml / requirements.txt for declared packages,
checks pip for outdated versions, and detects unused imports via Ruff.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict


DependencyStatus = Literal["up-to-date", "outdated", "unknown", "unpinned"]


class Dependency(BaseModel):
    """A single declared dependency."""

    model_config = ConfigDict(populate_by_name=True)

    name: str
    declared_version: str | None = None   # e.g. ">=2.7.0"
    installed_version: str | None = None  # e.g. "2.9.0"
    latest_version: str | None = None     # from PyPI
    status: DependencyStatus = "unknown"
    is_dev: bool = False

    @property
    def display_name(self) -> str:
        v = self.installed_version or self.declared_version or ""
        return f"{self.name} {v}".strip()

    @property
    def needs_upgrade(self) -> bool:
        return self.status == "outdated"


class DepsReport(BaseModel):
    """Dependency analysis results."""

    model_config = ConfigDict(populate_by_name=True)

    dependencies: list[Dependency] = []
    unused_imports: list[str] = []   # module names unused in any file
    project_root: Path = Path(".")
    source: str = "unknown"          # "pyproject.toml" | "requirements.txt" | "none"

    @property
    def outdated(self) -> list[Dependency]:
        return [d for d in self.dependencies if d.status == "outdated"]

    @property
    def up_to_date(self) -> list[Dependency]:
        return [d for d in self.dependencies if d.status == "up-to-date"]

    @property
    def unknown(self) -> list[Dependency]:
        return [d for d in self.dependencies if d.status == "unknown"]

    @property
    def summary(self) -> str:
        total = len(self.dependencies)
        outdated = len(self.outdated)
        if not total:
            return "No dependencies found"
        return (
            f"{total} dep(s): {len(self.up_to_date)} up-to-date, "
            f"{outdated} outdated, {len(self.unknown)} unknown"
        )


class DepsEngine:
    """Parse and analyse project dependencies."""

    def __init__(self) -> None:
        from pyclean.utils.subprocess import SafeRunner
        self._runner = SafeRunner()

    def run(self, root: Path) -> DepsReport:
        """Full dependency analysis for the project at *root*."""
        deps, source = self._parse_deps(root)
        deps = self._enrich_with_pip(deps)
        unused = self._find_unused_imports(root)

        return DepsReport(
            dependencies=deps,
            unused_imports=unused,
            project_root=root,
            source=source,
        )

    # ── Parsing ──────────────────────────────────────────────────────────────

    def _parse_deps(self, root: Path) -> tuple[list[Dependency], str]:
        """Try pyproject.toml first, then requirements.txt."""
        pyproject = root / "pyproject.toml"
        if pyproject.exists():
            deps = self._parse_pyproject(pyproject)
            if deps:
                return deps, "pyproject.toml"

        req = root / "requirements.txt"
        if req.exists():
            return self._parse_requirements(req), "requirements.txt"

        return [], "none"

    def _parse_pyproject(self, path: Path) -> list[Dependency]:
        try:
            import tomllib  # type: ignore[import]
        except ImportError:
            try:
                import tomli as tomllib  # type: ignore[import]
            except ImportError:
                return []

        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return []

        deps: list[Dependency] = []
        project = data.get("project", {})

        # [project.dependencies]
        for spec in project.get("dependencies", []):
            name, ver = _parse_spec(spec)
            deps.append(Dependency(name=name, declared_version=ver, is_dev=False))

        # [project.optional-dependencies] (dev, test, etc.)
        for group, specs in project.get("optional-dependencies", {}).items():
            for spec in specs:
                name, ver = _parse_spec(spec)
                deps.append(Dependency(name=name, declared_version=ver, is_dev=True))

        return deps

    def _parse_requirements(self, path: Path) -> list[Dependency]:
        deps: list[Dependency] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("-"):
                continue
            name, ver = _parse_spec(line)
            deps.append(Dependency(name=name, declared_version=ver))
        return deps

    # ── Pip enrichment ───────────────────────────────────────────────────────

    def _enrich_with_pip(self, deps: list[Dependency]) -> list[Dependency]:
        """Use `pip list --outdated --format json` to get installed & latest."""
        from pyclean.utils.python_env import resolve_python

        python = resolve_python()

        # Get installed versions
        installed_result = self._runner.run(
            [python, "-m", "pip", "list", "--format", "json"]
        )
        installed: dict[str, str] = {}
        if installed_result.exit_code == 0:
            try:
                for pkg in json.loads(installed_result.stdout):
                    installed[pkg["name"].lower()] = pkg["version"]
            except Exception:
                pass

        # Get outdated
        outdated_result = self._runner.run(
            [python, "-m", "pip", "list", "--outdated", "--format", "json"]
        )
        outdated: dict[str, tuple[str, str]] = {}  # name → (current, latest)
        if outdated_result.exit_code == 0:
            try:
                for pkg in json.loads(outdated_result.stdout):
                    outdated[pkg["name"].lower()] = (pkg["version"], pkg["latest_version"])
            except Exception:
                pass

        # Enrich
        for dep in deps:
            key = dep.name.lower()
            dep.installed_version = installed.get(key)

            if key in outdated:
                current, latest = outdated[key]
                dep.installed_version = current
                dep.latest_version = latest
                dep.status = "outdated"
            elif dep.installed_version:
                dep.status = "up-to-date"
            else:
                dep.status = "unknown"

        return deps

    # ── Unused imports ───────────────────────────────────────────────────────

    def _find_unused_imports(self, root: Path) -> list[str]:
        """Run Ruff F401 to find unused imports."""
        from pyclean.utils.python_env import resolve_python
        from pyclean.utils.subprocess import SafeRunner

        python = resolve_python()
        runner = SafeRunner()
        result = runner.run([
            python, "-m", "ruff", "check",
            "--select", "F401",
            "--output-format", "json",
            "--no-cache",
            str(root),
        ])
        if result.exit_code not in (0, 1):
            return []
        try:
            raw = json.loads(result.stdout or "[]")
            # Extract module names from messages like "... imported but unused"
            unused = set()
            for item in raw:
                msg = item.get("message", "")
                m = re.match(r"`([^`]+)` imported but unused", msg)
                if m:
                    # top-level module
                    unused.add(m.group(1).split(".")[0])
            return sorted(unused)
        except Exception:
            return []


# ── Helpers ──────────────────────────────────────────────────────────────────

def _parse_spec(spec: str) -> tuple[str, str | None]:
    """Parse 'package>=1.0.0' → ('package', '>=1.0.0')."""
    spec = spec.strip()
    # Remove environment markers
    spec = spec.split(";")[0].strip()
    # Split on version specifiers
    m = re.match(r"^([A-Za-z0-9_\-\.]+)\s*([><=!~].+)?$", spec)
    if m:
        return m.group(1), (m.group(2) or "").strip() or None
    return spec, None
