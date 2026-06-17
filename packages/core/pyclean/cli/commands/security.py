"""pyclean security — security analysis via Bandit."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer
from rich import box
from rich.panel import Panel
from rich.table import Table

from pyclean.cli.console import console
from pyclean.config import load_config
from pyclean.engine.security import SecurityEngine
from pyclean.models.security import Confidence, Severity


def security(
    path: Path = typer.Argument(Path("."), help="File or directory to scan."),
    min_severity: str = typer.Option(
        "LOW", "--min-severity", "-s",
        help="Minimum severity to report: LOW, MEDIUM, HIGH.",
    ),
    min_confidence: str = typer.Option(
        "LOW", "--min-confidence", "-c",
        help="Minimum confidence to report: LOW, MEDIUM, HIGH.",
    ),
    skip: Optional[str] = typer.Option(
        None, "--skip",
        help="Comma-separated Bandit test IDs to skip (e.g. B101,B105).",
    ),
    output_json: bool = typer.Option(False, "--json"),
    quiet: bool = typer.Option(False, "--quiet", "-q"),
) -> None:
    """
    [bold]Security scan[/bold] your Python code via Bandit.

    Detects common vulnerabilities: SQL injection, hardcoded passwords,
    use of unsafe functions, weak cryptography, and more.

    Examples:

      [dim]# Scan current directory[/dim]
      pyclean security

      [dim]# Only report HIGH severity issues[/dim]
      pyclean security --min-severity HIGH

      [dim]# Skip specific checks[/dim]
      pyclean security --skip B101,B105
    """
    target = path.resolve()
    config = load_config(target if target.is_dir() else target.parent)
    engine = SecurityEngine(config)

    sev: Severity = min_severity.upper()  # type: ignore[assignment]
    conf: Confidence = min_confidence.upper()  # type: ignore[assignment]
    skips = [s.strip() for s in skip.split(",")] if skip else None

    with console.status("[bold]Running security scan…[/bold]", spinner="dots"):
        report = engine.scan(target, min_severity=sev, min_confidence=conf, skips=skips)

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
                f"[bold red]✗ bandit not available[/bold red]\n"
                f"[dim]{report.error}[/dim]\n\n"
                "[dim]Install with: [cyan]pip install bandit[/cyan][/dim]",
                border_style="red",
                padding=(0, 2),
            )
        )
        return

    if report.error:
        console.print(Panel(f"[red]{report.error}[/red]", border_style="red"))
        return

    if not report.issues:
        console.print(
            Panel(
                "[bold green]✅ No security issues found![/bold green]\n"
                f"[dim]Scanned {report.files_scanned} file(s)[/dim]",
                border_style="green",
                padding=(0, 2),
            )
        )
        return

    # Issue table
    table = Table(
        show_header=True,
        header_style="bold dim",
        border_style="dim",
        box=box.SIMPLE_HEAD,
        expand=True,
    )
    table.add_column("ID", min_width=6)
    table.add_column("Severity", min_width=8)
    table.add_column("Confidence", min_width=10)
    table.add_column("Location", min_width=28)
    table.add_column("Issue")

    sorted_issues = sorted(report.issues, key=lambda i: (-i.severity_rank, i.filename))
    for issue in sorted_issues:
        table.add_row(
            f"[dim]{issue.test_id}[/dim]",
            f"[{issue.severity_color}]{issue.severity}[/{issue.severity_color}]",
            issue.confidence,
            f"[dim]{issue.location}[/dim]",
            issue.message,
        )

    console.print()
    console.print(f"[bold]Security Scan[/bold]  [dim]{report.project_root}[/dim]")
    console.print(table)

    if not quiet:
        console.print(f"[dim]  {report.files_scanned} file(s) scanned · {report.summary}[/dim]")

    # Summary panel
    if report.high or report.medium:
        border = "red" if report.high else "yellow"
        console.print()
        console.print(
            Panel(
                f"[bold {'red' if report.high else 'yellow'}]"
                f"⚠ {len(report.issues)} issue(s) found[/bold {'red' if report.high else 'yellow'}]  "
                f"[dim]{report.summary}[/dim]\n"
                "[dim]  Run [cyan]pyclean security --min-severity HIGH[/cyan] to focus on critical issues.[/dim]",
                border_style=border,
                padding=(0, 2),
            )
        )
    elif report.low and not quiet:
        console.print()
        console.print(
            Panel(
                f"[yellow]ℹ {len(report.low)} low-severity finding(s).[/yellow]\n"
                "[dim]  Consider reviewing these when time permits.[/dim]",
                border_style="yellow",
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
        "issues": [
            {
                "test_id": i.test_id,
                "test_name": i.test_name,
                "severity": i.severity,
                "confidence": i.confidence,
                "message": i.message,
                "filename": i.filename,
                "line_number": i.line_number,
                "code": i.code,
            }
            for i in report.issues
        ],
        "counts": {
            "high": len(report.high),
            "medium": len(report.medium),
            "low": len(report.low),
        },
    }, indent=2))
