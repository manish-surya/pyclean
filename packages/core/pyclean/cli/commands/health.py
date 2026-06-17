"""pyclean health — comprehensive project health dashboard."""

from __future__ import annotations

import json
import time
from pathlib import Path

import typer
from rich import box
from rich.console import Group
from rich.panel import Panel
from rich.progress import BarColumn, Progress, TextColumn
from rich.table import Table
from rich.text import Text

from pyclean.cli.console import console
from pyclean.config import load_config
from pyclean.engine.health import HealthEngine
from pyclean.models.health import HealthReport

app = typer.Typer(
    help="Show a comprehensive project health dashboard.",
    rich_markup_mode="rich",
)


def health(
    path: Path = typer.Argument(Path("."), help="Project root to analyse."),
    output_json: bool = typer.Option(False, "--json", help="Output as JSON (for VS Code integration)."),
    quiet: bool = typer.Option(False, "--quiet", "-q", help="Score only, no decorations."),
    watch: bool = typer.Option(False, "--watch", "-w", help="Re-run every 30 seconds."),
) -> None:
    """
    [bold]Project Health Dashboard[/bold]

    Runs all available analysis tools and produces a weighted score:

    • Formatting  (20%) — Ruff format
    • Linting     (35%) — Ruff check
    • Type Safety (20%) — ty / annotation heuristic
    • Security    (15%) — bandit
    • Dead Code   (10%) — unused imports (Ruff F4xx)

    Examples:

      [dim]# Health check current directory[/dim]
      pyclean health

      [dim]# Output JSON for editor[/dim]
      pyclean health --json

      [dim]# Watch mode (re-run every 30s)[/dim]
      pyclean health --watch
    """
    import sys

    config = load_config(path if path.is_dir() else path.parent)
    engine = HealthEngine(config)

    def _run_once() -> HealthReport:
        with console.status(
            "[bold]Running health checks…[/bold]", spinner="dots"
        ):
            return engine.run(path if path.is_dir() else path.parent)

    if watch:
        try:
            while True:
                report = _run_once()
                console.clear()
                _render(report, quiet)
                console.print("\n[dim]Watching… (Ctrl-C to stop)[/dim]")
                time.sleep(30)
        except KeyboardInterrupt:
            console.print("\n[dim]Stopped.[/dim]")
        raise typer.Exit(0)

    report = _run_once()

    if output_json:
        _output_json(report)
        score = report.overall_score
        raise typer.Exit(0 if score >= 70 else 1)

    _render(report, quiet)
    raise typer.Exit(0 if report.overall_score >= 70 else 1)


# ── Rendering ────────────────────────────────────────────────────────────────

def _render(report: HealthReport, quiet: bool) -> None:
    overall = report.overall_score
    label = report.overall_label
    color = report.overall_color

    if quiet:
        console.print(f"{overall:.0f}/100 — {label}")
        return

    # ── Score ring (ASCII) ────────────────────────────────────────────────────
    ring_lines = _score_ring(overall, label, color)
    ring_panel = Panel(
        "\n".join(ring_lines),
        title="[bold]Project Health[/bold]",
        border_style=color.replace("bold ", ""),
        padding=(0, 2),
    )

    # ── Category table ────────────────────────────────────────────────────────
    cat_table = Table(
        show_header=True,
        header_style="bold dim",
        border_style="dim",
        box=box.SIMPLE_HEAD,
        expand=True,
    )
    cat_table.add_column("Category", min_width=14)
    cat_table.add_column("Score", justify="right", min_width=6)
    cat_table.add_column("Bar", min_width=22)
    cat_table.add_column("Status", min_width=12)
    cat_table.add_column("Details")

    for cat in report.categories:
        cat_table.add_row(
            cat.name,
            f"[{cat.color}]{cat.score:.0f}/100[/{cat.color}]",
            f"[{cat.color}]{cat.bar}[/{cat.color}]",
            f"[{cat.color}]{cat.label}[/{cat.color}]",
            f"[dim]{cat.details}[/dim]",
        )

    # ── Stats footer ──────────────────────────────────────────────────────────
    stats = Text()
    stats.append(f"  {report.files_scanned} file(s) scanned", style="dim")
    stats.append(f"  ·  {report.duration_ms}ms", style="dim")

    # ── Recommendations ───────────────────────────────────────────────────────
    recs = report.recommendations
    rec_rows: list[str] = []
    for i, r in enumerate(recs, 1):
        rec_rows.append(f"  [dim]{i}.[/dim] {r}")

    rec_panel = Panel(
        "\n".join(rec_rows) if rec_rows else "[dim]No recommendations — great work![/dim]",
        title="[bold]Recommendations[/bold]",
        border_style="dim",
        padding=(0, 1),
    )

    console.print()
    console.print(ring_panel)
    console.print(cat_table)
    console.print(stats)
    console.print()
    console.print(rec_panel)
    console.print()


def _score_ring(score: float, label: str, color: str) -> list[str]:
    """Build a simple ASCII score display."""
    s = int(score)
    bar_filled = int(score / 5)
    bar = "█" * bar_filled + "░" * (20 - bar_filled)
    c = color.replace("bold ", "")
    return [
        f"  [{c}]{bar}[/{c}]",
        f"  [{color}]{s}/100[/{color}]  {label}",
    ]


def _output_json(report: HealthReport) -> None:
    payload = {
        "version": report.version,
        "overall_score": round(report.overall_score, 1),
        "overall_label": report.overall_label,
        "files_scanned": report.files_scanned,
        "duration_ms": report.duration_ms,
        "generated_at": report.generated_at,
        "categories": [
            {
                "name": c.name,
                "score": round(c.score, 1),
                "weight": c.weight,
                "issues": c.issues,
                "total": c.total,
                "label": c.label,
                "details": c.details,
            }
            for c in report.categories
        ],
        "recommendations": report.recommendations,
    }
    print(json.dumps(payload, indent=2, default=str))
