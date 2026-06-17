"""
HealthEngine — compute a weighted project health score.

Runs format, lint, type, security, and dead-code checks in parallel
(where tools are available) and returns a structured HealthReport.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from pyclean.config.schema import PyCleanConfig
from pyclean.engine.analyzer import AnalyzerEngine
from pyclean.engine.formatter import FormatterEngine
from pyclean.models.health import CategoryScore, HealthReport
from pyclean.utils.python_env import resolve_python
from pyclean.utils.subprocess import SafeRunner


# Category weights — must sum to 1.0
CATEGORY_WEIGHTS: dict[str, float] = {
    "formatting": 0.20,
    "linting": 0.35,
    "type_safety": 0.20,
    "security": 0.15,
    "dead_code": 0.10,
}

CATEGORY_LABELS: dict[str, str] = {
    "formatting": "Formatting",
    "linting": "Linting",
    "type_safety": "Type Safety",
    "security": "Security",
    "dead_code": "Dead Code",
}


class HealthEngine:
    """
    Compute a HealthReport for a Python project.

    Each category is scored 0–100. Missing tools contribute a neutral 50
    rather than failing the whole report.
    """

    def __init__(self, config: PyCleanConfig | None = None) -> None:
        self.config = config or PyCleanConfig()
        self._runner = SafeRunner(timeout_ms=self.config.timeout_ms)
        self._formatter = FormatterEngine(self.config, self._runner)
        self._analyzer = AnalyzerEngine(self.config, self._runner)

    def run(self, root: Path) -> HealthReport:
        """
        Score all categories for the project at *root*.

        Runs checks concurrently where possible.
        """
        from pyclean.utils.fs import collect_python_files

        files = collect_python_files(root, self.config.exclude)
        python = resolve_python()

        if not files:
            # Empty project — all scores neutral
            scores = {
                k: CategoryScore(
                    name=CATEGORY_LABELS[k],
                    score=100,
                    issues=0,
                    total=0,
                    weight=w,
                )
                for k, w in CATEGORY_WEIGHTS.items()
            }
            return HealthReport(
                categories=list(scores.values()),
                project_root=root,
                files_scanned=0,
                duration_ms=0,
            )

        t0 = time.monotonic()

        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = {
                pool.submit(self._score_formatting, files): "formatting",
                pool.submit(self._score_linting, files): "linting",
                pool.submit(self._score_type_safety, python, files): "type_safety",
                pool.submit(self._score_security, python, files): "security",
                pool.submit(self._score_dead_code, python, files): "dead_code",
            }

            raw: dict[str, dict] = {}
            for future in as_completed(futures):
                key = futures[future]
                try:
                    raw[key] = future.result()
                except Exception as exc:
                    raw[key] = {
                        "score": 50,
                        "issues": 0,
                        "total": len(files),
                        "details": f"Error: {exc}",
                    }

        duration_ms = round((time.monotonic() - t0) * 1000)

        categories = [
            CategoryScore(
                name=CATEGORY_LABELS[k],
                score=raw[k]["score"],
                issues=raw[k].get("issues", 0),
                total=raw[k].get("total", len(files)),
                weight=CATEGORY_WEIGHTS[k],
                details=raw[k].get("details", ""),
            )
            for k in CATEGORY_WEIGHTS
        ]

        return HealthReport(
            categories=categories,
            project_root=root,
            files_scanned=len(files),
            duration_ms=duration_ms,
        )

    # ── Scoring methods ──────────────────────────────────────────────────────

    def _score_formatting(self, files: list[Path]) -> dict:
        """Check how many files need formatting."""
        needs_format = 0
        for f in files:
            result = self._formatter.format_file(f, check_only=True)
            if result.status == "error":
                return {"score": 50, "issues": 0, "total": len(files), "details": "Formatter unavailable"}
            if result.diagnostics:
                needs_format += 1

        total = len(files)
        clean = total - needs_format
        score = round((clean / total) * 100) if total else 100
        return {
            "score": score,
            "issues": needs_format,
            "total": total,
            "details": f"{needs_format} file(s) need formatting" if needs_format else "All files formatted",
        }

    def _score_linting(self, files: list[Path]) -> dict:
        """Score based on lint issue density (issues per 100 lines)."""
        total_issues = 0
        total_lines = 0
        unavailable = False

        for f in files:
            try:
                lines = f.read_text(encoding="utf-8", errors="replace").count("\n") + 1
                total_lines += lines
            except OSError:
                continue

            result = self._analyzer.lint(f)
            if result.status == "error":
                unavailable = True
                break
            total_issues += result.issue_count

        if unavailable:
            return {"score": 50, "issues": 0, "total": len(files), "details": "Linter unavailable"}

        if total_lines == 0:
            return {"score": 100, "issues": 0, "total": 0}

        # Density: issues per 100 lines
        density = (total_issues / total_lines) * 100
        # Score: 100 at density 0, 0 at density ≥ 10 issues per 100 lines
        score = max(0, round(100 - (density * 10)))
        return {
            "score": score,
            "issues": total_issues,
            "total": total_lines,
            "details": f"{total_issues} issue(s) in {total_lines} lines ({density:.1f}/100)",
        }

    def _score_type_safety(self, python: str, files: list[Path]) -> dict:
        """Check type annotations via ty (if available) or heuristic."""
        # Check if ty is available
        result = self._runner.run([python, "-m", "ty", "--version"])
        if result.exit_code != 0:
            # Fall back: count files with any type annotations as a heuristic
            annotated = 0
            for f in files:
                try:
                    text = f.read_text(encoding="utf-8", errors="replace")
                    if ":" in text and ("->" in text or ": " in text):
                        annotated += 1
                except OSError:
                    pass
            total = len(files)
            score = round((annotated / total) * 100) if total else 100
            return {
                "score": score,
                "issues": total - annotated,
                "total": total,
                "details": f"ty not installed — {annotated}/{total} files have type hints (heuristic)",
            }

        # Run ty check
        errors = 0
        for f in files:
            r = self._runner.run([python, "-m", "ty", "check", str(f)])
            if r.exit_code != 0:
                # Count error lines
                errors += r.stderr.count("\nerror:")
        total = len(files)
        density = errors / total if total else 0
        score = max(0, round(100 - (density * 5)))
        return {
            "score": score,
            "issues": errors,
            "total": total,
            "details": f"{errors} type error(s)" if errors else "No type errors",
        }

    def _score_security(self, python: str, files: list[Path]) -> dict:
        """Run bandit if available for security score."""
        import json

        result = self._runner.run([python, "-m", "bandit", "--version"])
        if result.exit_code != 0:
            return {
                "score": 50,
                "issues": 0,
                "total": len(files),
                "details": "bandit not installed — security score unavailable",
            }

        # Run bandit in JSON mode
        file_args = [str(f) for f in files[:50]]  # cap to 50 files for speed
        r = self._runner.run([
            python, "-m", "bandit", "-f", "json", "-q", *file_args
        ])

        try:
            data = json.loads(r.stdout or "{}")
            results = data.get("results", [])
            high = sum(1 for x in results if x.get("issue_severity") == "HIGH")
            medium = sum(1 for x in results if x.get("issue_severity") == "MEDIUM")
            low = sum(1 for x in results if x.get("issue_severity") == "LOW")
            total_issues = high * 3 + medium * 2 + low
            score = max(0, round(100 - (total_issues * 5)))
            return {
                "score": score,
                "issues": len(results),
                "total": len(files),
                "details": f"HIGH: {high}, MEDIUM: {medium}, LOW: {low}",
            }
        except Exception:
            return {"score": 50, "issues": 0, "total": len(files), "details": "bandit parse error"}

    def _score_dead_code(self, python: str, files: list[Path]) -> dict:
        """Detect dead code via Ruff F401 (unused imports) as a proxy."""
        total_issues = 0
        unavailable = False

        for f in files:
            r = self._analyzer.lint.__func__(
                self._analyzer, f
            ) if False else self._analyzer.lint(f)
            if r.status == "error":
                unavailable = True
                break
            dead = [d for d in r.diagnostics if d.rule.startswith("F4")]
            total_issues += len(dead)

        if unavailable:
            return {"score": 50, "issues": 0, "total": len(files), "details": "Ruff unavailable"}

        total = len(files)
        density = total_issues / total if total else 0
        score = max(0, round(100 - (density * 10)))
        return {
            "score": score,
            "issues": total_issues,
            "total": total,
            "details": f"{total_issues} unused import(s)" if total_issues else "No unused imports detected",
        }
