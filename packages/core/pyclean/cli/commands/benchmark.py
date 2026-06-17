"""pyclean benchmark — micro-benchmark Python code snippets or files."""

from __future__ import annotations

import json
import statistics
import textwrap
import timeit
from pathlib import Path
from typing import Optional

import typer
from rich import box
from rich.panel import Panel
from rich.table import Table

from pyclean.cli.console import console


def benchmark(
    target: Optional[Path] = typer.Argument(
        None, help="Python file to benchmark (times execution of __main__ block)."
    ),
    stmt: Optional[str] = typer.Option(
        None, "--stmt", "-s",
        help="Python statement to benchmark (e.g. 'sum(range(1000))').",
    ),
    number: int = typer.Option(
        1000, "--number", "-n",
        help="Number of executions per repeat.",
    ),
    repeat: int = typer.Option(
        5, "--repeat", "-r",
        help="Number of repeats (report best, mean, stdev).",
    ),
    setup: str = typer.Option(
        "pass", "--setup",
        help="Setup statement executed once before timing.",
    ),
    output_json: bool = typer.Option(False, "--json"),
) -> None:
    """
    [bold]Benchmark[/bold] Python code via timeit.

    Measures execution time of a statement or file and reports
    best, mean, and standard deviation across multiple repeats.

    Examples:

      [dim]# Benchmark a statement[/dim]
      pyclean benchmark --stmt "sum(range(10_000))"

      [dim]# Benchmark a file[/dim]
      pyclean benchmark mymodule.py

      [dim]# More repeats for stability[/dim]
      pyclean benchmark --stmt "[x**2 for x in range(100)]" --repeat 10
    """
    if not stmt and not target:
        console.print("[red]Provide --stmt or a target file.[/red]")
        raise typer.Exit(1)

    if target and not stmt:
        if not target.exists():
            console.print(f"[red]File not found: {target}[/red]")
            raise typer.Exit(1)
        code = target.read_text(encoding="utf-8")
        stmt_to_run = code
        label = str(target)
        setup_to_run = "pass"
    else:
        stmt_to_run = stmt or ""
        label = textwrap.shorten(stmt_to_run, width=60)
        setup_to_run = setup

    if not output_json:
        console.print(f"\n[bold]Benchmarking:[/bold] [cyan]{label}[/cyan]")
        console.print(f"[dim]  {repeat} × {number} iterations[/dim]\n")

    from contextlib import nullcontext
    _status = console.status("Running benchmark…", spinner="dots") if not output_json else nullcontext()
    with _status:
        try:
            times = timeit.repeat(
                stmt=stmt_to_run,
                setup=setup_to_run,
                number=number,
                repeat=repeat,
                globals={},
            )
        except Exception as exc:
            console.print(Panel(f"[red]Benchmark error:[/red] {exc}", border_style="red"))
            raise typer.Exit(1)

    # Per-iteration times in microseconds
    per_iter_us = [t / number * 1_000_000 for t in times]

    best = min(per_iter_us)
    worst = max(per_iter_us)
    mean = statistics.mean(per_iter_us)
    stdev = statistics.stdev(per_iter_us) if len(per_iter_us) > 1 else 0.0

    def _fmt(us: float) -> str:
        if us >= 1_000_000:
            return f"{us/1_000_000:.3f} s"
        elif us >= 1_000:
            return f"{us/1_000:.3f} ms"
        return f"{us:.3f} µs"

    if output_json:
        print(json.dumps({
            "label": label,
            "number": number,
            "repeat": repeat,
            "per_iteration_us": {
                "best": round(best, 4),
                "worst": round(worst, 4),
                "mean": round(mean, 4),
                "stdev": round(stdev, 4),
            },
            "raw_times_s": [round(t, 9) for t in times],
        }, indent=2))
        raise typer.Exit(0)

    table = Table(
        show_header=True,
        header_style="bold dim",
        border_style="dim",
        box=box.SIMPLE_HEAD,
    )
    table.add_column("Metric", min_width=10)
    table.add_column("Per Iteration", min_width=14, justify="right")
    table.add_column("Visual")

    # Normalise bar to best = 20 cells
    max_val = worst
    def bar(val: float) -> str:
        cells = max(1, int((val / max_val) * 20)) if max_val > 0 else 1
        return "█" * cells + "░" * (20 - cells)

    table.add_row("[bold green]Best[/bold green]", f"[bold green]{_fmt(best)}[/bold green]", f"[green]{bar(best)}[/green]")
    table.add_row("Mean", _fmt(mean), bar(mean))
    table.add_row("[dim]Worst[/dim]", f"[dim]{_fmt(worst)}[/dim]", f"[dim]{bar(worst)}[/dim]")
    table.add_row("[dim]Std dev[/dim]", f"[dim]±{_fmt(stdev)}[/dim]", "")

    console.print(table)
    raise typer.Exit(0)
