"""
PyClean CLI root.

All commands are registered here and forwarded to submodules.
Run `pyclean --help` for usage.
"""

from __future__ import annotations

import typer
from rich.panel import Panel

from pyclean import __version__
from pyclean.cli.console import console
from pyclean.cli.commands.clean import clean
from pyclean.cli.commands.lint import lint
from pyclean.cli.commands.fix import fix
from pyclean.cli.commands.modernize import modernize
from pyclean.cli.commands.review import review
from pyclean.cli.commands.doctor import doctor
from pyclean.cli.commands.init import init
from pyclean.cli.commands.health import health
from pyclean.cli.commands.deps import deps
from pyclean.cli.commands.security import security
from pyclean.cli.commands.deadcode import deadcode
from pyclean.cli.commands.coverage import coverage
from pyclean.cli.commands.test import test
from pyclean.cli.commands.benchmark import benchmark
from pyclean.cli.commands.profile import profile
from pyclean.cli.commands.report import report

app = typer.Typer(
    name="pyclean",
    help="The Python Code Quality Platform.",
    add_completion=True,
    rich_markup_mode="rich",
    no_args_is_help=True,
)

# Register commands directly (avoids sub-typer group issues in Typer 0.13+)
app.command("clean", help="Format and fix Python code.")(clean)
app.command("lint", help="Report lint issues without modifying code.")(lint)
app.command("fix", help="Auto-fix lint issues in place.")(fix)
app.command("modernize", help="Upgrade Python syntax to a target version.")(modernize)
app.command("review", help="Interactively review proposed changes before applying.")(review)
app.command("doctor", help="Check your Python environment.")(doctor)
app.command("init", help="Initialize PyClean config in the current project.")(init)
app.command("health", help="Show a project health dashboard with weighted scores.")(health)
app.command("deps", help="Analyse project dependencies — versions, outdated, unused.")(deps)
app.command("security", help="Scan for security vulnerabilities via Bandit.")(security)
app.command("deadcode", help="Detect dead code via Vulture.")(deadcode)
app.command("coverage", help="Measure test coverage via coverage.py.")(coverage)
app.command("test", help="Run tests via pytest with a Rich summary.")(test)
app.command("benchmark", help="Micro-benchmark Python code via timeit.")(benchmark)
app.command("profile", help="Profile a Python script via cProfile.")(profile)
app.command("report", help="Generate a comprehensive project quality report.")(report)


def _version_callback(value: bool) -> None:
    if value:
        console.print(
            Panel(
                f"[bold]PyClean[/bold] [dim]v{__version__}[/dim]\n"
                "[dim]The Python Code Quality Platform[/dim]",
                border_style="blue",
                padding=(0, 2),
            )
        )
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        None,
        "--version",
        "-V",
        callback=_version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """
    [bold]PyClean[/bold] — The Python Code Quality Platform.

    Format, lint, analyze, modernize, and maintain Python projects.
    """


if __name__ == "__main__":
    app()
