"""PyClean configuration schema (pyproject.toml [tool.pyclean])."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PyCleanConfig(BaseModel):
    """Root configuration model. All fields are optional with sane defaults."""

    # Formatting
    line_length: int = Field(88, ge=40, le=250, alias="line-length")
    target_python: str = Field("3.10", alias="target-python")

    # Tool selection
    tools: list[str] = Field(
        default_factory=lambda: ["ruff", "black"],
        description="Tools to use. First formatter wins.",
    )
    formatter: Literal["ruff", "black", "auto"] = "auto"

    # Ruff options
    ruff_select: list[str] = Field(default_factory=list, alias="ruff-select")
    ruff_ignore: list[str] = Field(default_factory=list, alias="ruff-ignore")

    # Behaviour
    show_diff_before_apply: bool = Field(True, alias="show-diff-before-apply")
    timeout_ms: int = Field(30_000, ge=1_000, le=120_000, alias="timeout-ms")

    # Paths
    exclude: list[str] = Field(
        default_factory=lambda: [
            ".git",
            ".venv",
            "venv",
            "__pycache__",
            "node_modules",
            "dist",
            "build",
            "*.egg-info",
        ]
    )

    @field_validator("target_python", mode="before")
    @classmethod
    def validate_python_version(cls, v: str) -> str:
        parts = str(v).split(".")
        if len(parts) < 2:
            raise ValueError(f"target-python must be like '3.10', got {v!r}")
        return v

    model_config = ConfigDict(populate_by_name=True)


# Built-in profiles
PROFILES: dict[str, dict] = {
    "strict": {
        "ruff-select": ["ALL"],
        "ruff-ignore": ["D", "ANN"],
    },
    "minimal": {
        "ruff-select": ["E", "F"],
        "ruff-ignore": [],
    },
    "ci": {
        "show-diff-before-apply": False,
        "ruff-select": ["E", "F", "I", "UP", "B"],
    },
}
