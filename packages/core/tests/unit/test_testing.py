"""Unit tests for TestReport model and TestEngine fallback parser."""

from __future__ import annotations

from pathlib import Path

from pyclean.models.testing import TestReport, TestResult


class TestTestResult:
    def test_short_id_full_node(self):
        r = TestResult(node_id="tests/unit/test_foo.py::TestFoo::test_bar", status="passed")
        assert r.short_id == "TestFoo::test_bar"

    def test_short_id_simple(self):
        r = TestResult(node_id="test_bar", status="passed")
        assert r.short_id == "test_bar"

    def test_status_icon_passed(self):
        assert TestResult(node_id="x", status="passed").status_icon == "✓"

    def test_status_icon_failed(self):
        assert TestResult(node_id="x", status="failed").status_icon == "✗"

    def test_status_icon_skipped(self):
        assert TestResult(node_id="x", status="skipped").status_icon == "s"

    def test_status_color_passed(self):
        assert "green" in TestResult(node_id="x", status="passed").status_color

    def test_status_color_failed(self):
        assert "red" in TestResult(node_id="x", status="failed").status_color


class TestTestReport:
    def _make(self, statuses):
        return TestReport(
            results=[TestResult(node_id=f"test_{i}", status=s) for i, s in enumerate(statuses)],
            project_root=Path("/tmp"),
            duration_s=1.23,
        )

    def test_passed_filter(self):
        r = self._make(["passed", "passed", "failed"])
        assert len(r.passed) == 2

    def test_failed_filter(self):
        r = self._make(["passed", "failed", "error"])
        assert len(r.failed) == 2  # failed + error both count

    def test_skipped_filter(self):
        r = self._make(["skipped", "xfailed", "passed"])
        assert len(r.skipped) == 2

    def test_success_true_no_failures(self):
        r = self._make(["passed", "passed", "skipped"])
        assert r.success is True

    def test_success_false_with_failure(self):
        r = self._make(["passed", "failed"])
        assert r.success is False

    def test_total(self):
        r = self._make(["passed", "passed", "failed"])
        assert r.total == 3

    def test_summary_contains_passed(self):
        r = self._make(["passed", "passed"])
        assert "passed" in r.summary.lower()

    def test_summary_contains_failed(self):
        r = self._make(["failed"])
        assert "failed" in r.summary.lower()

    def test_summary_empty(self):
        r = TestReport(tool_available=True)
        assert "0 tests" in r.summary

    def test_unavailable(self):
        r = TestReport(tool_available=False)
        assert "not installed" in r.summary
        assert r.success is False


class TestTestEngineFallbackParser:
    """Test the -v output parser used when pytest-json-report is absent."""

    def test_parses_passed_line(self):
        from pyclean.engine.testing import TestEngine
        engine = TestEngine()

        # Simulate _run_fallback by calling it directly with mocked runner
        from unittest.mock import patch, MagicMock
        from pyclean.utils.subprocess import RunResult

        fake_output = (
            "tests/test_foo.py::test_one PASSED                               [100%]\n"
            "tests/test_foo.py::test_two FAILED                               [ 50%]\n"
            "tests/test_foo.py::test_three SKIPPED (reason)                   [ 75%]\n"
        )
        fake_result = RunResult(exit_code=1, stdout=fake_output, stderr="")

        with patch.object(engine._runner, "run", return_value=fake_result):
            report = engine._run_fallback("python", Path("/tmp"), None)

        statuses = {r.node_id.split("::")[-1]: r.status for r in report.results}
        assert statuses.get("test_one") == "passed"
        assert statuses.get("test_two") == "failed"
        assert statuses.get("test_three") == "skipped"
