"""Markdown report formatter."""

from __future__ import annotations

from pyclean.models.report import FullReport


def format_markdown(report: FullReport) -> str:
    """Render a FullReport as a Markdown document."""
    lines: list[str] = []
    ts = report.generated_at.strftime("%Y-%m-%d %H:%M:%S")

    lines += [
        f"# PyClean Report — {report.project_name}",
        "",
        f"Generated: {ts}  |  PyClean {report.pyclean_version}",
        "",
    ]

    # Overall status badge
    status = "✅ PASSED" if report.overall_passed else "❌ FAILED"
    score_str = (
        f"  |  Score: **{report.overall_score:.0f}/100**"
        if report.overall_score is not None
        else ""
    )
    lines += [
        f"## Overall: {status}{score_str}",
        "",
    ]

    if report.failed_sections:
        lines.append("### Failed Sections")
        for s in report.failed_sections:
            lines.append(f"- **{s.title}**: {s.summary}")
        lines.append("")

    # Section table
    lines += [
        "## Summary",
        "",
        "| Section | Status | Score | Summary |",
        "|---------|--------|-------|---------|",
    ]
    for s in report.sections:
        icon = "✅" if s.passed else "❌"
        score_cell = f"{s.score:.0f}/100" if s.score is not None else "—"
        summary = s.summary.replace("|", "\\|")
        lines.append(f"| {s.title} | {icon} | {score_cell} | {summary} |")
    lines.append("")

    # Per-section details
    for s in report.sections:
        icon = "✅" if s.passed else "❌"
        lines += [f"## {icon} {s.title}", ""]

        if s.error:
            lines += [f"> ⚠️ Tool unavailable: {s.error}", ""]
            continue

        lines += [f"**Status:** {'Passed' if s.passed else 'Failed'}  |  **Time:** {s.duration_s:.2f}s", ""]

        # Health details
        if s.name == "health" and report.health is not None:
            h = report.health
            lines += [f"**Overall Score:** {h.overall_score:.0f}/100", ""]
            lines += [
                "| Category | Score | Grade |",
                "|----------|-------|-------|",
            ]
            for cat in h.categories:
                lines.append(f"| {cat.name.replace('_', ' ').title()} | {cat.score:.0f} | {cat.label} |")
            lines.append("")
            if h.recommendations:
                lines.append("**Recommendations:**")
                for rec in h.recommendations:
                    lines.append(f"- {rec}")
                lines.append("")

        # Security details
        elif s.name == "security" and report.security is not None:
            sec = report.security
            lines.append(f"**Files scanned:** {sec.files_scanned}  |  **Issues:** {len(sec.issues)}")
            lines.append("")
            if sec.issues:
                lines += [
                    "| Severity | Confidence | Rule | Message | Location |",
                    "|----------|-----------|------|---------|----------|",
                ]
                for issue in sorted(sec.issues, key=lambda i: -i.severity_rank):
                    msg = issue.message[:60].replace("|", "\\|")
                    lines.append(
                        f"| {issue.severity} | {issue.confidence} | {issue.test_id} | {msg} | {issue.location} |"
                    )
                lines.append("")

        # Dead code details
        elif s.name == "deadcode" and report.deadcode is not None:
            dc = report.deadcode
            lines.append(f"**Items found:** {len(dc.items)}  |  **High confidence:** {len(dc.high_confidence)}")
            lines.append("")
            if dc.items:
                lines += [
                    "| Kind | Name | Confidence | Location |",
                    "|------|------|-----------|----------|",
                ]
                for item in sorted(dc.items, key=lambda i: -i.confidence):
                    lines.append(
                        f"| {item.kind} | `{item.name}` | {item.confidence}% | {item.location} |"
                    )
                lines.append("")

        # Coverage details
        elif s.name == "coverage" and report.coverage is not None:
            cov = report.coverage
            lines.append(
                f"**Total coverage:** {cov.total_pct:.1f}%"
                + (f"  |  **Threshold:** {cov.threshold:.0f}%" if cov.threshold > 0 else "")
            )
            lines.append("")
            if cov.files:
                lines += [
                    "| File | Coverage | Missing Lines |",
                    "|------|----------|--------------|",
                ]
                for f in sorted(cov.files, key=lambda x: x.coverage_pct):
                    missing = ", ".join(str(n) for n in f.missing_line_numbers[:10])
                    if len(f.missing_line_numbers) > 10:
                        missing += f", … (+{len(f.missing_line_numbers) - 10})"
                    lines.append(f"| `{f.filename}` | {f.coverage_pct:.1f}% | {missing or '—'} |")
                lines.append("")

        # Testing details
        elif s.name == "testing" and report.testing is not None:
            t = report.testing
            lines.append(
                f"**Total:** {t.total}  |  "
                f"**Passed:** {len(t.passed)}  |  "
                f"**Failed:** {len(t.failed)}  |  "
                f"**Skipped:** {len(t.skipped)}  |  "
                f"**Duration:** {t.duration_s:.2f}s"
            )
            lines.append("")
            if t.failed:
                lines.append("**Failures:**")
                for r in t.failed:
                    lines.append(f"- `{r.short_id}`" + (f": {r.message}" if r.message else ""))
                lines.append("")

    lines += [
        "---",
        f"*Generated by [PyClean](https://github.com/manish-surya/pyclean) v{report.pyclean_version}*",
    ]

    return "\n".join(lines)
