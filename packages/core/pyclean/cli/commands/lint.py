"""pyclean lint — report lint issues without modifying code."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table

from pyclean.cli.console import console, err_console
from pyclean.config import load_config
from pyclean.engine.analyzer import AnalyzerEngine
from pyclean.models.result import AnalysisResult, DiagnosticSeverity

app = typer.Typer(help="Report lint issues without modifying code.", rich_markup_mode="rich")

_SEVERITY_STYLE = {
    DiagnosticSeverity.ERROR: "bold red",
    DiagnosticSeverity.WARNING: "yellow",
    DiagnosticSeverity.INFO: "dim",
    DiagnosticSeverity.HINT: "dim",
}


@app.callback(invoke_without_command=True)
def lint(
    path: Path = typer.Argument(Path("."), help="File or directory to lint."),
    select: str | None = typer.Option(None, "--select", help="Ruff rule codes (comma-separated)."),
    ignore: str | None = typer.Option(None, "--ignore", help="Ruff rule codes to ignore (comma-separated)."),
    line_length: int | None = typer.Option(None, "--line-length", "-l"),
    output_json: bool = typer.Option(False, "--json", help="Output as JSON."),
    quiet: bool = typer.Option(False, "--quiet", "-q"),
) -> None:
    """
    [bold]Lint[/bold] Python code and report issues.

    Does not modify any files. Use [cyan]pyclean fix[/cyan] to auto-fix.

    Examples:

      [dim]# Lint the current directory[/dim]
      pyclean lint

      [dim]# Lint with specific rules[/dim]
      pyclean lint --select E,F,I
    """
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

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
        transient=True,
        disable=output_json or quiet,
    ) as progress:
        task = progress.add_task(f"Linting {len(target_files)} file(s)…", total=len(target_files))
        for f in target_files:
            progress.update(task, description=f"Linting [cyan]{f.name}[/cyan]…")
            results.append(analyzer.lint(f))
            progress.advance(task)

    if output_json:
        total_issues = sum(r.issue_count for r in results)
        print(json.dumps({
            "version": "0.3.0",
            "command": "lint",
            "status": "success" if total_issues == 0 else "warning",
            "results": [r.model_dump(mode="json") for r in results],
            "stats": {"files": len(results), "issues": total_issues},
        }, indent=2, default=str))
        raise typer.Exit(1 if total_issues else 0)

    _render(results, quiet)
    total = sum(r.issue_count for r in results)
    raise typer.Exit(1 if total else 0)


def _render(results: list[AnalysisResult], quiet: bool) -> None:
    all_diagnostics = [d for r in results for d in r.diagnostics]

    if not all_diagnostics:
        if not quiet:
            console.print(Panel(
                "[bold green]✅ No lint issues found![/bold green]",
                border_style="green", padding=(0, 2),
            ))
        return

    table = Table(show_header=True, header_style="bold", border_style="dim", expand=True)
    table.add_column("File", style="cyan", no_wrap=True)
    table.add_column("Line", justify="right", style="dim")
    table.add_column("Rule", style="bold yellow", no_wrap=True)
    table.add_column("Message")
    table.add_column("Fix", justify="center")

    for d in all_diagnostics:
        style = _SEVERITY_STYLE.get(d.severity, "")
        table.add_row(
            str(d.file.name) if d.file else "—",
            str(d.line) if d.line else "—",
            f"[{style}]{d.rule}[/{style}]",
            d.message,
            "✓" if (d.fix and d.fix.is_auto_fixable) else "",
        )

    console.print(table)
    console.print(
        f"\n[dim]Found [bold]{len(all_diagnostics)}[/bold] issue(s). "
        f"Run [cyan]pyclean fix[/cyan] to auto-fix eligible issues.[/dim]"
    )
