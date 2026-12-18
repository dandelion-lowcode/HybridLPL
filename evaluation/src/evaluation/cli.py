"""Command-line parsing shared by the evaluation's commands: every command runs without arguments.

Composite commands (``rq2``, ``corpus``) run named steps through :class:`Steps`, which records each finished
step in a progress file under ``results/logs/``; ``--resume`` skips the finished steps, so a crash
in a late step costs only that step after the fix. Long loops show progress bars (:func:`bar`, :class:`Counter`;
rich) on a terminal only, so log files and the captured output of worker processes stay plain; lines printed
meanwhile go through :func:`say`."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime
from pathlib import Path
from typing import TypeVar

from models.paths import RESULTS
from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TaskID,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)
from rich_argparse import RichHelpFormatter

T = TypeVar("T")
STDOUT = Console(highlight=False, soft_wrap=True)  # writes to the current sys.stdout (redirected under the bars)
STYLES = {"FAILED": "bold red", "[resume]": "dim", "[step]": "bold cyan", "==": "bold"}


class _Bars:
    """One live display for all bars of the process (nested loops are rows of it), started by the first bar
    and stopped with the last."""

    progress: Progress | None = None
    open = 0

    @classmethod
    def add(cls, description: str, total: float | None, unit: str) -> TaskID:
        if cls.progress is None:
            cls.progress = Progress(
                SpinnerColumn(), TextColumn("[bold]{task.description}"), BarColumn(), MofNCompleteColumn(),
                TextColumn("{task.fields[unit]}"), TimeElapsedColumn(), TimeRemainingColumn(),
                TextColumn("[dim]{task.fields[note]}"),
                console=Console(stderr=True), disable=not sys.stderr.isatty(), redirect_stdout=True)  # fmt: skip
            cls.progress.start()
        cls.open += 1
        return cls.progress.add_task(description, total=total, unit=unit, note="")

    @classmethod
    def done(cls, task: TaskID, keep: bool) -> None:
        assert cls.progress is not None
        if not keep:
            cls.progress.remove_task(task)
        cls.open -= 1
        if cls.open == 0:
            cls.progress.stop()
            cls.progress = None


def bar(items: Iterable[T], desc: str = "", total: int | None = None, unit: str = "",
        leave: bool = True) -> Iterator[T]:
    """``items``, with a progress bar (``leave=False``: removed when the loop ends, for inner loops)."""
    if total is None and hasattr(items, "__len__"):
        total = len(items)  # type: ignore[arg-type]
    task = _Bars.add(desc, total, unit)
    try:
        for item in items:
            yield item
            assert _Bars.progress is not None
            _Bars.progress.advance(task)
    finally:
        _Bars.done(task, leave)


class Counter:
    """A progress bar of unknown length, advanced by hand."""

    def __init__(self, desc: str, unit: str) -> None:
        self.task = _Bars.add(desc, None, unit)

    def advance(self) -> None:
        assert _Bars.progress is not None
        _Bars.progress.advance(self.task)

    def note(self, text: str) -> None:
        """Show ``text`` beside the bar (e.g., what is being measured)."""
        assert _Bars.progress is not None
        _Bars.progress.update(self.task, note=text)

    def close(self) -> None:
        _Bars.done(self.task, keep=True)


def say(text: str) -> None:
    """Print a line on stdout, above the progress bars; on a terminal, failures, steps, and skips are colored."""
    style = next((v for k, v in STYLES.items() if text.startswith(k)), None)
    STDOUT.print(text, style=style, markup=False)


def parser(doc: str | None) -> argparse.ArgumentParser:
    """A parser named after the running command, described by the first paragraph of its module docstring."""
    return argparse.ArgumentParser(prog=Path(sys.argv[0]).stem, description=(doc or "").split("\n\n")[0],
                                   formatter_class=RichHelpFormatter)  # fmt: skip


def add_resume(p: argparse.ArgumentParser) -> None:
    p.add_argument("--resume", action="store_true",
                   help="skip the steps (or families) a previous, interrupted run already finished")  # fmt: skip


class Steps:
    """The finished steps of one composite command, kept in ``logs/<command>_progress.json``."""

    def __init__(self, command: str, resume: bool) -> None:
        self.path = RESULTS / "logs" / f"{command}_progress.json"
        self.done: dict[str, dict[str, object]] = {}
        if resume and self.path.exists():
            self.done = json.loads(self.path.read_text(encoding="utf-8"))
        self.save()

    def run(self, name: str, action: Callable[[], None]) -> None:
        if name in self.done:
            say(f"[resume] step {name} finished at {self.done[name]['finished']}: skipped")
            return
        say(f"[step] {name}")
        started = time.perf_counter()
        action()
        self.mark(name, time.perf_counter() - started)

    def mark(self, name: str, seconds: float | None = None) -> None:
        """Record ``name`` as finished."""
        self.done[name] = dict(finished=datetime.now().isoformat(timespec="seconds"),
                               seconds=None if seconds is None else round(seconds, 1))  # fmt: skip
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.done, indent=1), encoding="utf-8")
