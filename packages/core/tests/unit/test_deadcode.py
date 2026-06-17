"""Unit tests for dead code models and VultureIntegration parsing."""

from __future__ import annotations

import pytest
from pathlib import Path

from pyclean.models.deadcode import DeadCodeItem, DeadCodeReport
from pyclean.integrations.vulture import VultureIntegration


class TestDeadCodeItem:
    def _item(self, confidence=100, kind="function"):
        return DeadCodeItem(
            name="unused_func",
            kind=kind,
            filename="mymodule.py",
            line_number=10,
            confidence=confidence,
        )

    def test_location(self):
        assert self._item().location == "mymodule.py:10"

    def test_confidence_label_high(self):
        assert self._item(100).confidence_label == "High"

    def test_confidence_label_medium(self):
        assert self._item(80).confidence_label == "Medium"

    def test_confidence_label_low(self):
        assert self._item(60).confidence_label == "Low"

    def test_confidence_color_high(self):
        assert "red" in self._item(100).confidence_color

    def test_confidence_color_medium(self):
        assert "yellow" in self._item(80).confidence_color


class TestDeadCodeReport:
    def _report(self, items):
        return DeadCodeReport(items=items, project_root=Path("/tmp"))

    def _item(self, confidence=100, kind="function"):
        return DeadCodeItem(name="x", kind=kind, filename="f.py",
                            line_number=1, confidence=confidence)

    def test_high_confidence_filter(self):
        r = self._report([self._item(100), self._item(60)])
        assert len(r.high_confidence) == 1

    def test_passed_no_high_confidence(self):
        r = self._report([self._item(60)])
        assert r.passed is True

    def test_passed_false_with_high_confidence(self):
        r = self._report([self._item(100)])
        assert r.passed is False

    def test_by_kind(self):
        r = self._report([
            self._item(kind="function"),
            self._item(kind="variable"),
            self._item(kind="function"),
        ])
        by = r.by_kind
        assert len(by["function"]) == 2
        assert len(by["variable"]) == 1

    def test_summary_clean(self):
        r = self._report([])
        assert "No dead code" in r.summary

    def test_summary_with_items(self):
        r = self._report([self._item(100), self._item(60)])
        assert "2 item" in r.summary


class TestVultureParsing:
    def test_parse_function(self):
        integration = VultureIntegration()
        output = "mymodule.py:10: unused function 'my_func' (100% confidence)"
        items = integration._parse_output(output)
        assert len(items) == 1
        assert items[0].name == "my_func"
        assert items[0].kind == "function"
        assert items[0].line_number == 10
        assert items[0].confidence == 100

    def test_parse_variable(self):
        integration = VultureIntegration()
        output = "src/app.py:55: unused variable 'result' (60% confidence)"
        items = integration._parse_output(output)
        assert len(items) == 1
        assert items[0].kind == "variable"
        assert items[0].confidence == 60

    def test_parse_class(self):
        integration = VultureIntegration()
        output = "models.py:1: unused class 'OldModel' (80% confidence)"
        items = integration._parse_output(output)
        assert len(items) == 1
        assert items[0].kind == "class"
        assert items[0].name == "OldModel"

    def test_parse_multiple(self):
        integration = VultureIntegration()
        output = (
            "a.py:1: unused function 'foo' (100% confidence)\n"
            "b.py:2: unused variable 'x' (60% confidence)\n"
            "c.py:3: unused import 'os' (80% confidence)\n"
        )
        items = integration._parse_output(output)
        assert len(items) == 3

    def test_parse_empty(self):
        integration = VultureIntegration()
        assert integration._parse_output("") == []

    def test_parse_ignores_malformed(self):
        integration = VultureIntegration()
        output = "this is not valid vulture output\nalso bad"
        assert integration._parse_output(output) == []
