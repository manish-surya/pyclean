"""JSON report formatter."""

from __future__ import annotations

import json

from pyclean.models.report import FullReport


def format_json(report: FullReport, indent: int = 2) -> str:
    """Render a FullReport as a JSON string."""
    data = report.to_dict()

    # Enrich with raw section data where available
    for section_dict in data["sections"]:
        name = section_dict["name"]
        raw = getattr(report, name, None)
        if raw is None:
            continue

        if name == "health":
            section_dict["categories"] = [
                {
                    "name": cat.name,
                    "score": cat.score,
                    "label": cat.label,
                    "weight": cat.weight,
                }
                for cat in raw.categories
            ]
            section_dict["recommendations"] = raw.recommendations

        elif name == "security":
            section_dict["files_scanned"] = raw.files_scanned
            section_dict["issues"] = [
                {
                    "test_id": i.test_id,
                    "test_name": i.test_name,
                    "severity": i.severity,
                    "confidence": i.confidence,
                    "message": i.message,
                    "filename": i.filename,
                    "line_number": i.line_number,
                }
                for i in raw.issues
            ]

        elif name == "deadcode":
            section_dict["items"] = [
                {
                    "name": item.name,
                    "kind": item.kind,
                    "filename": item.filename,
                    "line_number": item.line_number,
                    "confidence": item.confidence,
                }
                for item in raw.items
            ]

        elif name == "coverage":
            section_dict["total_pct"] = raw.total_pct
            section_dict["threshold"] = raw.threshold
            section_dict["files"] = [
                {
                    "filename": f.filename,
                    "coverage_pct": f.coverage_pct,
                    "executed_lines": f.executed_lines,
                    "missing_lines": f.missing_lines,
                    "missing_line_numbers": f.missing_line_numbers,
                }
                for f in raw.files
            ]

        elif name == "testing":
            section_dict["total"] = raw.total
            section_dict["passed_count"] = len(raw.passed)
            section_dict["failed_count"] = len(raw.failed)
            section_dict["skipped_count"] = len(raw.skipped)
            section_dict["duration_s"] = raw.duration_s
            section_dict["failures"] = [
                {"node_id": r.node_id, "message": r.message}
                for r in raw.failed
            ]

    return json.dumps(data, indent=indent, default=str)
