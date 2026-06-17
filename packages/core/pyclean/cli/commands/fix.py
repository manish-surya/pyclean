"""pyclean fix — auto-fix lint issues."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn

from pyclean.cli.console import console
from pyclean.config import load_config
from pyclean.engine.analyzer import AnalyzerEngine

app = typer.Typer(help="Auto-fix lint issues.", rich_markup_mode="rich")


@app.callback(invoke_without_command=True)
def fix(
    path: Path = typer.Argument(Path("."), help="File or directory to fix."),
    select: str | None = typer.Option(None, "--select", help="Ruff rule codes to fix."),
    line_length: int | None = typer.Option(None, "--line-length", "-l"),
    quiet: bool = typer.Option(False, "--quiet", "-q"),
) -> None:
    """
    [bold]Auto-fix[/bold] lint issues using Ruff.

    Only safe, auto-fixable issues are changed. Review with
    [cyan]pyclean lint[/cyan] after to verify remaining issues.

    Examples:

      [dim]# Fix the current directory[/dim]
      pyclean fix

      [dim]# Fix only import-sorting issues[/dim]
      pyclean fix --select I
    """
    config = load_config(path if path.is_dir() else path.parent)
    if line_length is not None:
        config.line_length = line_length
    if select:
        config.ruff_select = [r.strip() for r in select.split(",")]

    analyzer = AnalyzerEngine(config)
    from pyclean.utils.fs import collect_python_files
    target_files = collect_python_files(path, config.exclude)

    if not target_files:
        if not quiet:
            console.print("[dim]No Python files found.[/dim]")
        raise typer.Exit(0)

    fixed_count = 0
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
        transient=True,
        disable=quiet,
    ) as progress:
        task = progress.add_task(f"Fixing {len(target_files)} file(s)…", total=len(target_files))
        for f in target_files:
            progress.update(task, description=f"Fixing [cyan]{f.name}[/cyan]…")
            result = analyzer.lint(f, fix=True)
            if result.status == "success":
                fixed_count += len([d for d in result.diagnostics if d.fix and d.fix.is_auto_fixable])
            progress.advance(task)

    if not quiet:
        console.print(Panel(
            f"[bold green]✅ Fixed issues across {len(target_files)} file(s).[/bold green]\n"
            f"[dim]Run [cyan]pyclean lint[/cyan] to check for remaining issues.[/dim]",
            border_style="green", padding=(0, 2),
        ))
