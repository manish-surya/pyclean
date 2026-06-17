"""pyclean coverage — test coverage analysis via coverage.py."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer
from rich import box
from rich.panel import Panel
from rich.table import Table

from pyclean.cli.console import console
from pyclean.config import load_config
from pyclean.engine.coverage import CoverageEngine


def coverage(
    path: Path = typer.Argument(Path("."), help="Project root."),
    source: Optional[str] = typer.Option(
        None, "--source", "-s",
        help="Package/module to measure (auto-detected if omitted).",
    ),
    threshold: float = typer.Option(
        0.0, "--threshold", "-t",
        help="Fail if total coverage is below this percentage.",
        min=0.0, max=100.0,
    ),
    output_json: bool = typer.Option(False, "--json"),
    quiet: bool = typer.Option(False, "--quiet", "-q"),
) -> None:
    """
    [bold]Measure test coverage[/bold] via coverage.py + pytest.

    Runs your test suite and reports which lines are covered.

    Examples:

      [dim]# Measure coverage for current project[/dim]
      pyclean coverage

      [dim]# Fail if coverage drops below 80%[/dim]
      pyclean coverage --threshold 80

      [dim]# Specify which package to measure[/dim]
      pyclean coverage --source mypackage
    """
    root = path if path.is_dir() else path.parent
    config = load_config(root)
    engine = CoverageEngine(config)

    with console.status("[bold]Running tests with coverage…[/bold]", spinner="dots"):
        report = engine.run(root, source=source, threshold=threshold)

    if output_json:
        _output_json(report)
        raise typer.Exit(0 if report.passed else 1)

    _render(report, quiet)
    raise typer.Exit(0 if report.passed else 1)


# ── Rendering ─────────────────────────────────────────────────────────────────

def _render(report, quiet: bool) -> None:
    if not report.tool_available:
        console.print(
            Panel(
                f"[bold red]✗ coverage.py not available[/bold red]\n"
                f"[dim]{report.error}[/dim]\n\n"
                "[dim]Install with: [cyan]pip install pytest pytest-cov[/cyan][/dim]",
                border_style="red",
                padding=(0, 2),
            )
        )
        return

    if report.error:
        console.print(Panel(f"[red]{report.error}[/red]", border_style="red"))
        return

    if not report.files:
        console.print(
            Panel(
                "[dim]No coverage data collected.[/dim]\n"
                "[dim]Make sure you have tests and pytest-cov installed.[/dim]",
                border_style="dim",
                padding=(0, 2),
            )
        )
        return

    # File table
    table = Table(
        show_header=True,
        header_style="bold dim",
        border_style="dim",
        box=box.SIMPLE_HEAD,
        expand=True,
    )
    table.add_column("File", min_width=30)
    table.add_column("Lines", justify="right", min_width=6)
    table.add_column("Covered", justify="right", min_width=8)
    table.add_column("Missing", justify="right", min_width=8)
    table.add_column("Coverage", min_width=26)

    for f in report.files:
        bar = f"[{f.color}]{f.bar}[/{f.color}]"
        pct = f"[{f.color}]{f.coverage_pct:.1f}%[/{f.color}]"
        table.add_row(
            f"[dim]{f.filename}[/dim]",
            str(f.total_lines),
            str(f.executed_lines),
            f"[dim]{f.missing_lines}[/dim]",
            f"{bar} {pct}",
        )

    console.print()
    console.print("[bold]Coverage Report[/bold]")
    console.print(table)

    # Total bar
    total_color = report.overall_color
    total_filled = int(report.total_pct / 5)
    total_bar = "█" * total_filled + "░" * (20 - total_filled)
    console.print(
        f"\n  [{total_color}]{total_bar} {report.total_pct:.1f}%[/{total_color}]  Total"
        + (f"  [dim](threshold: {report.threshold:.0f}%)[/dim]" if report.threshold > 0 else "")
    )

    if not quiet and report.threshold > 0 and not report.passed:
        console.print()
        console.print(
            Panel(
                f"[bold red]✗ Coverage {report.total_pct:.1f}% is below threshold {report.threshold:.0f}%[/bold red]\n"
                "[dim]  Add more tests to increase coverage.[/dim]",
                border_style="red",
                padding=(0, 2),
            )
        )
    elif not quiet and report.passed and report.threshold > 0:
        console.print(
            Panel(
                f"[bold green]✓ Coverage {report.total_pct:.1f}% meets threshold {report.threshold:.0f}%[/bold green]",
                border_style="green",
                padding=(0, 2),
            )
        )


def _output_json(report) -> None:
    print(json.dumps({
        "tool_available": report.tool_available,
        "total_pct": report.total_pct,
        "threshold": report.threshold,
        "passed": report.passed,
        "summary": report.summary,
        "files": [
            {
                "filename": f.filename,
                "total_lines": f.total_lines,
                "executed_lines": f.executed_lines,
                "missing_lines": f.missing_lines,
                "coverage_pct": f.coverage_pct,
            }
            for f in report.files
        ],
    }, indent=2))
