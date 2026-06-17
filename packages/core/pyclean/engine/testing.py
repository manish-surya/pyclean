"""TestEngine — run pytest and parse results."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from pyclean.config.schema import PyCleanConfig
from pyclean.models.testing import TestReport, TestResult, TestStatus
from pyclean.utils.python_env import resolve_python
from pyclean.utils.subprocess import SafeRunner


class TestEngine:
    """Run pytest and return a structured TestReport."""

    def __init__(
        self,
        config: PyCleanConfig | None = None,
        runner: SafeRunner | None = None,
    ) -> None:
        self.config = config or PyCleanConfig()
        self._runner = runner or SafeRunner(timeout_ms=max(self.config.timeout_ms, 300_000))

    def is_available(self, python: str | None = None) -> bool:
        py = python or resolve_python()
        r = self._runner.run([py, "-m", "pytest", "--version"])
        return r.exit_code == 0

    def run(
        self,
        root: Path,
        extra_args: list[str] | None = None,
    ) -> TestReport:
        """Run pytest in *root* and parse results via JSON report."""
        py = resolve_python()

        if not self.is_available(py):
            return TestReport(
                tool_available=False,
                project_root=root,
                error="pytest not installed. Run: pip install pytest",
            )

        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
            report_path = Path(tf.name)

        try:
            cmd = [
                py, "-m", "pytest",
                f"--json-report",
                f"--json-report-file={report_path}",
                "--tb=short",
                "-q",
                "--no-header",
                *(extra_args or []),
                str(root),
            ]
            self._runner.run(cmd)

            if not report_path.exists():
                # pytest-json-report not installed; fall back to -v output parsing
                return self._run_fallback(py, root, extra_args)

            return self._parse_json_report(report_path, root)
        finally:
            if report_path.exists():
                report_path.unlink()

    def _parse_json_report(self, report_path: Path, root: Path) -> TestReport:
        try:
            data = json.loads(report_path.read_text(encoding="utf-8"))
        except Exception as exc:
            return TestReport(
                tool_available=True,
                project_root=root,
                error=f"Failed to parse pytest JSON report: {exc}",
            )

        duration = data.get("duration", 0.0)
        test_results: list[TestResult] = []

        for test in data.get("tests", []):
            status: TestStatus = test.get("outcome", "error")
            msg: str | None = None

            call = test.get("call", {})
            if call.get("longrepr"):
                # Truncate to first 300 chars
                msg = str(call["longrepr"])[:300]

            test_results.append(TestResult(
                node_id=test.get("nodeid", ""),
                status=status,
                duration_s=round(call.get("duration", 0.0), 4),
                message=msg,
            ))

        return TestReport(
            results=test_results,
            project_root=root,
            duration_s=round(duration, 3),
            tool_available=True,
        )

    def _run_fallback(self, py: str, root: Path, extra_args: list[str] | None) -> TestReport:
        """Parse pytest -v output when pytest-json-report is unavailable."""
        import re, time

        cmd = [py, "-m", "pytest", "-v", "--tb=line", *(extra_args or []), str(root)]
        t0 = time.monotonic()
        result = self._runner.run(cmd)
        duration = time.monotonic() - t0

        results: list[TestResult] = []
        # Lines like: "tests/foo.py::TestBar::test_baz PASSED   [ 10%]"
        # SKIPPED may include reason: "test_foo.py::x SKIPPED (reason)  [ 10%]"
        pattern = re.compile(r"^(.+?)\s+(PASSED|FAILED|ERROR|SKIPPED|XFAILED|XPASSED)")
        for line in result.stdout.splitlines():
            m = pattern.match(line)
            if m:
                node_id, outcome = m.groups()
                status_map = {
                    "PASSED": "passed", "FAILED": "failed", "ERROR": "error",
                    "SKIPPED": "skipped", "XFAILED": "xfailed", "XPASSED": "xpassed",
                }
                results.append(TestResult(
                    node_id=node_id.strip(),
                    status=status_map.get(outcome, "error"),
                ))

        return TestReport(
            results=results,
            project_root=root,
            duration_s=round(duration, 3),
            tool_available=True,
        )
