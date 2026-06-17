"""Shared Rich console and formatting helpers."""

from __future__ import annotations

from rich.console import Console
from rich.theme import Theme

# PyClean's consistent colour palette
_THEME = Theme(
    {
        "pyclean.ok": "bold green",
        "pyclean.warn": "bold yellow",
        "pyclean.error": "bold red",
        "pyclean.info": "dim",
        "pyclean.rule": "bold cyan",
        "pyclean.path": "bold blue",
        "pyclean.score": "bold magenta",
    }
)

console = Console(theme=_THEME, highlight=False)
err_console = Console(stderr=True, theme=_THEME, highlight=False)


def ok(msg: str) -> str:
    return f"[pyclean.ok]✅  {msg}[/pyclean.ok]"


def warn(msg: str) -> str:
    return f"[pyclean.warn]⚠️  {msg}[/pyclean.warn]"


def error(msg: str) -> str:
    return f"[pyclean.error]❌  {msg}[/pyclean.error]"


def info(msg: str) -> str:
    return f"[pyclean.info]{msg}[/pyclean.info]"
