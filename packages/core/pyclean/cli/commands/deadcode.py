"""pyclean deadcode — dead code detection via Vulture."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich import box
from rich.panel import Panel
from rich.table import Table

from pyclean.cli.console import console
from pyclean.config import load_config
from pyclean.engine.deadcode import DeadCodeEngine


def deadcode(
    path: Path = typer.Argument(Path("."), help="File or directory to scan."),
    min_confidence: int = typer.Option(
        60, "--min-confidence", "-c",
        help="Minimum confidence threshold (60, 80, or 100).",
        min=0, max=100,
    ),
    output_json: bool = typer.Option(False, "--json"),
    quiet: bool = typer.Option(False, "--quiet", "-q"),
) -> None:
    """
    [bold]Detect dead code[/bold] in your Python project via Vulture.

    Finds unused functions, classes, variables, imports, and unreachable code.

    Examples:

      [dim]# Scan current directory (60%+ confidence)[/dim]
      pyclean deadcode

      [dim]# Only high-confidence findings[/dim]
      pyclean deadcode --min-confidence 90
    """
    target = path.resolve()
    config = load_config(target if target.is_dir() else target.parent)
    engine = DeadCodeEngine(config)

    with console.status("[bold]Scanning for dead code…[/bold]", spinner="dots"):
        report = engine.scan(target, min_confidence=min_confidence)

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
                f"[bold red]✗ vulture not available[/bold red]\n"
                f"[dim]{report.error}[/dim]\n\n"
                "[dim]Install with: [cyan]pip install vulture[/cyan][/dim]",
                border_style="red",
                padding=(0, 2),
            )
        )
        return

    if report.error:
        console.print(Panel(f"[red]{report.error}[/red]", border_style="red"))
        return

    if not report.items:
        console.print(
            Panel(
                "[bold green]✅ No dead code found![/bold green]\n"
                f"[dim]Scanned {report.files_scanned} file(s)[/dim]",
                border_style="green",
                padding=(0, 2),
            )
        )
        return

    # Group by kind
    by_kind = report.by_kind
    kinds_order = ["function", "class", "method", "variable", "attribute", "import", "property", "unreachable"]

    table = Table(
        show_header=True,
        header_style="bold dim",
        border_style="dim",
        box=box.SIMPLE_HEAD,
        expand=True,
    )
    table.add_column("Kind", min_width=10)
    table.add_column("Name", min_width=20)
    table.add_column("Location", min_width=28)
    table.add_column("Confidence", min_width=10)

    sorted_items = sorted(report.items, key=lambda i: (-i.confidence, i.kind, i.filename))
    for item in sorted_items:
        table.add_row(
            f"[dim]{item.kind}[/dim]",
            f"[bold]{item.name}[/bold]",
            f"[dim]{item.location}[/dim]",
            f"[{item.confidence_color}]{item.confidence}% {item.confidence_label}[/{item.confidence_color}]",
        )

    console.print()
    console.print(f"[bold]Dead Code[/bold]  [dim]{report.project_root}[/dim]")
    console.print(table)

    if not quiet:
        console.print(f"[dim]  {report.summary}[/dim]")

    if report.high_confidence and not quiet:
        console.print()
        console.print(
            Panel(
                f"[bold red]⚠ {len(report.high_confidence)} high-confidence dead code item(s)[/bold red]\n"
                "[dim]  These are very likely unused and safe to remove.[/dim]",
                border_style="red",
                padding=(0, 2),
            )
        )


def _output_json(report) -> None:
    print(json.dumps({
        "tool": report.tool,
        "tool_available": report.tool_available,
        "files_scanned": report.files_scanned,
        "passed": report.passed,
        "summary": report.summary,
        "items": [
            {
                "name": i.name,
                "kind": i.kind,
                "filename": i.filename,
                "line_number": i.line_number,
                "confidence": i.confidence,
            }
            for i in report.items
        ],
        "counts": {
            "total": len(report.items),
            "high_confidence": len(report.high_confidence),
        },
    }, indent=2))
