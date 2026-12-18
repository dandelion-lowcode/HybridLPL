"""RQ3 orchestrator: runs one worker process per (family, k, task) and writes raw and summary tables.

``uv run rq3 [--quick]``. The parametric benchmarks are measured at the sizes of ``sizes``: k = 1, 2, ..., 24,
then 32, 48, 64, 96, 128, ... (powers of two and their halfway points; a benchmark is measured at k only when it
has exactly k features). The exhaustive analysis stops for every larger k once one of its
runs reaches ``EXHAUSTIVE_STOP_SECONDS``; the sweep ends at the first k where a symbolic analysis (with or
without export) reaches ``SYMBOLIC_STOP_SECONDS``, whose measurement is kept. Rules and budgets:
``results/rq3/benchmark_definitions.md``. ``--quick`` measures k <= 8 only (smoke test);
``--summary-only`` rewrites the summary table from ``run_status.json`` without measuring. ``--resume`` continues an
interrupted run: every (family, k) whose measurement finished (``logs/rq3_progress.json``) is kept, a measurement
with a failed task is repeated, and the stop rules are decided again from the kept results.
After the parametric benchmarks, the selected published families (``select_published``: the largest by
distinct derived products, read from the corpus evaluation) are measured with the same tasks and budgets.
"""

from __future__ import annotations

import csv
import json
import queue
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from models.paths import ANALYZER, RESULTS

from evaluation import cli
from evaluation.rq3_worker import BENCHMARKS, TASKS, feature_count

CORPUS_FAMILIES = RESULTS / "corpus" / "families"
N_PUBLISHED = 3  # largest enumerated families by distinct derived products (active module sets)
SAMPLED = ["merlin-tse/RoleBasedModelling"]  # 320,993,280 configurations: sampled in the corpus evaluation; its exhaustive
# baseline is attempted under the same budget as the others (amendment 2026-12-13)
OUT = RESULTS / "rq3"

TIMED_TASKS = ("symbolic", "export", "exhaustive")
SYMBOLIC_TASKS = ("symbolic", "export")
# seconds a single run may take before its process is killed (timed_out), fixed in advance
RUN_BUDGET = {"symbolic": 600, "export": 600, "exhaustive": 900, "memory": 600, "heap": 600}
EXHAUSTIVE_STOP_SECONDS = 60  # no exhaustive analysis for larger k
SYMBOLIC_STOP_SECONDS = 10  # the last k measured
DENSE_UNTIL = 24  # every k up to here; beyond, powers of two and their halfway points
MAX_K, QUICK_MAX_K = 1024, 8  # safeguards: the sweep ends here even if no symbolic analysis reached its stop


def main(argv: list[str] | None = None) -> None:
    parser = cli.parser(__doc__)
    parser.add_argument("--quick", action="store_true", help="measure k <= 8 only (smoke test)")
    parser.add_argument("--published-only", action="store_true", help="measure only the selected published families")
    parser.add_argument("--summary-only", action="store_true", help="rewrite the summary table from run_status.json, measuring nothing")
    parser.add_argument("--resume", action="store_true",
                        help="keep the measurements a previous, interrupted run already finished")  # fmt: skip
    args = parser.parse_args(argv)
    suffix = "_quick" if args.quick else "_published" if args.published_only else ""
    if args.summary_only:
        status = json.loads((OUT / f"run_status{suffix}.json").read_text(encoding="utf-8"))
        write_csv(OUT / f"summary_measurements{suffix}.csv", summary_rows(status["results"]))
        print("done")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    progress = Progress(suffix, args.resume)
    results, sweep = ([], {}) if args.published_only else sweep_benchmarks(QUICK_MAX_K if args.quick else MAX_K, progress)
    sweep.update(exhaustive_stop_seconds=EXHAUSTIVE_STOP_SECONDS, symbolic_stop_seconds=SYMBOLIC_STOP_SECONDS)
    published = [] if args.quick else select_published()
    results += [progress.measure(f"corpus:{p['key']}", 0, exhaustive=p["exhaustive"]) for p in published]
    progress.bar.close()
    (OUT / f"published_selection{suffix}.json").write_text(json.dumps(published, indent=1), encoding="utf-8")
    write_csv(OUT / f"raw_measurements{suffix}.csv", raw_rows(results))
    write_csv(OUT / f"summary_measurements{suffix}.csv", summary_rows(results))
    write_csv(OUT / f"formula_statistics{suffix}.csv", [r for r in map(formula_row, results) if r])
    (OUT / f"run_status{suffix}.json").write_text(json.dumps(dict(sweep=sweep, results=results), indent=1), encoding="utf-8")
    print("done")


class Progress:
    """The finished measurements of a run, by (family, k), in ``logs/rq3<suffix>_progress.json``. A resumed run
    keeps them only under the same budgets and stop rules, and repeats a measurement with a failed task."""

    def __init__(self, suffix: str, resume: bool) -> None:
        self.path = RESULTS / "logs" / f"rq3{suffix}_progress.json"
        self.rules = dict(run_budget=RUN_BUDGET, exhaustive_stop_seconds=EXHAUSTIVE_STOP_SECONDS,
                          symbolic_stop_seconds=SYMBOLIC_STOP_SECONDS)  # fmt: skip
        self.done: dict[str, dict[str, Any]] = {}
        self.bar = cli.Counter("rq3", "measurements")  # the sweep's length is decided while it runs
        if resume and self.path.exists():
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            if saved["rules"] != self.rules:
                raise SystemExit(f"{self.path} was measured under other budgets or stop rules: run without --resume")
            self.done = saved["results"]
        self.save()

    def measure(self, family: str, k: int, exhaustive: bool) -> dict[str, Any]:
        key = f"{family} k={k}"
        kept = self.done.get(key)
        if kept is not None and kept["exhaustive_attempted"] == exhaustive and not any(
                kept["result"][task]["status"] == "failed" for task in TASKS):  # fmt: skip
            cli.say(f"[resume] {key}: kept")
            self.bar.advance()
            return kept["result"]
        self.bar.note(key)
        reuse = None  # a kept measurement that now adds the exhaustive baseline keeps its other tasks
        if kept is not None and exhaustive and not kept["exhaustive_attempted"] and not any(
                kept["result"][task]["status"] == "failed" for task in TASKS if task != "exhaustive"):  # fmt: skip
            reuse = kept["result"]
        result = measure(family, k, exhaustive, reuse)
        self.bar.advance()
        self.done[key] = dict(exhaustive_attempted=exhaustive, result=result)
        self.save()
        return result

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(dict(rules=self.rules, results=self.done), indent=1), encoding="utf-8")


def sweep_benchmarks(max_k: int, progress: Progress) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Measure the benchmarks at the sizes of ``sizes`` under the stop rules; the results and why the sweep ended."""
    results: list[dict[str, Any]] = []
    exhaustive_until: int | None = None  # the last k with exhaustive analysis
    for k in sizes(max_k):
        at_k = [progress.measure(family, k, exhaustive=exhaustive_until is None)
                for family in BENCHMARKS if feature_count(family, k) == k]  # fmt: skip
        results += at_k
        if exhaustive_until is None and any(reached(r["exhaustive"], EXHAUSTIVE_STOP_SECONDS) for r in at_k):
            exhaustive_until = k
        if any(reached(r[t], SYMBOLIC_STOP_SECONDS) for r in at_k for t in SYMBOLIC_TASKS):
            return results, dict(last_k=k, exhaustive_until=exhaustive_until, reason="symbolic stop reached")
    return results, dict(last_k=max_k, exhaustive_until=exhaustive_until, reason="largest k measured")


def sizes(max_k: int) -> list[int]:
    """1, 2, ..., ``DENSE_UNTIL``, then 32, 48, 64, 96, 128, ... up to ``max_k``."""
    grid = list(range(1, DENSE_UNTIL + 1))
    power = 32
    while power <= max_k:
        grid += [k for k in (power, power * 3 // 2) if k > DENSE_UNTIL]
        power *= 2
    return [k for k in grid if k <= max_k]


def reached(result: dict[str, Any], seconds: float) -> bool:
    """A run took ``seconds`` or longer: it timed out, or the median end-to-end time reached them."""
    if result["status"] == "timed_out":
        return True
    return result["status"] == "completed" and statistics.median(map(sum, map(dict.values, result["repetitions"]))) >= seconds


def measure(family: str, k: int, exhaustive: bool, reuse: dict[str, Any] | None = None) -> dict[str, Any]:
    """Every task of one (family, k); ``reuse`` gives finished results of all tasks but the exhaustive one."""
    cli.say(f"== {family} k={k}")
    per_task: dict[str, dict[str, Any]] = {}
    for task in TASKS:
        if reuse is not None and task != "exhaustive":
            per_task[task] = reuse[task]
            cli.say(f"   {task}: kept {per_task[task]['status']}")
            continue
        attempted = task != "exhaustive" or exhaustive
        if family.startswith("corpus:") and task == "heap":
            attempted = False
        per_task[task] = run_worker(family, k, task) if attempted else dict(status="not_attempted")
        cli.say(f"   {task}: {per_task[task]['status']} {per_task[task].get('wall_seconds', '')}")
    return dict(family=family, k=k, **per_task)


def run_worker(family: str, k: int, task: str) -> dict[str, Any]:
    """One worker process. It is killed when a single run exceeds the task's budget: no progress line (one per
    run) for ``RUN_BUDGET[task]`` seconds."""
    budget = RUN_BUDGET[task]
    command = [sys.executable, "-m", "evaluation.rq3_worker", "--family", family, "--k", str(k), "--task", task]
    started = time.perf_counter()
    proc = subprocess.Popen(command, cwd=ANALYZER, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8")  # fmt: skip
    lines, errors = stream_lines(proc.stdout), stream_lines(proc.stderr)
    output: list[str] = []
    while (line := next_line(lines, budget)) is not None:
        if line is TIMED_OUT:
            proc.kill()
            proc.wait()
            return dict(status="timed_out", wall_seconds=round(time.perf_counter() - started, 1), limit_seconds=budget)
        output.append(line)
    proc.wait()
    if proc.returncode != 0:
        return dict(status="failed", error=drain(errors)[-1:] or ["no output"])
    result = [s for s in output if s.startswith("{") and not s.startswith('{"progress"')][-1]
    return dict(status="completed", wall_seconds=round(time.perf_counter() - started, 1), **json.loads(result))


TIMED_OUT = "<timed out>"


def stream_lines(pipe: Any) -> queue.Queue:
    """The pipe's lines, read by a background thread; None after the last."""
    lines: queue.Queue = queue.Queue()

    def read() -> None:
        for line in pipe:
            lines.put(line.rstrip("\n"))
        lines.put(None)

    threading.Thread(target=read, daemon=True).start()
    return lines


def next_line(lines: queue.Queue, timeout: float) -> str | None:
    try:
        return lines.get(timeout=timeout)
    except queue.Empty:
        return TIMED_OUT


def drain(lines: queue.Queue) -> list[str]:
    out = []
    while (line := lines.get()) is not None:
        out.append(line)
    return [line for line in out if line.strip()]


def select_published() -> list[dict[str, Any]]:
    """The published families measured in RQ3: the ``N_PUBLISHED`` enumerated families with the most distinct
    derived products (active module sets; product equality is decided per module set), plus the sampled
    family. Ties are broken by key."""
    from evaluation.corpus_evaluation import read_record  # the corpus module is heavy: imported only here

    paths = sorted(p for p in CORPUS_FAMILIES.iterdir() if p.name.endswith((".json", ".json.gz")))
    records = [read_record(p) for p in paths]
    records = [r for r in records if r["source"] != "constructed"]
    enumerated = sorted((r for r in records if not r["sampled"]), key=lambda r: (-r["module_sets"], r["key"]))
    chosen = [dict(key=r["key"], valid_configurations=r["valid_configurations"], module_sets=r["module_sets"],
                   distinct_compatible=r["rq1"]["distinct_compatible"], exhaustive=True) for r in enumerated[:N_PUBLISHED]]
    chosen += [dict(key=r["key"], valid_configurations=r["valid_configurations"], module_sets=None,
                    distinct_compatible=None, exhaustive=True) for r in records if r["key"] in SAMPLED]
    return chosen


# --- tables -------------------------------------------------------------------------------------------------


def raw_rows(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every stage of every measured repetition."""
    return [dict(family=res["family"], k=res["k"], task=task, repetition=i, stage=stage, seconds=seconds, status="completed")
            for res in results for task in TIMED_TASKS if res[task]["status"] == "completed"
            for i, repetition in enumerate(res[task]["repetitions"]) for stage, seconds in repetition.items()]  # fmt: skip


def summary_rows(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Summary table of the run results (``run_status.json``): per family, size, and timed task, the end-to-end
    time per repetition (sum of its stages) and each stage, with the task's budget (``budget_seconds``)."""
    summary: list[dict[str, Any]] = []
    for res in results:
        for task in TIMED_TASKS:
            r, row = res[task], dict(family=res["family"], k=res["k"], task=task)
            budget = RUN_BUDGET[task]
            if r["status"] != "completed":
                summary.append(row | dict(stage="end_to_end", status=r["status"], n="", q1="", median="", q3="", iqr="",
                                          minimum="", maximum="", budget_seconds=budget))  # fmt: skip
                continue
            totals = [sum(rep.values()) for rep in r["repetitions"]]
            summary.append(row | dict(stage="end_to_end", status="completed", **summarize(totals), budget_seconds=budget))
            for stage in r["repetitions"][0]:  # the stages the worker reported, in its order
                values = [rep[stage] for rep in r["repetitions"]]
                summary.append(row | dict(stage=stage, status="completed", **summarize(values), budget_seconds=budget))
    return summary


def summarize(values: list[float]) -> dict[str, Any]:
    """Descriptive statistics of the repetitions; quartiles (exclusive method) only for n >= 2."""
    q = statistics.quantiles(values, n=4) if len(values) >= 2 else None
    return dict(n=len(values), q1=q[0] if q else "", median=statistics.median(values), q3=q[2] if q else "",
                iqr=(q[2] - q[0]) if q else "", minimum=min(values), maximum=max(values))


def formula_row(res: dict[str, Any]) -> dict[str, Any] | None:
    """Formula, export, size, and resource statistics of one instance (from its symbolic or export run)."""
    symbolic, export = res["symbolic"], res["export"]
    info = symbolic if symbolic["status"] == "completed" else export
    if info["status"] != "completed":
        return None
    row = dict(family=res["family"], k=res["k"], valid_configurations=info.get("valid_configurations"),
               oracle_equivalent=info.get("oracle_equivalent"), solver_calls_per_run=info.get("solver_calls_per_run"),
               **info["formula"], **{f"def_{a}": b for a, b in info["definition_size"].items()})  # fmt: skip
    if export["status"] == "completed":
        row.update(export_completed=True, export_clauses=export["export"]["clauses"],
                   export_literals=export["export"]["literals"],
                   export_equivalent=export["export"]["equivalence"]["equivalent"])  # fmt: skip
    else:
        row.update(export_completed=False, export_clauses="", export_literals="", export_equivalent="")
    memory, heap = res["memory"], res["heap"]
    row.update(peak_working_set_mb=mebibytes(memory, "peak_working_set_bytes"),
               baseline_working_set_mb=mebibytes(memory, "baseline_working_set_bytes"),
               python_heap_peak_kb=round(heap["python_heap_peak_bytes"] / 1024, 1) if heap["status"] == "completed" else "")
    exhaustive = res["exhaustive"]
    if exhaustive["status"] == "completed":
        row.update(exhaustive_enumerated=exhaustive["enumerated_configurations"], exhaustive_groups=exhaustive.get("groups"),
                   exhaustive_oracle_mismatches=exhaustive["oracle_mismatches"])  # fmt: skip
    return row


def mebibytes(result: dict[str, Any], key: str) -> float | str:
    return round(result[key] / 2**20, 1) if result["status"] == "completed" else ""


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = list(dict.fromkeys(f for r in rows for f in r))
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
