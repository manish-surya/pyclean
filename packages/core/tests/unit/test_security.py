"""Unit tests for security models and VultureIntegration parsing."""

from __future__ import annotations

import pytest
from pathlib import Path

from pyclean.models.security import SecurityIssue, SecurityReport


class TestSecurityIssue:
    def _issue(self, severity="HIGH", confidence="HIGH"):
        return SecurityIssue(
            test_id="B101",
            test_name="assert_used",
            severity=severity,
            confidence=confidence,
            message="Use of assert detected.",
            filename="tests/test_foo.py",
            line_number=42,
        )

    def test_severity_rank_high(self):
        assert self._issue("HIGH").severity_rank == 3

    def test_severity_rank_medium(self):
        assert self._issue("MEDIUM").severity_rank == 2

    def test_severity_rank_low(self):
        assert self._issue("LOW").severity_rank == 1

    def test_severity_color_high(self):
        assert "red" in self._issue("HIGH").severity_color

    def test_severity_color_medium(self):
        assert "yellow" in self._issue("MEDIUM").severity_color

    def test_location(self):
        issue = self._issue()
        assert issue.location == "tests/test_foo.py:42"


class TestSecurityReport:
    def _report(self, issues):
        return SecurityReport(issues=issues, files_scanned=3, project_root=Path("/tmp"))

    def _issue(self, severity):
        return SecurityIssue(
            test_id="B101", test_name="x", severity=severity,
            confidence="HIGH", message="msg", filename="f.py", line_number=1,
        )

    def test_high_filter(self):
        r = self._report([self._issue("HIGH"), self._issue("MEDIUM"), self._issue("LOW")])
        assert len(r.high) == 1

    def test_medium_filter(self):
        r = self._report([self._issue("HIGH"), self._issue("MEDIUM")])
        assert len(r.medium) == 1

    def test_low_filter(self):
        r = self._report([self._issue("LOW"), self._issue("LOW")])
        assert len(r.low) == 2

    def test_passed_no_high_or_medium(self):
        r = self._report([self._issue("LOW")])
        assert r.passed is True

    def test_passed_false_when_high(self):
        r = self._report([self._issue("HIGH")])
        assert r.passed is False

    def test_passed_false_when_medium(self):
        r = self._report([self._issue("MEDIUM")])
        assert r.passed is False

    def test_summary_clean(self):
        r = self._report([])
        assert "No security issues" in r.summary

    def test_summary_with_issues(self):
        r = self._report([self._issue("HIGH"), self._issue("LOW")])
        assert "HIGH: 1" in r.summary
        assert "LOW: 1" in r.summary

    def test_unavailable_report(self):
        r = SecurityReport(tool_available=False)
        assert "not installed" in r.summary


class TestBanditIntegrationUnavailable:
    def test_scan_returns_unavailable_report(self, tmp_path):
        from pyclean.integrations.bandit import BanditIntegration
        from pyclean.utils.subprocess import RunResult

        integration = BanditIntegration()
        # Make bandit --version fail
        from unittest.mock import patch
        with patch.object(integration._runner, "run",
                          return_value=RunResult(exit_code=1, stdout="", stderr="")):
            report = integration.scan(tmp_path)

        assert report.tool_available is False
        assert report.error is not None

    def test_scan_parses_bandit_json(self, tmp_path):
        import json
        from pyclean.integrations.bandit import BanditIntegration
        from pyclean.utils.subprocess import RunResult
        from unittest.mock import patch

        bandit_output = json.dumps({
            "results": [
                {
                    "test_id": "B101",
                    "test_name": "assert_used",
                    "issue_severity": "MEDIUM",
                    "issue_confidence": "HIGH",
                    "issue_text": "Use of assert detected.",
                    "filename": str(tmp_path / "foo.py"),
                    "line_number": 5,
                    "col_offset": 0,
                    "code": "assert x == 1",
                }
            ],
            "metrics": {str(tmp_path / "foo.py"): {}, "_totals": {}},
        })

        integration = BanditIntegration()

        def fake_run(cmd):
            if "--version" in cmd:
                return RunResult(exit_code=0, stdout="bandit 1.7.5", stderr="")
            return RunResult(exit_code=1, stdout=bandit_output, stderr="")

        with patch.object(integration._runner, "run", side_effect=fake_run):
            report = integration.scan(tmp_path)

        assert report.tool_available is True
        assert len(report.issues) == 1
        assert report.issues[0].test_id == "B101"
        assert report.issues[0].severity == "MEDIUM"
