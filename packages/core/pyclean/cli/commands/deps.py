"""pyclean deps — analyse project dependencies."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich import box
from rich.panel import Panel
from rich.table import Table

from pyclean.cli.console import console
from pyclean.engine.deps import DepsEngine, DepsReport

app = typer.Typer(
    help="Analyse project dependencies — versions, outdated, unused.",
    rich_markup_mode="rich",
)


def deps(
    path: Path = typer.Argument(Path("."), help="Project root."),
    outdated_only: bool = typer.Option(
        False, "--outdated", "-o", help="Show only outdated packages."
    ),
    output_json: bool = typer.Option(False, "--json"),
    quiet: bool = typer.Option(False, "--quiet", "-q"),
) -> None:
    """
    [bold]Analyse[/bold] project dependencies.

    Reads [cyan]pyproject.toml[/cyan] or [cyan]requirements.txt[/cyan],
    checks pip for installed and latest versions, and detects unused imports.

    Examples:

      [dim]# Show all dependencies[/dim]
      pyclean deps

      [dim]# Show only outdated packages[/dim]
      pyclean deps --outdated
    """
    root = path if path.is_dir() else path.parent
    engine = DepsEngine()

    with console.status("[bold]Analysing dependencies…[/bold]"):
        report = engine.run(root)

    if output_json:
        _output_json(report)
        raise typer.Exit(1 if report.outdated else 0)

    _render(report, outdated_only=outdated_only, quiet=quiet)
    raise typer.Exit(1 if report.outdated else 0)


# ── Rendering ─────────────────────────────────────────────────────────────────

_STATUS_STYLE = {
    "up-to-date": "bold green",
    "outdated": "bold red",
    "unknown": "dim",
    "unpinned": "yellow",
}

_STATUS_ICON = {
    "up-to-date": "✓",
    "outdated": "↑",
    "unknown": "?",
    "unpinned": "~",
}


def _render(report: DepsReport, outdated_only: bool, quiet: bool) -> None:
    deps_to_show = report.outdated if outdated_only else report.dependencies

    if not deps_to_show:
        console.print(
            Panel(
                "[bold green]✅ No dependencies found (or all up-to-date)![/bold green]"
                if outdated_only
                else "[dim]No dependencies declared.[/dim]",
                border_style="green" if outdated_only else "dim",
                padding=(0, 2),
            )
        )
        return

    # Main deps table
    table = Table(
        show_header=True,
        header_style="bold dim",
        border_style="dim",
        box=box.SIMPLE_HEAD,
        expand=True,
    )
    table.add_column("Package", min_width=20)
    table.add_column("Declared", style="dim")
    table.add_column("Installed", min_width=10)
    table.add_column("Latest", min_width=10)
    table.add_column("Status", min_width=12)
    table.add_column("Dev", justify="center")

    for dep in deps_to_show:
        style = _STATUS_STYLE.get(dep.status, "")
        icon = _STATUS_ICON.get(dep.status, "")
        latest = dep.latest_version or ("—" if dep.status != "unknown" else "?")
        installed = dep.installed_version or "—"

        table.add_row(
            dep.name,
            dep.declared_version or "—",
            installed,
            f"[{style}]{latest}[/{style}]" if dep.status == "outdated" else latest,
            f"[{style}]{icon} {dep.status}[/{style}]",
            "✓" if dep.is_dev else "",
        )

    console.print()
    console.print(
        f"[bold]Dependencies[/bold]  [dim]({report.source})[/dim]"
    )
    console.print(table)

    # Summary line
    if not quiet:
        console.print(f"[dim]  {report.summary}[/dim]")

    # Unused imports
    if report.unused_imports and not quiet:
        console.print()
        unused_str = ", ".join(f"[cyan]{m}[/cyan]" for m in report.unused_imports[:10])
        suffix = f" … and {len(report.unused_imports) - 10} more" if len(report.unused_imports) > 10 else ""
        console.print(
            Panel(
                f"[bold yellow]⚠ Unused imports detected:[/bold yellow] {unused_str}{suffix}\n"
                "[dim]  Run [cyan]pyclean fix --select F401[/cyan] to remove them.[/dim]",
                border_style="yellow",
                padding=(0, 2),
            )
        )

    # Outdated summary
    if report.outdated and not quiet:
        console.print()
        pkg_list = " ".join(
            f"{d.name}>={d.latest_version}" for d in report.outdated[:5]
        )
        console.print(
            Panel(
                f"[bold red]↑ {len(report.outdated)} package(s) outdated.[/bold red]\n"
                f"[dim]  Upgrade: [cyan]pip install --upgrade {pkg_list}[/cyan][/dim]",
                border_style="red",
                padding=(0, 2),
            )
        )


def _output_json(report: DepsReport) -> None:
    print(json.dumps({
        "source": report.source,
        "summary": report.summary,
        "dependencies": [
            {
                "name": d.name,
                "declared_version": d.declared_version,
                "installed_version": d.installed_version,
                "latest_version": d.latest_version,
                "status": d.status,
                "is_dev": d.is_dev,
            }
            for d in report.dependencies
        ],
        "outdated_count": len(report.outdated),
        "unused_imports": report.unused_imports,
    }, indent=2, default=str))
