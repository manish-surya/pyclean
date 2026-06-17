"""A well-formatted, lint-clean Python file used as a test fixture."""


def add(a: int, b: int) -> int:
    """Return the sum of two integers."""
    return a + b


def greet(name: str) -> str:
    """Return a greeting string."""
    return f"Hello, {name}!"


class Calculator:
    """A simple calculator."""

    def __init__(self) -> None:
        self.history: list[int] = []

    def add(self, a: int, b: int) -> int:
        """Add two numbers and record the result."""
        result = a + b
        self.history.append(result)
        return result
