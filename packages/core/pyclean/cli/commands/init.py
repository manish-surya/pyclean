"""pyclean init — initialize PyClean configuration in the current project."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.panel import Panel
from rich.prompt import Confirm, Prompt

from pyclean.cli.console import console

app = typer.Typer(help="Initialize PyClean config in the current project.", rich_markup_mode="rich")

_DEFAULT_CONFIG = """\
[tool.pyclean]
line-length = 88
target-python = "{python_version}"
formatter = "auto"

# Ruff rule selection (empty = Ruff defaults)
# ruff-select = ["E", "F", "I", "UP", "B"]
# ruff-ignore = []
"""


@app.callback(invoke_without_command=True)
def init(
    path: Path = typer.Argument(Path("."), help="Project root."),
    python_version: str = typer.Option("3.10", "--python", "-p", help="Target Python version."),
    line_length: int = typer.Option(88, "--line-length", "-l", help="Line length."),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite existing config."),
    non_interactive: bool = typer.Option(False, "--yes", "-y", help="Accept all defaults."),
) -> None:
    """
    [bold]Initialize[/bold] PyClean in your project.

    Adds a [cyan][tool.pyclean][/cyan] section to [cyan]pyproject.toml[/cyan].
    Creates the file if it doesn't exist yet.

    Examples:

      [dim]# Interactive setup[/dim]
      pyclean init

      [dim]# Non-interactive with defaults[/dim]
      pyclean init --yes
    """
    pyproject = path / "pyproject.toml"

    if not non_interactive:
        console.print(Panel(
            "[bold]PyClean Init[/bold]\nSet up PyClean for this project.",
            border_style="blue", padding=(0, 2),
        ))
        console.print()

        python_version = Prompt.ask(
            "  Target Python version", default=python_version
        )
        line_length = int(Prompt.ask("  Line length", default=str(line_length)))

    config_block = _DEFAULT_CONFIG.format(python_version=python_version).replace(
        'line-length = 88', f'line-length = {line_length}'
    )

    if pyproject.exists():
        content = pyproject.read_text(encoding="utf-8")
        if "[tool.pyclean]" in content:
            if not force:
                if not non_interactive and Confirm.ask(
                    "  [tool.pyclean] already exists. Overwrite?", default=False
                ):
                    pass
                elif not non_interactive:
                    console.print("[dim]Skipped — config already exists. Use --force to overwrite.[/dim]")
                    raise typer.Exit(0)
            # Remove existing section and rewrite
            import re
            content = re.sub(
                r"\[tool\.pyclean\].*?(?=\n\[|\Z)", "", content, flags=re.DOTALL
            ).rstrip() + "\n"

        pyproject.write_text(content + "\n" + config_block, encoding="utf-8")
    else:
        pyproject.write_text(
            "[build-system]\n"
            'requires = ["hatchling"]\n'
            'build-backend = "hatchling.build"\n\n'
            + config_block,
            encoding="utf-8",
        )

    console.print(Panel(
        f"[bold green]✅ PyClean configured![/bold green]\n"
        f"[dim]Config written to [cyan]{pyproject}[/cyan][/dim]\n\n"
        f"[dim]Next steps:[/dim]\n"
        f"  [cyan]pyclean doctor[/cyan]   — verify your environment\n"
        f"  [cyan]pyclean clean[/cyan]    — format and fix your code\n"
        f"  [cyan]pyclean lint[/cyan]     — check for lint issues",
        border_style="green", padding=(0, 2),
    ))
