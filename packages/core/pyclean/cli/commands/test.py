"""pyclean test — run pytest with a Rich summary."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Optional

import typer
from rich import box
from rich.panel import Panel
from rich.table import Table

from pyclean.cli.console import console
from pyclean.config import load_config
from pyclean.engine.testing import TestEngine
from pyclean.models.testing import TestReport


def test(
    path: Path = typer.Argument(Path("."), help="Project root or test path."),
    keyword: Optional[str] = typer.Option(
        None, "--keyword", "-k",
        help="Only run tests matching this keyword expression.",
    ),
    marker: Optional[str] = typer.Option(
        None, "--marker", "-m",
        help="Only run tests matching this marker.",
    ),
    watch: bool = typer.Option(False, "--watch", "-w", help="Re-run on file changes."),
    output_json: bool = typer.Option(False, "--json"),
    quiet: bool = typer.Option(False, "--quiet", "-q"),
) -> None:
    """
    [bold]Run tests[/bold] via pytest with a beautiful Rich summary.

    Examples:

      [dim]# Run all tests[/dim]
      pyclean test

      [dim]# Run tests matching a keyword[/dim]
      pyclean test -k "auth"

      [dim]# Watch mode — re-run on change[/dim]
      pyclean test --watch
    """
    root = path if path.is_dir() else path.parent
    config = load_config(root)
    engine = TestEngine(config)

    extra: list[str] = []
    if keyword:
        extra += ["-k", keyword]
    if marker:
        extra += ["-m", marker]

    def _run_once() -> TestReport:
        with console.status("[bold]Running tests…[/bold]", spinner="dots"):
            return engine.run(root, extra_args=extra)

    if watch:
        try:
            while True:
                report = _run_once()
                console.clear()
                _render(report, quiet)
                console.print("\n[dim]Watching… (Ctrl-C to stop)[/dim]")
                time.sleep(5)
        except KeyboardInterrupt:
            console.print("\n[dim]Stopped.[/dim]")
        raise typer.Exit(0)

    report = _run_once()

    if output_json:
        _output_json(report)
        raise typer.Exit(0 if report.success else 1)

    _render(report, quiet)
    raise typer.Exit(0 if report.success else 1)


# ── Rendering ─────────────────────────────────────────────────────────────────

def _render(report: TestReport, quiet: bool) -> None:
    if not report.tool_available:
        console.print(
            Panel(
                f"[bold red]✗ pytest not available[/bold red]\n"
                f"[dim]{report.error}[/dim]\n\n"
                "[dim]Install with: [cyan]pip install pytest[/cyan][/dim]",
                border_style="red",
                padding=(0, 2),
            )
        )
        return

    if report.error:
        console.print(Panel(f"[red]{report.error}[/red]", border_style="red"))
        return

    if not report.results:
        console.print(
            Panel(
                "[dim]No tests collected.[/dim]\n"
                "[dim]Make sure your tests directory and pytest are configured correctly.[/dim]",
                border_style="dim",
            )
        )
        return

    # Show failures first (compact)
    if report.failed and not quiet:
        fail_table = Table(
            show_header=True,
            header_style="bold red",
            border_style="dim",
            box=box.SIMPLE_HEAD,
        )
        fail_table.add_column("Failed Test")
        fail_table.add_column("Message")

        for r in report.failed[:20]:
            msg = (r.message or "")[:80] + ("…" if r.message and len(r.message) > 80 else "")
            fail_table.add_row(
                f"[bold red]{r.short_id}[/bold red]",
                f"[dim]{msg}[/dim]",
            )

        console.print()
        console.print(fail_table)

    # Summary counts
    p = len(report.passed)
    f = len(report.failed)
    s = len(report.skipped)
    t = report.total

    summary_color = "bold green" if f == 0 else "bold red"
    icon = "✓" if f == 0 else "✗"

    console.print()
    console.print(
        Panel(
            f"[{summary_color}]{icon} {report.summary}[/{summary_color}]\n"
            f"[dim]  {p}/{t} passed · {f} failed · {s} skipped[/dim]",
            border_style="green" if f == 0 else "red",
            padding=(0, 2),
        )
    )


def _output_json(report: TestReport) -> None:
    print(json.dumps({
        "tool_available": report.tool_available,
        "success": report.success,
        "total": report.total,
        "passed": len(report.passed),
        "failed": len(report.failed),
        "skipped": len(report.skipped),
        "duration_s": report.duration_s,
        "summary": report.summary,
        "failures": [
            {"node_id": r.node_id, "message": r.message}
            for r in report.failed
        ],
    }, indent=2))
