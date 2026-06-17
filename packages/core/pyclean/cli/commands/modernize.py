"""pyclean modernize — upgrade Python syntax to a target version."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table

from pyclean.cli.console import console, err_console
from pyclean.config import load_config
from pyclean.engine.modernizer import ModernizeEngine
from pyclean.models.result import AnalysisResult

app = typer.Typer(
    help="Modernize Python syntax to a target version.",
    rich_markup_mode="rich",
)


def modernize(
    path: Path = typer.Argument(Path("."), help="File or directory to modernize."),
    check: bool = typer.Option(
        False, "--check", help="Report changes without writing files."
    ),
    python_version: str | None = typer.Option(
        None,
        "--python",
        "-p",
        help="Target Python version (e.g. '3.12'). Overrides config.",
    ),
    output_json: bool = typer.Option(
        False, "--json", help="Output results as JSON."
    ),
    quiet: bool = typer.Option(False, "--quiet", "-q"),
) -> None:
    """
    [bold]Modernize[/bold] Python syntax to a target version.

    Uses [cyan]pyupgrade[/cyan] to upgrade syntax constructs:

    • Old-style string formatting → f-strings
    • `super(ClassName, self)` → `super()`
    • `Union[X, Y]` → `X | Y` (Python 3.10+)
    • `Optional[X]` → `X | None` (Python 3.10+)
    • And many more...

    Examples:

      [dim]# Modernize to Python 3.12[/dim]
      pyclean modernize --python 3.12

      [dim]# Preview changes without writing[/dim]
      pyclean modernize --check
    """
    config = load_config(path if path.is_dir() else path.parent)
    if python_version:
        config.target_python = python_version

    engine = ModernizeEngine(config)

    from pyclean.utils.fs import collect_python_files
    target_files = collect_python_files(path, config.exclude)

    if not target_files:
        if not quiet:
            console.print("[dim]No Python files found.[/dim]")
        raise typer.Exit(0)

    results: list[AnalysisResult] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
        transient=True,
        disable=output_json or quiet,
    ) as progress:
        verb = "Checking" if check else "Modernizing"
        task = progress.add_task(
            f"{verb} [bold]{len(target_files)}[/bold] file(s)…",
            total=len(target_files),
        )
        for f in target_files:
            progress.update(task, description=f"{verb} [cyan]{f.name}[/cyan]…")
            results.append(engine.modernize_file(f, check_only=check))
            progress.advance(task)

    if output_json:
        _output_json(results, "modernize", config.target_python)
        raise typer.Exit(_exit_code(results))

    _render(results, check=check, quiet=quiet, target=config.target_python)
    raise typer.Exit(_exit_code(results))


def _exit_code(results: list[AnalysisResult]) -> int:
    errors = any(r.status == "error" for r in results)
    changed = any(r.issue_count > 0 for r in results)
    return 1 if (errors or changed) else 0


def _output_json(
    results: list[AnalysisResult], command: str, target_python: str
) -> None:
    total = sum(r.issue_count for r in results)
    print(
        json.dumps(
            {
                "version": "0.4.0",
                "command": command,
                "target_python": target_python,
                "status": "success" if total == 0 else "warning",
                "results": [r.model_dump(mode="json") for r in results],
                "stats": {"files": len(results), "changes": total},
            },
            indent=2,
            default=str,
        )
    )


def _render(
    results: list[AnalysisResult],
    check: bool,
    quiet: bool,
    target: str,
) -> None:
    errors = [r for r in results if r.status == "error"]
    changed = [r for r in results if r.issue_count > 0]
    total_changes = sum(r.issue_count for r in results)

    for r in errors:
        err_console.print(
            Panel(
                f"[bold red]{r.error}[/bold red]",
                title="❌ Error",
                border_style="red",
            )
        )

    if not errors and not changed:
        if not quiet:
            console.print(
                Panel(
                    f"[bold green]✅ All files already modern! (Python {target}+)[/bold green]",
                    border_style="green",
                    padding=(0, 2),
                )
            )
        return

    if changed and not quiet:
        table = Table(
            show_header=True,
            header_style="bold",
            border_style="dim",
            expand=True,
        )
        table.add_column("File", style="cyan", no_wrap=True)
        table.add_column("Line", justify="right", style="dim")
        table.add_column("Change")

        for r in changed:
            for d in r.diagnostics:
                table.add_row(
                    str(d.file.name) if d.file else "—",
                    str(d.line) if d.line else "—",
                    d.message,
                )
        console.print(table)

    if not quiet:
        action = "would be" if check else "were"
        verb = "modernized" if not check else "out-of-date"
        count = len(changed)
        console.print(
            f"\n[bold yellow]⚡ {count} file(s) {action} {verb}"
            f" ({total_changes} change(s) for Python {target}+)[/bold yellow]"
        )
        if check and changed:
            console.print(
                "[dim]  Run [cyan]pyclean modernize[/cyan] (without --check) to apply.[/dim]"
            )
