"""Interactive terminal menu for the market agent."""
from __future__ import annotations

from collections.abc import Callable, Iterator

from rich.console import Console


_INTERVALS = {
    "1": ("15 minutes", 0.25),
    "2": ("30 minutes", 0.5),
    "3": ("1 hour", 1.0),
    "4": ("4 hours", 4.0),
}


def _default_input(prompt: str) -> str:
    return input(prompt)


def choose_mode(
    console: Console | None = None,
    input_stream: Iterator[str] | None = None,
) -> tuple[str, float | None, list[str] | None]:
    """Present the startup menu and return the user's choice.

    Returns ``(mode, interval_hours, custom_tickers)`` where ``mode`` is one of
    ``"once"``, ``"continuous"``, ``"custom"``, ``"portfolio"``, or ``"exit"``.

    For tests, pass an ``input_stream`` iterator that yields the answers the
    user would type.
    """
    console = console or Console()
    get_input: Callable[[str], str] = _default_input
    if input_stream is not None:
        get_input = lambda _prompt: next(input_stream)

    console.print("[bold cyan]Market Agent Lab[/bold cyan]")
    console.print("1. Run once now")
    console.print("2. Run continuously")
    console.print("3. Custom ticker scan")
    console.print("4. Exit")
    console.print("5. Analyze portfolio with AI (P/L, trends, and risks)")

    choice = get_input("Choose (1-5): ").strip()

    if choice == "1":
        return "once", None, None

    if choice == "2":
        console.print("\nContinuous interval options:")
        for key, (label, _) in _INTERVALS.items():
            console.print(f"  {key}. {label}")
        interval_choice = get_input("Choose interval (1-4): ").strip()
        label, hours = _INTERVALS.get(interval_choice, ("4 hours", 4.0))
        if interval_choice not in _INTERVALS:
            console.print(f"[yellow]Invalid choice; defaulting to {label}.[/yellow]")
        return "continuous", hours, None

    if choice == "3":
        raw = get_input("Enter tickers (comma-separated): ")
        tickers = parse_tickers(raw)
        return "custom", None, tickers

    if choice == "4":
        return "exit", None, None

    if choice == "5":
        return "portfolio", None, None

    console.print("[yellow]Invalid choice; exiting.[/yellow]")
    return "exit", None, None


def choose_model(
    current_model: str,
    models: tuple[str, ...],
    console: Console | None = None,
    input_stream: Iterator[str] | None = None,
) -> str:
    """Choose a model for this session; Enter keeps the configured default."""
    console = console or Console()
    get_input = _default_input if input_stream is None else lambda _: next(input_stream)
    choices = list(dict.fromkeys((current_model, *models)))
    console.print("\n[bold]Ollama model for this session[/bold]")
    for index, model in enumerate(choices, 1):
        suffix = " (configured default)" if model == current_model else ""
        console.print(f"{index}. {model}{suffix}", markup=False)
    custom_choice = str(len(choices) + 1)
    console.print(f"{custom_choice}. Enter another installed model tag")
    choice = get_input("Choose model (Enter keeps default): ").strip()
    if not choice:
        return current_model
    if choice == custom_choice:
        return get_input("Exact Ollama model tag: ").strip() or current_model
    if choice in {str(i) for i in range(1, len(choices) + 1)}:
        return choices[int(choice) - 1]
    console.print("[yellow]Invalid choice; keeping the configured model.[/yellow]")
    return current_model


def parse_tickers(raw: str) -> list[str]:
    """Split a comma-separated ticker string into uppercase, de-duped tickers."""
    seen: set[str] = set()
    result: list[str] = []
    for part in raw.split(","):
        ticker = part.strip().upper()
        if ticker and ticker not in seen:
            seen.add(ticker)
            result.append(ticker)
    return result


ModeResult = tuple[str, float | None, list[str] | None]
