"""Unit tests for the safe subprocess runner."""

import sys
from pathlib import Path

import pytest

from pyclean.utils.subprocess import SafeRunner, RunResult


class TestRunResult:
    def test_success_true_on_zero_exit(self):
        r = RunResult(exit_code=0, stdout="ok", stderr="")
        assert r.success

    def test_success_false_on_nonzero(self):
        r = RunResult(exit_code=1, stdout="", stderr="error")
        assert not r.success

    def test_output_combines(self):
        r = RunResult(exit_code=0, stdout="hello", stderr="world")
        assert "hello" in r.output
        assert "world" in r.output

    def test_output_strips(self):
        r = RunResult(exit_code=0, stdout="  ok  ", stderr="")
        assert r.output == "ok"


class TestSafeRunner:
    def test_run_python_version(self):
        runner = SafeRunner()
        result = runner.run([sys.executable, "--version"])
        assert result.success
        assert "Python" in result.output

    def test_run_nonexistent_command(self):
        runner = SafeRunner()
        result = runner.run(["_pyclean_nonexistent_cmd_xyz"])
        assert result.exit_code == 127
        assert "not found" in result.stderr.lower()

    def test_run_timeout(self):
        runner = SafeRunner(timeout_ms=100)
        # Sleep for much longer than timeout
        result = runner.run([sys.executable, "-c", "import time; time.sleep(10)"])
        assert result.exit_code == -1
        assert "Timed out" in result.stderr

    def test_run_captures_stdout(self):
        runner = SafeRunner()
        result = runner.run([sys.executable, "-c", "print('hello pyclean')"])
        assert result.success
        assert "hello pyclean" in result.stdout

    def test_run_captures_stderr(self):
        runner = SafeRunner()
        result = runner.run([sys.executable, "-c", "import sys; sys.stderr.write('err')"])
        assert "err" in result.stderr

    def test_no_shell_injection(self):
        """Confirm shell=False prevents injection."""
        runner = SafeRunner()
        # If shell=True this would print 'injected'
        result = runner.run([sys.executable, "-c", "print('safe'); # && echo injected"])
        assert "injected" not in result.stdout
        assert "safe" in result.stdout
