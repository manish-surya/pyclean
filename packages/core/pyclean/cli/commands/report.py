"""pyclean report — aggregate quality report in multiple formats."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import typer

from pyclean.cli.console import console
from pyclean.engine.report import ReportEngine
from pyclean.models.report import ALL_SECTIONS, ReportFormat, SectionName


def report(
    path: Path = typer.Argument(
        Path("."),
        help="Project root to analyse.",
        exists=True,
        file_okay=False,
    ),
    fmt: ReportFormat = typer.Option(
        "terminal",
        "--format",
        "-f",
        help="Output format: terminal | markdown | html | json",
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Write report to FILE instead of stdout.",
    ),
    sections: Optional[str] = typer.Option(
        None,
        "--include",
        "-i",
        help="Comma-separated sections to include (default: all). "
             "Choices: health, security, deadcode, coverage, testing",
    ),
    exclude: Optional[str] = typer.Option(
        None,
        "--exclude",
        "-x",
        help="Comma-separated sections to exclude.",
    ),
    coverage_threshold: float = typer.Option(
        0.0,
        "--coverage-threshold",
        help="Minimum required coverage % (0 = no enforcement).",
        min=0.0,
        max=100.0,
    ),
    coverage_source: Optional[str] = typer.Option(
        None,
        "--coverage-source",
        help="Source package/dir for coverage measurement.",
    ),
    quiet: bool = typer.Option(False, "--quiet", "-q"),
) -> None:
    """
    [bold]Generate[/bold] a comprehensive project quality report.

    Runs health, security, dead-code, coverage and test checks concurrently
    and outputs the results as terminal, Markdown, HTML, or JSON.

    Examples:

      [dim]# Terminal report (default)[/dim]
      pyclean report

      [dim]# Markdown report saved to file[/dim]
      pyclean report --format markdown --output report.md

      [dim]# HTML report[/dim]
      pyclean report --format html --output report.html

      [dim]# JSON report with 80% coverage threshold[/dim]
      pyclean report --format json --coverage-threshold 80

      [dim]# Only security and dead code[/dim]
      pyclean report --include security,deadcode
    """
    # ── Resolve sections ──────────────────────────────────────────────────────
    selected: tuple[SectionName, ...] = ALL_SECTIONS

    if sections:
        parsed: list[SectionName] = []
        for name in sections.split(","):
            name = name.strip()  # type: ignore[assignment]
            if name not in ALL_SECTIONS:
                console.print(f"[red]Unknown section: {name!r}. "
                               f"Valid: {', '.join(ALL_SECTIONS)}[/red]")
                raise typer.Exit(1)
            parsed.append(name)  # type: ignore[arg-type]
        selected = tuple(parsed)

    if exclude:
        excl = {n.strip() for n in exclude.split(",")}
        selected = tuple(s for s in selected if s not in excl)

    if not selected:
        console.print("[red]No sections selected.[/red]")
        raise typer.Exit(1)

    # ── Run engines ───────────────────────────────────────────────────────────
    if not quiet and fmt == "terminal":
        console.print(
            f"\n[bold]Running report[/bold] on [cyan]{path.resolve().name}[/cyan] "
            f"([dim]{', '.join(selected)}[/dim])…\n"
        )

    engine = ReportEngine()

    with (
        console.status("Analysing project…", spinner="dots")
        if not quiet and fmt == "terminal"
        else _null()
    ):
        full_report = engine.run(
            root=path.resolve(),
            sections=selected,
            coverage_threshold=coverage_threshold,
            coverage_source=coverage_source,
        )

    # ── Format output ─────────────────────────────────────────────────────────
    content: Optional[str] = None

    if fmt == "terminal":
        if output:
            console.print("[yellow]⚠️  --output is ignored for terminal format.[/yellow]")
        from pyclean.formatters.terminal import format_terminal
        format_terminal(full_report)
    elif fmt == "markdown":
        from pyclean.formatters.markdown import format_markdown
        content = format_markdown(full_report)
    elif fmt == "html":
        from pyclean.formatters.html import format_html
        content = format_html(full_report)
    elif fmt == "json":
        from pyclean.formatters.json_fmt import format_json
        content = format_json(full_report)

    if content is not None:
        if output:
            output.write_text(content, encoding="utf-8")
            if not quiet:
                console.print(f"[green]✓[/green] Report written to [cyan]{output}[/cyan]")
        else:
            # Write directly to stdout (bypasses Rich)
            sys.stdout.write(content)
            if not content.endswith("\n"):
                sys.stdout.write("\n")

    # ── Exit code ─────────────────────────────────────────────────────────────
    raise typer.Exit(0 if full_report.overall_passed else 1)


class _null:
    """Minimal nullcontext for Python 3.10 compat."""
    def __enter__(self):
        return self
    def __exit__(self, *_):
        pass
