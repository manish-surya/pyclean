"""
pyclean review — interactive diff review for proposed changes.

The "signature feature": review each fix one-by-one like a Git diff,
with accept / reject / undo / explain / copy-patch actions.
"""

from __future__ import annotations

import difflib
from pathlib import Path

import typer
from rich import box
from rich.columns import Columns
from rich.console import Group
from rich.panel import Panel
from rich.rule import Rule
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from pyclean.cli.console import console, err_console
from pyclean.config import load_config
from pyclean.engine.analyzer import AnalyzerEngine
from pyclean.models.review import Change, ChangeStatus, ReviewSession

app = typer.Typer(
    help="Interactively review proposed changes before applying them.",
    rich_markup_mode="rich",
)


def review(
    path: Path = typer.Argument(Path("."), help="File or directory to review."),
    select: str | None = typer.Option(
        None, "--select", help="Ruff rule codes to review (comma-separated)."
    ),
    ignore: str | None = typer.Option(
        None, "--ignore", help="Ruff rule codes to skip."
    ),
    auto_accept: bool = typer.Option(
        False, "--auto-accept", help="Accept all fixable changes without prompting."
    ),
    quiet: bool = typer.Option(False, "--quiet", "-q"),
) -> None:
    """
    [bold]Interactively review[/bold] proposed changes before applying.

    Shows each fix as a diff. You choose what to accept:

      [cyan]a[/cyan]  Accept this change
      [cyan]r[/cyan]  Reject this change
      [cyan]A[/cyan]  Accept ALL remaining
      [cyan]R[/cyan]  Reject ALL remaining
      [cyan]u[/cyan]  Undo last decision
      [cyan]e[/cyan]  Explain this rule (opens docs URL)
      [cyan]q[/cyan]  Quit and apply accepted changes

    Example:

      [dim]pyclean review src/[/dim]
    """
    config = load_config(path if path.is_dir() else path.parent)
    if select:
        config.ruff_select = [r.strip() for r in select.split(",")]
    if ignore:
        config.ruff_ignore = [r.strip() for r in ignore.split(",")]

    analyzer = AnalyzerEngine(config)

    from pyclean.utils.fs import collect_python_files
    files = collect_python_files(path, config.exclude)

    if not files:
        console.print("[dim]No Python files found.[/dim]")
        raise typer.Exit(0)

    # Gather all fixable diagnostics
    all_diagnostics = []
    file_contents: dict[Path, str] = {}

    with console.status("[bold]Scanning for fixable issues…[/bold]"):
        for f in files:
            result = analyzer.lint(f)
            fixable = [d for d in result.diagnostics if d.fix and d.fix.is_auto_fixable]
            all_diagnostics.extend(fixable)
            if fixable:
                try:
                    file_contents[f] = f.read_text(encoding="utf-8")
                except OSError:
                    pass

    session = ReviewSession.from_ruff_diagnostics(all_diagnostics)

    if not session.changes:
        console.print(
            Panel(
                "[bold green]✅ No fixable issues found![/bold green]\n"
                "[dim]Your code looks clean.[/dim]",
                border_style="green",
                padding=(0, 2),
            )
        )
        raise typer.Exit(0)

    if auto_accept:
        count = session.accept_all()
        _apply_accepted(session, file_contents)
        console.print(
            Panel(
                f"[bold green]✅ Auto-accepted and applied {count} change(s).[/bold green]",
                border_style="green",
                padding=(0, 2),
            )
        )
        raise typer.Exit(0)

    # Interactive review loop
    console.print()
    console.print(
        Panel(
            f"[bold]PyClean Interactive Review[/bold]\n"
            f"[dim]{len(session.changes)} fixable change(s) to review[/dim]\n\n"
            "[cyan]a[/cyan]=accept  [red]r[/red]=reject  "
            "[cyan]A[/cyan]=accept all  [red]R[/red]=reject all  "
            "[dim]u[/dim]=undo  [dim]e[/dim]=explain  [dim]q[/dim]=quit",
            border_style="blue",
            padding=(0, 2),
        )
    )

    while not session.is_complete:
        change = session.current()
        if change is None:
            break

        _render_change(change, session)

        try:
            key = _prompt_key()
        except (EOFError, KeyboardInterrupt):
            key = "q"

        if key == "a":
            session.accept()
            _status_line(change, "accepted")

        elif key == "r":
            session.reject()
            _status_line(change, "rejected")

        elif key == "A":
            count = session.accept_all()
            console.print(f"[bold green]✅ Accepted all {count} remaining change(s).[/bold green]")
            break

        elif key == "R":
            count = session.reject_all()
            console.print(f"[bold red]✗ Rejected all {count} remaining change(s).[/bold red]")
            break

        elif key == "u":
            undone = session.undo()
            if undone:
                console.print(f"[dim]↩  Undone: {undone.rule} at {undone.location}[/dim]")

        elif key == "e":
            _explain(change)

        elif key == "q":
            console.print("[dim]Quitting review…[/dim]")
            break

        else:
            console.print("[dim]  Unknown key. Use a/r/A/R/u/e/q[/dim]")
            continue

        # Advance to next pending (after accept/reject)
        if key in ("a", "r"):
            session.next()

    _show_summary(session)
    if session.accepted_changes:
        _apply_accepted(session, file_contents)


# ── Rendering ───────────────────────────────────────────────────────────────

def _render_change(change: Change, session: ReviewSession) -> None:
    """Render the current change as a rich diff panel."""
    stats = session.stats
    progress = (
        f"[dim]{stats['total'] - stats['pending'] + 1}/{stats['total']}[/dim]"
    )

    # Build diff display
    orig_lines = change.original.splitlines(keepends=True) if change.original else []
    new_lines = change.replacement.splitlines(keepends=True) if change.replacement else []

    if orig_lines or new_lines:
        diff = "".join(
            difflib.unified_diff(
                orig_lines, new_lines,
                fromfile="original", tofile="proposed", lineterm=""
            )
        )
        diff_display = Syntax(diff or "# (no diff available)", "diff", theme="monokai")
    else:
        diff_display = Text(
            f"  Rule {change.rule}: {change.message}\n"
            f"  (Run pyclean fix to apply this change automatically)",
            style="dim",
        )

    console.print()
    console.print(Rule(
        f"{progress} [bold]{change.rule}[/bold] — {change.location}",
        style="blue"
    ))
    console.print(
        Panel(
            Group(
                Text(f"  {change.message}", style="bold"),
                Text(f"  Tool: {change.tool}", style="dim"),
                Text(
                    f"  Docs: {change.rule_url}" if change.rule_url else "",
                    style="dim cyan",
                ),
                diff_display,
            ),
            border_style="blue",
            padding=(0, 1),
        )
    )

    # Key legend
    legend = Table.grid(padding=(0, 2))
    legend.add_row(
        "[cyan]a[/cyan] Accept",
        "[red]r[/red] Reject",
        "[cyan]A[/cyan] Accept all",
        "[red]R[/red] Reject all",
        "[dim]u[/dim] Undo",
        "[dim]e[/dim] Explain",
        "[dim]q[/dim] Quit",
    )
    console.print(legend)


def _prompt_key() -> str:
    """Read a single keypress."""
    import sys

    console.print("[bold]> [/bold]", end="")
    key = input().strip().lower()
    return key[:1] if key else ""


def _status_line(change: Change, action: str) -> None:
    style = "bold green" if action == "accepted" else "bold red"
    symbol = "✓" if action == "accepted" else "✗"
    console.print(
        f"  [{style}]{symbol} {action.capitalize()}: {change.rule} at {change.location}[/{style}]"
    )


def _explain(change: Change) -> None:
    """Print rule documentation."""
    lines = [
        f"[bold]Rule:[/bold] {change.rule}",
        f"[bold]Message:[/bold] {change.message}",
        f"[bold]Tool:[/bold] {change.tool}",
    ]
    if change.rule_url:
        lines.append(f"[bold]Docs:[/bold] [cyan underline]{change.rule_url}[/cyan underline]")
    else:
        lines.append(
            f"[bold]Docs:[/bold] [dim]https://docs.astral.sh/ruff/rules/{change.rule.lower()}/[/dim]"
        )
    console.print(Panel("\n".join(lines), title="📖 Rule Documentation", border_style="dim"))


def _show_summary(session: ReviewSession) -> None:
    stats = session.stats
    table = Table(
        show_header=False,
        box=box.SIMPLE,
        border_style="dim",
        padding=(0, 2),
    )
    table.add_column(style="dim")
    table.add_column(justify="right")

    table.add_row("Total changes reviewed", str(stats["total"] - stats["pending"]))
    table.add_row("Accepted", f"[bold green]{stats['accepted']}[/bold green]")
    table.add_row("Rejected", f"[bold red]{stats['rejected']}[/bold red]")
    if stats["pending"]:
        table.add_row("Skipped (still pending)", f"[dim]{stats['pending']}[/dim]")

    console.print()
    console.print(Panel(table, title="Review Summary", border_style="blue"))


def _apply_accepted(
    session: ReviewSession, file_contents: dict[Path, str]
) -> None:
    """Apply accepted changes by running pyclean fix --select on touched files."""
    if not session.accepted_changes:
        return

    # Group accepted changes by file
    files_to_fix: set[Path] = {c.file for c in session.accepted_changes}
    rules_to_apply: set[str] = {
        c.rule for c in session.accepted_changes if c.rule
    }

    if not files_to_fix:
        return

    from pyclean.config import load_config as _load
    from pyclean.engine.analyzer import AnalyzerEngine

    with console.status("[bold]Applying accepted changes…[/bold]"):
        for f in files_to_fix:
            cfg = _load(f.parent)
            if rules_to_apply:
                cfg.ruff_select = list(rules_to_apply)
            eng = AnalyzerEngine(cfg)
            eng.lint(f, fix=True)

    count = len(session.accepted_changes)
    console.print(
        Panel(
            f"[bold green]✅ Applied {count} accepted change(s) to {len(files_to_fix)} file(s).[/bold green]",
            border_style="green",
            padding=(0, 2),
        )
    )
