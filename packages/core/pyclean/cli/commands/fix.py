"""pyclean fix — auto-fix lint issues."""

from __future__ import annotations

import time
from pathlib import Path

import typer
from rich import box
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table

from pyclean.cli.console import console, err_console
from pyclean.config import load_config
from pyclean.engine.analyzer import AnalyzerEngine
from pyclean.models.result import AnalysisResult

app = typer.Typer(help="Auto-fix lint issues.", rich_markup_mode="rich")


def fix(
    path: Path = typer.Argument(Path("."), help="File or directory to fix."),
    select: str | None = typer.Option(None, "--select", help="Ruff rule codes to fix (comma-separated)."),
    ignore: str | None = typer.Option(None, "--ignore", help="Ruff rule codes to skip (comma-separated)."),
    line_length: int | None = typer.Option(None, "--line-length", "-l"),
    unsafe: bool = typer.Option(False, "--unsafe", help="Allow unsafe fixes (Ruff --unsafe-fixes)."),
    output_json: bool = typer.Option(False, "--json", help="Output results as JSON."),
    quiet: bool = typer.Option(False, "--quiet", "-q"),
) -> None:
    """
    [bold]Auto-fix[/bold] lint issues using Ruff.

    Only safe, auto-fixable issues are changed. Use [cyan]--unsafe[/cyan]
    to enable Ruff's unsafe fixes. Review remaining issues with
    [cyan]pyclean lint[/cyan] after.

    Examples:

      [dim]# Fix the current directory[/dim]
      pyclean fix

      [dim]# Fix only import-sorting issues[/dim]
      pyclean fix --select I

      [dim]# Fix with unsafe fixes enabled[/dim]
      pyclean fix --unsafe
    """
    import json

    config = load_config(path if path.is_dir() else path.parent)
    if line_length is not None:
        config.line_length = line_length
    if select:
        config.ruff_select = [r.strip() for r in select.split(",")]
    if ignore:
        config.ruff_ignore = [r.strip() for r in ignore.split(",")]

    analyzer = AnalyzerEngine(config)

    from pyclean.utils.fs import collect_python_files
    target_files = collect_python_files(path, config.exclude)

    if not target_files:
        if not quiet:
            console.print("[dim]No Python files found.[/dim]")
        raise typer.Exit(0)

    results: list[AnalysisResult] = []
    t_start = time.monotonic()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
        transient=True,
        disable=output_json or quiet,
    ) as progress:
        task = progress.add_task(
            f"Fixing [bold]{len(target_files)}[/bold] file(s)…",
            total=len(target_files),
        )
        for f in target_files:
            progress.update(task, description=f"Fixing [cyan]{f.name}[/cyan]…")
            extra_args = ["--unsafe-fixes"] if unsafe else []
            result = analyzer.lint(f, fix=True, extra_args=extra_args)
            results.append(result)
            progress.advance(task)

    elapsed = time.monotonic() - t_start

    if output_json:
        fixed = sum(
            len([d for d in r.diagnostics if d.fix and d.fix.is_auto_fixable])
            for r in results
        )
        print(json.dumps({
            "version": "0.4.0",
            "command": "fix",
            "status": "success",
            "stats": {
                "files": len(target_files),
                "fixed": fixed,
                "elapsed_ms": round(elapsed * 1000),
            },
            "results": [r.model_dump(mode="json") for r in results],
        }, indent=2, default=str))
        raise typer.Exit(0)

    _render(results, target_files, elapsed, quiet)
    errors = any(r.status == "error" for r in results)
    raise typer.Exit(1 if errors else 0)


def _render(
    results: list[AnalysisResult],
    files: list[Path],
    elapsed: float,
    quiet: bool,
) -> None:
    errors = [r for r in results if r.status == "error"]
    fixed = [r for r in results if r.issue_count > 0 and r.status == "success"]
    total_fixed = sum(r.issue_count for r in fixed)

    for r in errors:
        err_console.print(
            Panel(
                f"[bold red]{r.error}[/bold red]",
                title="❌ Error",
                border_style="red",
            )
        )

    if not quiet and fixed:
        table = Table(
            show_header=True,
            header_style="bold",
            border_style="dim",
            box=box.SIMPLE_HEAD,
        )
        table.add_column("File", style="cyan")
        table.add_column("Fixed", justify="right", style="bold green")
        table.add_column("Rules")

        for r in fixed:
            rules = sorted({d.rule for d in r.diagnostics})
            table.add_row(
                str(r.target.name),
                str(r.issue_count),
                ", ".join(rules[:5]) + ("…" if len(rules) > 5 else ""),
            )
        console.print(table)

    if not quiet:
        ms = round(elapsed * 1000)
        if errors:
            console.print(
                f"[bold red]✗ {len(errors)} file(s) had errors.[/bold red]"
            )
        elif total_fixed:
            console.print(
                Panel(
                    f"[bold green]✅ Fixed {total_fixed} issue(s) across {len(fixed)} file(s).[/bold green]\n"
                    f"[dim]{len(files)} file(s) scanned in {ms}ms. "
                    f"Run [cyan]pyclean lint[/cyan] to check remaining issues.[/dim]",
                    border_style="green",
                    padding=(0, 2),
                )
            )
        else:
            console.print(
                Panel(
                    "[bold green]✅ Nothing to fix — all clean![/bold green]\n"
                    f"[dim]{len(files)} file(s) scanned in {ms}ms.[/dim]",
                    border_style="green",
                    padding=(0, 2),
                )
            )
