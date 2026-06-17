"""pyclean doctor — Flutter Doctor-style environment check."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.text import Text

from pyclean.cli.console import console
from pyclean.engine.doctor import CheckStatus, DoctorEngine

app = typer.Typer(help="Check development environment health.", rich_markup_mode="rich")

_STATUS_ICON = {
    CheckStatus.OK: ("[bold green]✅[/bold green]", "green"),
    CheckStatus.WARNING: ("[bold yellow]⚠️ [/bold yellow]", "yellow"),
    CheckStatus.ERROR: ("[bold red]❌[/bold red]", "red"),
    CheckStatus.MISSING: ("[dim]○ [/dim]", "dim"),
}


@app.callback(invoke_without_command=True)
def doctor(
    path: Path = typer.Argument(Path("."), help="Project root to check."),
    fix: bool = typer.Option(False, "--fix", help="Auto-install missing tools (pip-based)."),
) -> None:
    """
    [bold]Check your development environment.[/bold]

    Verifies Python, virtual environment, and all required/optional tools.
    Suggests fixes for anything missing.

    Examples:

      [dim]# Check environment[/dim]
      pyclean doctor

      [dim]# Check and auto-fix (install missing pip packages)[/dim]
      pyclean doctor --fix
    """
    console.print()
    console.print(
        Panel(
            "[bold]PyClean Doctor[/bold]  ·  Environment Report",
            border_style="blue",
            padding=(0, 2),
        )
    )
    console.print()

    engine = DoctorEngine()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        transient=True,
    ) as progress:
        progress.add_task("Running environment checks…")
        report = engine.run(path)

    # Group checks
    groups = {
        "Runtime": ["Python", "Virtual Environment", "pip", "uv"],
        "Quality Tools": ["ruff", "black", "ty", "bandit", "vulture", "coverage", "pytest"],
        "Project": ["Git", "PyClean config"],
    }

    for group_name, check_names in groups.items():
        console.print(f"  [bold dim]{group_name}[/bold dim]")
        for name in check_names:
            check = next((c for c in report.checks if c.name.lower() == name.lower()), None)
            if not check:
                continue

            icon, _ = _STATUS_ICON[check.status]
            parts: list[str] = [f"  {icon}  [bold]{check.name:<22}[/bold]"]

            if check.version:
                parts.append(f"[dim]{check.version:<12}[/dim]")
            if check.path:
                parts.append(f"[dim]{check.path}[/dim]")
            if check.detail and not check.path:
                parts.append(f"[dim]{check.detail}[/dim]")

            console.print("".join(parts))

            if check.fix_hint:
                console.print(f"         [dim]→ {check.fix_hint}[/dim]")

        console.print()

    # Summary
    n_errors = len(report.errors)
    n_warn = len(report.warnings)
    n_missing = len(report.missing)

    if report.is_healthy:
        console.print(
            Panel(
                "[bold green]✅ Environment is healthy![/bold green]",
                border_style="green",
                padding=(0, 2),
            )
        )
    else:
        parts = []
        if n_errors:
            parts.append(f"[bold red]{n_errors} error(s)[/bold red]")
        if n_warn:
            parts.append(f"[yellow]{n_warn} warning(s)[/yellow]")
        if n_missing:
            parts.append(f"[dim]{n_missing} optional tool(s) missing[/dim]")

        console.print(
            Panel(
                "  ".join(parts) + "\n"
                "[dim]Run [cyan]pyclean doctor --fix[/cyan] to auto-install missing tools.[/dim]",
                border_style="yellow" if not n_errors else "red",
                padding=(0, 2),
            )
        )

    if fix:
        _auto_fix(report)

    raise typer.Exit(0 if report.is_healthy else 1)


def _auto_fix(report) -> None:
    """Install missing pip-installable tools."""
    from pyclean.utils.python_env import resolve_python
    from pyclean.utils.subprocess import SafeRunner

    python = resolve_python()
    runner = SafeRunner()
    fixed_any = False

    for check in report.missing + report.errors:
        if check.fix_hint and check.fix_hint.startswith("pip install"):
            pkg = check.fix_hint.replace("pip install", "").strip()
            console.print(f"[dim]Installing {pkg}…[/dim]")
            result = runner.run([python, "-m", "pip", "install", pkg])
            if result.success:
                console.print(f"[green]✅ Installed {pkg}[/green]")
                fixed_any = True
            else:
                console.print(f"[red]❌ Failed to install {pkg}: {result.stderr.strip()}[/red]")

    if fixed_any:
        console.print("\n[dim]Re-run [cyan]pyclean doctor[/cyan] to verify.[/dim]")
