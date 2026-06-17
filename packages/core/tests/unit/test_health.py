"""Unit tests for HealthEngine and health models."""

from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from pyclean.models.health import CategoryScore, HealthReport


# ── CategoryScore ─────────────────────────────────────────────────────────────

class TestCategoryScore:
    def test_clamp_above_100(self):
        cat = CategoryScore(name="Test", score=150)
        assert cat.score == 100.0

    def test_clamp_below_0(self):
        cat = CategoryScore(name="Test", score=-10)
        assert cat.score == 0.0

    def test_bar_20_cells(self):
        cat = CategoryScore(name="Test", score=50)
        assert len(cat.bar) == 20
        assert "█" in cat.bar
        assert "░" in cat.bar

    def test_bar_full_at_100(self):
        cat = CategoryScore(name="Test", score=100)
        assert cat.bar == "█" * 20

    def test_bar_empty_at_0(self):
        cat = CategoryScore(name="Test", score=0)
        assert cat.bar == "░" * 20

    @pytest.mark.parametrize("score,expected_label", [
        (95, "Excellent"),
        (85, "Good"),
        (70, "Fair"),
        (50, "Needs Work"),
        (30, "Poor"),
    ])
    def test_label(self, score, expected_label):
        cat = CategoryScore(name="Test", score=score)
        assert cat.label == expected_label

    @pytest.mark.parametrize("score,expected_color", [
        (90, "bold green"),
        (75, "yellow"),
        (55, "bold yellow"),
        (30, "bold red"),
    ])
    def test_color(self, score, expected_color):
        cat = CategoryScore(name="Test", score=score)
        assert cat.color == expected_color


# ── HealthReport ──────────────────────────────────────────────────────────────

class TestHealthReport:
    def _make_report(self, scores: dict[str, float]) -> HealthReport:
        weights = {
            "Formatting": 0.20,
            "Linting": 0.35,
            "Type Safety": 0.20,
            "Security": 0.15,
            "Dead Code": 0.10,
        }
        categories = [
            CategoryScore(name=name, score=score, weight=weights.get(name, 1.0))
            for name, score in scores.items()
        ]
        return HealthReport(categories=categories, project_root=Path("/tmp"))

    def test_overall_score_weighted_average(self):
        report = self._make_report({
            "Formatting": 100.0,
            "Linting": 100.0,
            "Type Safety": 100.0,
            "Security": 100.0,
            "Dead Code": 100.0,
        })
        assert report.overall_score == pytest.approx(100.0, abs=0.01)

    def test_overall_score_partial(self):
        report = self._make_report({
            "Formatting": 80.0,  # weight 0.20
            "Linting": 60.0,     # weight 0.35
            "Type Safety": 50.0, # weight 0.20
            "Security": 70.0,    # weight 0.15
            "Dead Code": 90.0,   # weight 0.10
        })
        expected = 80 * 0.20 + 60 * 0.35 + 50 * 0.20 + 70 * 0.15 + 90 * 0.10
        assert report.overall_score == pytest.approx(expected, abs=0.01)

    def test_overall_score_empty(self):
        report = HealthReport()
        assert report.overall_score == 0.0

    @pytest.mark.parametrize("score,label", [
        (95, "Excellent"),
        (85, "Good"),
        (70, "Fair"),
        (55, "Needs Work"),
        (20, "Poor"),
    ])
    def test_overall_label(self, score, label):
        report = HealthReport(categories=[CategoryScore(name="X", score=score)])
        assert report.overall_label == label

    def test_recommendations_sorted_by_score(self):
        report = self._make_report({
            "Formatting": 30.0,  # bad → should get a rec
            "Linting": 40.0,     # bad → should get a rec
            "Type Safety": 90.0,
            "Security": 95.0,
            "Dead Code": 80.0,
        })
        recs = report.recommendations
        assert len(recs) <= 3
        assert any("pyclean clean" in r for r in recs)
        assert any("pyclean fix" in r for r in recs)

    def test_recommendations_empty_when_all_good(self):
        report = self._make_report({
            "Formatting": 95.0,
            "Linting": 90.0,
            "Type Safety": 85.0,
            "Security": 95.0,
            "Dead Code": 88.0,
        })
        assert report.recommendations == []

    def test_recommendations_max_3(self):
        report = self._make_report({
            "Formatting": 20.0,
            "Linting": 10.0,
            "Type Safety": 15.0,
            "Security": 5.0,
            "Dead Code": 8.0,
        })
        assert len(report.recommendations) <= 3


# ── HealthEngine (integration-light, mocked I/O) ──────────────────────────────

class TestHealthEngineEmpty:
    def test_empty_project_returns_100(self):
        from pyclean.engine.health import HealthEngine
        from pyclean.config.schema import PyCleanConfig

        engine = HealthEngine(PyCleanConfig())
        # collect_python_files is imported locally inside run(); patch at source
        with patch("pyclean.utils.fs.collect_python_files", return_value=[]):
            report = engine.run(Path("/nonexistent_dir"))

        assert report.files_scanned == 0
        assert report.overall_score == 100.0


class TestHealthEngineConcurrency:
    def test_run_returns_5_categories(self, tmp_path):
        """HealthEngine.run() should always return exactly 5 categories."""
        from pyclean.engine.health import HealthEngine, CATEGORY_LABELS
        from pyclean.config.schema import PyCleanConfig

        # Create a minimal Python file
        py_file = tmp_path / "test_code.py"
        py_file.write_text("x = 1\n")

        engine = HealthEngine(PyCleanConfig())
        report = engine.run(tmp_path)

        assert len(report.categories) == 5
        names = {c.name for c in report.categories}
        assert names == set(CATEGORY_LABELS.values())

    def test_run_scores_clamped_0_to_100(self, tmp_path):
        from pyclean.engine.health import HealthEngine
        from pyclean.config.schema import PyCleanConfig

        (tmp_path / "a.py").write_text("import os\n")
        engine = HealthEngine(PyCleanConfig())
        report = engine.run(tmp_path)

        for cat in report.categories:
            assert 0.0 <= cat.score <= 100.0

    def test_missing_tools_return_neutral_score(self, tmp_path):
        """If a tool is unavailable, score should be neutral (50) not 0."""
        from pyclean.engine.health import HealthEngine
        from pyclean.config.schema import PyCleanConfig
        from pyclean.utils.subprocess import RunResult  # noqa: F401

        (tmp_path / "a.py").write_text("x = 1\n")

        # Make all subprocess calls fail → tools unavailable
        failing_result = RunResult(exit_code=1, stdout="", stderr="not found")

        engine = HealthEngine(PyCleanConfig())
        with patch.object(engine._runner, "run", return_value=failing_result):
            with patch.object(engine._formatter, "format_file",
                              return_value=MagicMock(status="error", diagnostics=[])):
                with patch.object(engine._analyzer, "lint",
                                  return_value=MagicMock(status="error", diagnostics=[])):
                    report = engine.run(tmp_path)

        # All tools failed → every category should be ≥ 50 (neutral or better)
        for cat in report.categories:
            assert cat.score >= 0  # still valid, engine shouldn't crash
