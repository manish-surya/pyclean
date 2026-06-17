"""Terminal (Rich) report formatter."""

from __future__ import annotations

from pyclean.cli.console import console
from pyclean.models.report import FullReport


def format_terminal(report: FullReport) -> None:
    """Render a FullReport to the terminal using Rich."""
    from rich import box
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text

    ts = report.generated_at.strftime("%Y-%m-%d %H:%M:%S")

    # ── Header ───────────────────────────────────────────────────────────────
    status_style = "bold green" if report.overall_passed else "bold red"
    status_text = "✅ PASSED" if report.overall_passed else "❌ FAILED"
    score_str = (
        f"  Score: [bold cyan]{report.overall_score:.0f}/100[/bold cyan]"
        if report.overall_score is not None
        else ""
    )

    console.print()
    console.print(
        Panel(
            f"[bold]PyClean Report[/bold] — [cyan]{report.project_name}[/cyan]\n"
            f"[dim]{ts}  ·  PyClean v{report.pyclean_version}[/dim]\n\n"
            f"[{status_style}]{status_text}[/{status_style}]{score_str}",
            border_style="blue",
        )
    )

    # ── Summary table ────────────────────────────────────────────────────────
    summary = Table(
        show_header=True,
        header_style="bold dim",
        border_style="dim",
        box=box.SIMPLE_HEAD,
        expand=True,
    )
    summary.add_column("Section", min_width=14)
    summary.add_column("Status", min_width=8, justify="center")
    summary.add_column("Score", min_width=8, justify="right")
    summary.add_column("Summary")
    summary.add_column("Time", min_width=7, justify="right")

    for s in report.sections:
        icon = "[green]✅[/green]" if s.passed else "[red]❌[/red]"
        score_cell = f"{s.score:.0f}/100" if s.score is not None else "[dim]—[/dim]"
        summary.add_row(
            f"[bold]{s.title}[/bold]",
            icon,
            score_cell,
            s.summary,
            f"[dim]{s.duration_s:.2f}s[/dim]",
        )

    console.print(summary)

    # ── Per-section details ──────────────────────────────────────────────────
    for s in report.sections:
        _render_section(s, report)

    console.print()


def _render_section(s, report: FullReport) -> None:
    from rich import box
    from rich.panel import Panel
    from rich.table import Table

    icon = "✅" if s.passed else "❌"
    border = "green" if s.passed else "red"

    if s.error:
        console.print(
            Panel(
                f"[yellow]⚠️ Tool unavailable:[/yellow] {s.error}",
                title=f"{icon} {s.title}",
                border_style="yellow",
            )
        )
        return

    if s.name == "health" and report.health is not None:
        h = report.health
        tbl = Table(show_header=True, header_style="bold dim", border_style="dim", box=box.SIMPLE_HEAD)
        tbl.add_column("Category", min_width=16)
        tbl.add_column("Score", justify="right", min_width=6)
        tbl.add_column("Grade", min_width=12)
        tbl.add_column("Bar")
        for cat in h.categories:
            bar = "█" * int(cat.score / 5) + "░" * (20 - int(cat.score / 5))
            color = cat.color
            tbl.add_row(
                cat.name.replace("_", " ").title(),
                f"[{color}]{cat.score:.0f}[/{color}]",
                f"[{color}]{cat.label}[/{color}]",
                f"[{color}]{bar}[/{color}]",
            )
        recs = ""
        if h.recommendations:
            recs = "\n[dim]Recommendations:[/dim]\n" + "\n".join(
                f"  • {r}" for r in h.recommendations
            )
        console.print(
            Panel(
                f"Overall Score: [bold cyan]{h.overall_score:.0f}/100[/bold cyan]\n"
                + str(tbl)
                + recs,
                title=f"{icon} {s.title}",
                border_style=border,
            )
        )

    elif s.name == "security" and report.security is not None:
        sec = report.security
        if not sec.issues:
            console.print(
                Panel("[green]No security issues found ✓[/green]", title=f"{icon} {s.title}", border_style=border)
            )
        else:
            tbl = Table(show_header=True, header_style="bold dim", border_style="dim", box=box.SIMPLE_HEAD)
            tbl.add_column("Severity", min_width=8)
            tbl.add_column("Rule", min_width=6)
            tbl.add_column("Message")
            tbl.add_column("Location", min_width=20)
            for issue in sorted(sec.issues, key=lambda i: -i.severity_rank):
                tbl.add_row(
                    f"[{issue.severity_color}]{issue.severity}[/{issue.severity_color}]",
                    issue.test_id,
                    issue.message[:60],
                    f"[dim]{issue.location}[/dim]",
                )
            console.print(
                Panel(
                    f"Files scanned: {sec.files_scanned}\n" + str(tbl),
                    title=f"{icon} {s.title}",
                    border_style=border,
                )
            )

    elif s.name == "deadcode" and report.deadcode is not None:
        dc = report.deadcode
        if not dc.items:
            console.print(
                Panel("[green]No dead code detected ✓[/green]", title=f"{icon} {s.title}", border_style=border)
            )
        else:
            tbl = Table(show_header=True, header_style="bold dim", border_style="dim", box=box.SIMPLE_HEAD)
            tbl.add_column("Kind", min_width=10)
            tbl.add_column("Name")
            tbl.add_column("Confidence", justify="right", min_width=10)
            tbl.add_column("Location", min_width=20)
            for item in sorted(dc.items, key=lambda i: -i.confidence):
                tbl.add_row(
                    item.kind,
                    f"[bold]{item.name}[/bold]",
                    f"[{item.confidence_color}]{item.confidence}%[/{item.confidence_color}]",
                    f"[dim]{item.location}[/dim]",
                )
            console.print(
                Panel(
                    f"{len(dc.items)} items  ({len(dc.high_confidence)} high confidence)\n" + str(tbl),
                    title=f"{icon} {s.title}",
                    border_style=border,
                )
            )

    elif s.name == "coverage" and report.coverage is not None:
        cov = report.coverage
        tbl = Table(show_header=True, header_style="bold dim", border_style="dim", box=box.SIMPLE_HEAD)
        tbl.add_column("File")
        tbl.add_column("Coverage", justify="right", min_width=10)
        tbl.add_column("Bar")
        tbl.add_column("Missing", min_width=8, justify="right")
        for f in sorted(cov.files, key=lambda x: x.coverage_pct):
            color = "green" if f.coverage_pct >= 80 else ("yellow" if f.coverage_pct >= 50 else "red")
            tbl.add_row(
                f"[dim]{f.filename}[/dim]",
                f"[{color}]{f.coverage_pct:.1f}%[/{color}]",
                f"[{color}]{f.bar}[/{color}]",
                str(f.missing_lines),
            )
        threshold_note = (
            f"  Threshold: {cov.threshold:.0f}%  {'✓' if cov.passed else '✗'}"
            if cov.threshold > 0
            else ""
        )
        console.print(
            Panel(
                f"Total: [bold cyan]{cov.total_pct:.1f}%[/bold cyan]{threshold_note}\n" + str(tbl),
                title=f"{icon} {s.title}",
                border_style=border,
            )
        )

    elif s.name == "testing" and report.testing is not None:
        t = report.testing
        summary_line = (
            f"[green]{len(t.passed)} passed[/green]  "
            f"[red]{len(t.failed)} failed[/red]  "
            f"[dim]{len(t.skipped)} skipped[/dim]  "
            f"[dim]{t.duration_s:.2f}s[/dim]"
        )
        body = summary_line
        if t.failed:
            body += "\n\n[bold red]Failures:[/bold red]"
            for r in t.failed:
                msg = f": {r.message}" if r.message else ""
                body += f"\n  [red]✗[/red] {r.short_id}{msg}"
        console.print(
            Panel(body, title=f"{icon} {s.title}", border_style=border)
        )
