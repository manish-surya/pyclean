"""
pyclean clean — format and fix code.

The "do everything" command: runs Ruff format + Ruff fix in sequence.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import typer
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table

from pyclean.cli.console import console, err_console
from pyclean.config import load_config
from pyclean.engine.analyzer import AnalyzerEngine
from pyclean.engine.formatter import FormatterEngine
from pyclean.models.result import AnalysisResult

app = typer.Typer(help="Format and fix Python code.", rich_markup_mode="rich")


@app.callback(invoke_without_command=True)
def clean(
    path: Path = typer.Argument(
        Path("."),
        help="File or directory to clean.",
        show_default=True,
    ),
    check: bool = typer.Option(
        False, "--check", help="Report changes without writing files."
    ),
    diff: bool = typer.Option(
        False, "--diff", help="Show a unified diff of proposed changes."
    ),
    line_length: int | None = typer.Option(
        None, "--line-length", "-l", help="Override line length."
    ),
    no_ruff: bool = typer.Option(False, "--no-ruff", help="Skip Ruff, use Black only."),
    no_black: bool = typer.Option(
        False, "--no-black", help="Skip Black, use Ruff only."
    ),
    output_json: bool = typer.Option(
        False, "--json", help="Output results as JSON (for editor integrations)."
    ),
    quiet: bool = typer.Option(False, "--quiet", "-q", help="Suppress non-error output."),
) -> None:
    """
    [bold]Format and fix[/bold] Python code.

    Runs [cyan]Ruff format[/cyan] then [cyan]Ruff fix[/cyan] (lint auto-fix).

    Examples:

      [dim]# Format the current directory[/dim]
      pyclean clean

      [dim]# Check without writing (CI mode)[/dim]
      pyclean clean --check

      [dim]# Format a single file[/dim]
      pyclean clean src/utils.py
    """
    config = load_config(path if path.is_dir() else path.parent)

    # Override config from flags
    if line_length is not None:
        config.line_length = line_length
    if no_ruff:
        config.formatter = "black"
    if no_black:
        config.formatter = "ruff"

    formatter = FormatterEngine(config)
    analyzer = AnalyzerEngine(config)

    results: list[AnalysisResult] = []
    target_files = _collect(path, config.exclude)

    if not target_files:
        if not quiet:
            console.print("[dim]No Python files found.[/dim]")
        raise typer.Exit(0)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
        transient=True,
        disable=output_json or quiet,
    ) as progress:
        task = progress.add_task(
            f"Cleaning [bold]{len(target_files)}[/bold] file(s)…", total=len(target_files)
        )

        diffs: dict[str, str] = {}

        for f in target_files:
            progress.update(task, description=f"Cleaning [cyan]{f.name}[/cyan]…")

            if diff:
                d = formatter.diff_file(f)
                if d:
                    diffs[str(f)] = d

            fmt_result = formatter.format_file(f, check_only=check)
            if fmt_result.status == "success" and not check:
                fix_result = analyzer.lint(f, fix=True)
                fmt_result.diagnostics += fix_result.diagnostics
            results.append(fmt_result)
            progress.advance(task)

    if output_json:
        _output_json(results, "clean")
        raise typer.Exit(_exit_code(results))

    if diff and diffs:
        from rich.syntax import Syntax
        for fname, d in diffs.items():
            console.print(f"\n[dim]{fname}[/dim]")
            console.print(Syntax(d, "diff", theme="monokai"))

    _render_results(results, check=check, quiet=quiet)
    raise typer.Exit(_exit_code(results))


def _collect(path: Path, exclude: list[str]) -> list[Path]:
    from pyclean.utils.fs import collect_python_files
    return collect_python_files(path, exclude)


def _exit_code(results: list[AnalysisResult]) -> int:
    return 1 if any(r.status == "error" or r.has_errors for r in results) else 0


def _output_json(results: list[AnalysisResult], command: str) -> None:
    payload = {
        "version": "0.4.0",
        "command": command,
        "status": "error" if any(r.status == "error" for r in results) else "success",
        "results": [r.model_dump(mode="json") for r in results],
        "stats": {
            "files": len(results),
            "issues": sum(r.issue_count for r in results),
        },
    }
    print(json.dumps(payload, indent=2, default=str))


def _render_results(
    results: list[AnalysisResult], check: bool, quiet: bool
) -> None:
    errors = [r for r in results if r.status == "error"]
    issues = sum(r.issue_count for r in results)
    changed = sum(
        1
        for r in results
        if r.diagnostics and any(d.rule == "FORMAT" for d in r.diagnostics)
    )

    if errors:
        for r in errors:
            err_console.print(
                Panel(
                    f"[bold red]{r.error}[/bold red]",
                    title="❌ Error",
                    border_style="red",
                )
            )

    if issues and not quiet:
        table = Table(
            show_header=True,
            header_style="bold",
            border_style="dim",
            expand=False,
        )
        table.add_column("File", style="cyan")
        table.add_column("Rule", style="bold yellow")
        table.add_column("Line", justify="right")
        table.add_column("Message")

        for r in results:
            for d in r.diagnostics:
                if d.rule != "FORMAT":
                    table.add_row(
                        str(d.file.name) if d.file else "—",
                        d.rule,
                        str(d.line) if d.line else "—",
                        d.message,
                    )

        if table.row_count:
            console.print(table)

    if not quiet:
        if check:
            action = "would be reformatted"
            verb = "check"
        else:
            action = "reformatted"
            verb = "clean"

        if changed:
            console.print(
                f"[bold yellow]⚡ {changed} file(s) {action}.[/bold yellow]"
            )
        elif not errors:
            console.print(
                Panel(
                    f"[bold green]✅ All files already clean![/bold green]",
                    border_style="green",
                    padding=(0, 2),
                )
            )
