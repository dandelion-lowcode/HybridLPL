"""RQ3 ``--resume``: an interrupted sweep, resumed, keeps the finished measurements, repeats failed ones, and ends
with the results of an uninterrupted sweep; a progress file of other budgets or stop rules is refused.
The worker processes are replaced by a stub (no timing is measured)."""

from __future__ import annotations

from pathlib import Path

import pytest

from evaluation import rq3_scalability as rq3
from evaluation.rq3_worker import TASKS

SECONDS = {"A": 0.1, "B": 0.4}  # symbolic seconds per k; the sweep stops once one reaches SYMBOLIC_STOP_SECONDS


def fake_measure(calls: list[str], interrupt_at: str | None = None, fail: set[str] = frozenset()):
    def measure(family: str, k: int, exhaustive: bool, reuse: dict | None = None) -> dict:
        key = f"{family} k={k}"
        if key == interrupt_at:
            raise KeyboardInterrupt
        calls.append(key)
        run = dict(status="completed", repetitions=[dict(solve=SECONDS[family] * k)])
        result = {task: dict(run) for task in TASKS}
        if not exhaustive:
            result["exhaustive"] = dict(status="not_attempted")
        if key in fail:
            result["symbolic"] = dict(status="failed", error=["stub"])
        return dict(family=family, k=k, **result)

    return measure


@pytest.fixture
def sweep(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(rq3, "RESULTS", tmp_path)
    monkeypatch.setattr(rq3, "BENCHMARKS", dict.fromkeys(SECONDS))
    monkeypatch.setattr(rq3, "feature_count", lambda family, k: k)
    monkeypatch.setattr(rq3, "SYMBOLIC_STOP_SECONDS", 1.0)
    monkeypatch.setattr(rq3, "EXHAUSTIVE_STOP_SECONDS", 0.5)

    def run(resume: bool, **stub) -> tuple[list[str], tuple]:
        calls: list[str] = []
        monkeypatch.setattr(rq3, "measure", fake_measure(calls, **stub))
        return calls, rq3.sweep_benchmarks(10, rq3.Progress("", resume))

    return run


def test_resume_continues_an_interrupted_sweep(sweep) -> None:
    full_calls, full = sweep(False)
    assert full_calls == ["A k=1", "B k=1", "A k=2", "B k=2", "A k=3", "B k=3"]
    with pytest.raises(KeyboardInterrupt):
        sweep(False, interrupt_at="A k=2")
    calls, resumed = sweep(True)
    assert calls == ["A k=2", "B k=2", "A k=3", "B k=3"]
    assert resumed == full
    calls, again = sweep(True)
    assert calls == [] and again == full


def test_resume_repeats_failed_measurements(sweep) -> None:
    sweep(False, fail={"B k=1"})
    calls, _ = sweep(True)
    assert calls == ["B k=1"]


def test_resume_refuses_other_rules(sweep, monkeypatch: pytest.MonkeyPatch) -> None:
    sweep(False)
    monkeypatch.setattr(rq3, "SYMBOLIC_STOP_SECONDS", 2.0)
    with pytest.raises(SystemExit):
        sweep(True)


def test_without_resume_measures_again(sweep) -> None:
    sweep(False)
    calls, _ = sweep(False)
    assert len(calls) == 6


def test_sizes_are_dense_then_doubling() -> None:
    assert rq3.sizes(8) == list(range(1, 9))
    assert rq3.sizes(200) == [*range(1, 25), 32, 48, 64, 96, 128, 192]
