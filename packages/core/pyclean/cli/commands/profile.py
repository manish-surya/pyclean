"""pyclean profile — cProfile-based Python performance profiler."""

from __future__ import annotations

import cProfile
import io
import json
import pstats
from pathlib import Path
from typing import Optional

import typer
from rich import box
from rich.panel import Panel
from rich.table import Table

from pyclean.cli.console import console


def profile(
    target: Path = typer.Argument(..., help="Python script to profile."),
    top: int = typer.Option(
        20, "--top", "-n",
        help="Number of hotspot functions to display.",
    ),
    sort_by: str = typer.Option(
        "cumulative", "--sort",
        help="Sort key: cumulative, tottime, calls, filename.",
    ),
    output_json: bool = typer.Option(False, "--json"),
    quiet: bool = typer.Option(False, "--quiet", "-q"),
) -> None:
    """
    [bold]Profile[/bold] a Python script with cProfile.

    Shows the top functions by cumulative time (hotspots).

    Examples:

      [dim]# Profile a script[/dim]
      pyclean profile myscript.py

      [dim]# Show top 40 hotspots sorted by total time[/dim]
      pyclean profile myscript.py --top 40 --sort tottime
    """
    if not target.exists():
        console.print(f"[red]File not found: {target}[/red]")
        raise typer.Exit(1)

    if not target.suffix == ".py":
        console.print("[red]Target must be a .py file.[/red]")
        raise typer.Exit(1)

    code = target.read_text(encoding="utf-8")
    namespace: dict = {"__name__": "__main__", "__file__": str(target)}

    if not output_json:
        console.print(f"\n[bold]Profiling:[/bold] [cyan]{target}[/cyan]\n")

    from contextlib import nullcontext
    _status = console.status("Running profiler…", spinner="dots") if not output_json else nullcontext()
    with _status:
        pr = cProfile.Profile()
        try:
            pr.enable()
            exec(compile(code, str(target), "exec"), namespace)  # noqa: S102
            pr.disable()
        except SystemExit:
            pr.disable()
        except Exception as exc:
            pr.disable()
            console.print(Panel(f"[red]Script error:[/red] {exc}", border_style="red"))
            raise typer.Exit(1)

    # Parse stats
    stream = io.StringIO()
    valid_sorts = {"cumulative", "tottime", "calls", "filename", "pcalls", "stdname"}
    sort_key = sort_by if sort_by in valid_sorts else "cumulative"
    ps = pstats.Stats(pr, stream=stream)
    ps.sort_stats(sort_key)  # type: ignore[arg-type]

    # Extract top N entries
    ps.print_stats(top)
    raw = stream.getvalue()
    entries = _parse_pstats(raw, top)

    if output_json:
        _output_json(target, entries, sort_key)
        raise typer.Exit(0)

    _render(target, entries, sort_key, quiet)
    raise typer.Exit(0)


# ── Parsing ───────────────────────────────────────────────────────────────────

def _parse_pstats(raw: str, top: int) -> list[dict]:
    """Parse pstats.print_stats() text output into dicts."""
    entries = []
    in_data = False
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if "ncalls" in line and "tottime" in line:
            in_data = True
            continue
        if not in_data:
            continue
        parts = line.split(None, 5)
        if len(parts) < 6:
            continue
        try:
            entries.append({
                "ncalls": parts[0],
                "tottime": float(parts[1]),
                "percall_tot": float(parts[2]),
                "cumtime": float(parts[3]),
                "percall_cum": float(parts[4]),
                "location": parts[5],
            })
        except (ValueError, IndexError):
            continue
        if len(entries) >= top:
            break
    return entries


# ── Rendering ─────────────────────────────────────────────────────────────────

def _render(target: Path, entries: list[dict], sort_key: str, quiet: bool) -> None:
    if not entries:
        console.print("[dim]No profiling data collected.[/dim]")
        return

    table = Table(
        show_header=True,
        header_style="bold dim",
        border_style="dim",
        box=box.SIMPLE_HEAD,
        expand=True,
    )
    table.add_column("Calls", justify="right", min_width=8)
    table.add_column("Tot Time", justify="right", min_width=10)
    table.add_column("Cum Time", justify="right", min_width=10)
    table.add_column("Per Call", justify="right", min_width=10)
    table.add_column("Function")

    max_cum = max((e["cumtime"] for e in entries), default=1.0) or 1.0

    for i, e in enumerate(entries):
        # Highlight top 3 hotspots
        style = "bold red" if i == 0 else "bold yellow" if i == 1 else "yellow" if i == 2 else ""
        bar_cells = max(1, int((e["cumtime"] / max_cum) * 10))
        bar = "█" * bar_cells

        table.add_row(
            e["ncalls"],
            f"{e['tottime']:.4f}s",
            f"[{style}]{e['cumtime']:.4f}s[/{style}]" if style else f"{e['cumtime']:.4f}s",
            f"{e['percall_cum']:.4f}s",
            f"[dim]{e['location']}[/dim]",
        )

    console.print(f"[bold]Profile[/bold]  [dim]{target}  ·  sorted by {sort_key}[/dim]")
    console.print(table)

    if not quiet and entries:
        top_fn = entries[0]["location"]
        console.print(
            f"\n[dim]  Hottest function: [cyan]{top_fn}[/cyan] "
            f"({entries[0]['cumtime']:.4f}s cumulative)[/dim]"
        )


def _output_json(target: Path, entries: list[dict], sort_key: str) -> None:
    print(json.dumps({
        "target": str(target),
        "sort_by": sort_key,
        "hotspots": entries,
    }, indent=2))
