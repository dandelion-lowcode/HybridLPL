"""One RQ3 measurement in a fresh process: ``python -m evaluation.rq3_worker --family F --k K --task T``.

Tasks (see results/rq3/benchmark_definitions.md): ``symbolic``, ``export``, ``exhaustive``,
``memory`` and ``heap``. ``F`` is a parametric benchmark (``ParametricHybrid``, ``SharedCoupledHybrid``) or
a published family ``corpus:<source>/<label>`` under ``datasets/`` (``--k`` is then ignored). Prints
one ``{"progress": ...}`` line after every run (warm-ups included), so the orchestrator can enforce its
per-run budget, and the result as one JSON object on the last stdout line.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import tempfile
import time
import tracemalloc
from ctypes import wintypes
from pathlib import Path
from typing import Any

import z3
from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import (
    derive_obligations,
    export_uvl_constraints,
    solve_compatibility,
    verify_export_equivalence,
)
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.direct_derive import (
    derive_product_direct,
    group_by_active_modules,
    make_feature_configuration,
)
from composition.lifted_ir import lift_family
from flamapy.core.exceptions import FlamaException
from flamapy.metamodels.bdd_metamodel.operations import BDDConfigurationsNumber
from flamapy.metamodels.bdd_metamodel.transformations import FmToBDD
from flamapy.metamodels.fm_metamodel.transformations import UVLReader
from models.paths import published_dir
from scripts.benchmark_scalability import (
    _expected_oracle_ok,
    _expected_oracle_z3,
    build_ecore_parametric_family,
    build_ecore_shared_coupled_family,
)

from evaluation.rq1_specification_reuse import module_units

BENCHMARKS: dict[str, Any] = {"ParametricHybrid": build_ecore_parametric_family,
                              "SharedCoupledHybrid": build_ecore_shared_coupled_family}  # fmt: skip
CORPUS_PREFIX = "corpus:"
TASKS = ["symbolic", "export", "exhaustive", "memory", "heap"]
SYMBOLIC_WARM_UPS, EXHAUSTIVE_WARM_UPS = 2, 1
EXPORT_EQUIVALENCE_TIMEOUT_MS = 120_000


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--family", required=True, help="ParametricHybrid, SharedCoupledHybrid, or corpus:<source>/<label>")
    parser.add_argument("--k", type=int, default=0)
    parser.add_argument("--task", required=True, choices=TASKS)
    args = parser.parse_args()
    count_solver_calls()
    run = {"symbolic": lambda: run_symbolic(args.family, args.k, with_export=False),
           "export": lambda: run_symbolic(args.family, args.k, with_export=True),
           "exhaustive": lambda: run_exhaustive(args.family, args.k),
           "memory": lambda: run_memory(args.family, args.k),
           "heap": lambda: run_heap(args.family, args.k)}[args.task]  # fmt: skip
    print(json.dumps(dict(family=args.family, k=args.k, task=args.task, **run())))


def report_progress(run: int) -> None:
    print(json.dumps({"progress": run}), flush=True)


def measured_repetitions(task: str, first_seconds: float) -> int:
    """Measured repetitions, decided by the first measured run."""
    if task == "exhaustive":
        return 5 if first_seconds < 2 else 3 if first_seconds < 30 else 1
    return 10 if first_seconds < 10 else 3


# --- families ---------------------------------------------------------------------------------------------


def builder(name: str) -> Any:
    """``build(k, tmp) -> (registry, family, feature-model Z3 encoding, UVL path)``."""
    return published_builder(name.removeprefix(CORPUS_PREFIX)) if is_published(name) else BENCHMARKS[name]


def published_builder(key: str) -> Any:
    def build(_k: int, _tmp: Path) -> tuple[Any, Any, Any, Path]:
        path = published_dir(*key.split("/", 1)) / "family" / "family.hlpl"
        reg, family, meta = load_hlpl_family(path)
        return reg, family, meta["fm_z3"], path.with_name("family.uvl")

    return build


def is_published(name: str) -> bool:
    return name.startswith(CORPUS_PREFIX)


def feature_count(name: str, k: int) -> int | None:
    """Features (without the root) of the benchmark ``name`` built at size ``k``; None if it has no feature
    model at that size (an empty feature group is not valid UVL)."""
    with tempfile.TemporaryDirectory() as td:
        try:
            _, family, _, _ = BENCHMARKS[name](k, Path(td))
        except FlamaException:
            return None
        return len(family.featureModel.features) - 1


# --- symbolic analysis ------------------------------------------------------------------------------------


SOLVER_CALLS = 0


def count_solver_calls() -> None:
    original = z3.Solver.check

    def counting(self, *args, **kwargs):  # noqa: ANN001
        global SOLVER_CALLS
        SOLVER_CALLS += 1
        return original(self, *args, **kwargs)

    z3.Solver.check = counting  # type: ignore[method-assign]


def run_symbolic(name: str, k: int, with_export: bool) -> dict[str, Any]:
    task = "export" if with_export else "symbolic"
    repetitions: list[dict[str, float]] = []
    with tempfile.TemporaryDirectory() as td:
        run, planned = 0, 1
        while run < SYMBOLIC_WARM_UPS + planned:
            before = SOLVER_CALLS
            stages, context = symbolic_pipeline(name, k, Path(td), with_export)
            calls_per_run = SOLVER_CALLS - before
            if run >= SYMBOLIC_WARM_UPS:
                repetitions.append(stages)
                if run == SYMBOLIC_WARM_UPS:
                    planned = measured_repetitions(task, sum(stages.values()))
            report_progress(run)
            run += 1
        result: dict[str, Any] = dict(repetitions=repetitions, oracle_equivalent=verify_oracle(name, k, context),
                                      formula=formula_stats(context["model"]),
                                      definition_size=definition_size(context["family"]),
                                      valid_configurations=valid_configuration_count(context["uvl"]),
                                      solver_calls_per_run=calls_per_run)  # fmt: skip
        if with_export:
            result["export"] = export_stats(context)
    return result


def symbolic_pipeline(name: str, k: int, tmp: Path, with_export: bool) -> tuple[dict[str, float], dict[str, Any]]:
    """One timed run of the symbolic analysis (each stage separately), and what it built."""
    t0 = time.perf_counter()
    reg, family, fm_z3, uvl = builder(name)(k, tmp)
    t1 = time.perf_counter()
    lifted = lift_family(reg, family)
    t2 = time.perf_counter()
    capabilities, _ = derive_guarded_capabilities(reg, lifted)
    t3 = time.perf_counter()
    model = derive_obligations(reg, lifted, capabilities)
    t4 = time.perf_counter()
    solution = solve_compatibility(model, fm_z3)
    t5 = time.perf_counter()
    stages = dict(load=t1 - t0, lift=t2 - t1, capabilities=t3 - t2, obligations=t4 - t3, solve=t5 - t4)
    context: dict[str, Any] = dict(family=family, fm_z3=fm_z3, uvl=uvl, model=model, solution=solution)
    if with_export:
        context["clauses"] = export_uvl_constraints(reg, model, fm_z3, solution, uvl)
        stages["export"] = time.perf_counter() - t5
    return stages, context


def verify_oracle(name: str, k: int, context: dict[str, Any]) -> bool | None:
    """The compatible-outcome formula is equivalent to the benchmark's independently written oracle."""
    if is_published(name):
        return None  # no independent oracle for a published family
    expected = _expected_oracle_z3(name, k, context["solution"]["sym_map"])
    solver = z3.Solver()
    solver.add(context["fm_z3"], context["solution"]["z3_by_out"]["COMPATIBLE"] != expected)
    return solver.check() == z3.unsat


def export_stats(context: dict[str, Any]) -> dict[str, Any]:
    clauses = context["clauses"]
    z3.set_param("timeout", EXPORT_EQUIVALENCE_TIMEOUT_MS)
    return dict(completed=True, clauses=len(clauses), literals=sum(len(c.split(" | ")) for c in clauses),
                equivalence=verify_export_equivalence(context["fm_z3"], context["solution"], clauses))


def formula_stats(model: Any) -> dict[str, int]:
    """Size of the outcome formulas as a tree (with repetition) and as a shared DAG."""
    sizes: dict[str, int] = {}
    variables: set[str] = set()

    def tree(n: Any) -> int:
        if n.id not in sizes:
            if n.eClass.name == "FeatureRef":
                variables.add(n.feature.name)
            sizes[n.id] = 1 + sum(tree(c) for c in operands(n))
        return sizes[n.id]

    tree_size = sum(tree(r.condition) for r in model.outcomeRegions)
    return dict(obligations=len(model.obligations), variables=len(variables), tree_size=tree_size, dag_size=len(sizes))


def operands(n: Any) -> list[Any]:
    kind = n.eClass.name
    if kind == "Not":
        return [n.operand]
    if kind in ("And", "Or"):
        return list(n.operands)
    if kind in ("Implies", "Iff"):
        return [n.left, n.right]
    return []


def definition_size(family: Any) -> dict[str, Any]:
    try:
        c = module_units(family, list(family.modules)).counts()
        return dict(modules=len(family.modules), features=len(family.featureModel.features), classes=c["AS1"],
                    attributes=c["AS2"], references=c["AS3"], mappings=c["GR1"] + c["GR2"], productions=c["TX1"],
                    production_calls=c["TX4"], reference_sites=c["TX3"],
                    intentions=sum(len(m.intentions) for m in family.modules))  # fmt: skip
    except Exception as exc:  # recorded, never fatal
        return {"error": f"{type(exc).__name__}: {exc}"}


def valid_configuration_count(uvl: Path) -> int | None:
    """Model count from the feature model (BDD), independent of any 2**k assumption."""
    try:
        bdd = FmToBDD(UVLReader(str(uvl)).transform()).transform()
        return int(BDDConfigurationsNumber().execute(bdd).get_result())
    except Exception:
        return None


# --- exhaustive analysis ----------------------------------------------------------------------------------


def run_exhaustive(name: str, k: int) -> dict[str, Any]:
    """Grouped exhaustive baseline: enumerate the valid configurations, group them by their set of active
    modules (all configurations of a group derive the same product), then derive and analyze one product per
    group. The grouping is a measured stage."""
    repetitions: list[dict[str, float]] = []
    with tempfile.TemporaryDirectory() as td:
        run, planned = 0, 1
        while run < EXHAUSTIVE_WARM_UPS + planned:
            stages, groups, outcomes = exhaustive_pipeline(name, k, Path(td))
            if run == 0:
                configurations = sum(len(members) for members in groups.values())
                mismatches = None if is_published(name) else oracle_mismatches(name, k, groups, outcomes)
            if run >= EXHAUSTIVE_WARM_UPS:
                repetitions.append(stages)
                if run == EXHAUSTIVE_WARM_UPS:
                    planned = measured_repetitions("exhaustive", sum(stages.values()))
            report_progress(run)
            run += 1
    return dict(repetitions=repetitions, enumerated_configurations=configurations, groups=len(groups),
                oracle_mismatches=mismatches)


def exhaustive_pipeline(name: str, k: int, tmp: Path) -> tuple[dict[str, float], dict, dict]:
    """One timed run: stages, the configuration groups, and each group's outcome."""
    t0 = time.perf_counter()
    reg, family, _, uvl = builder(name)(k, tmp)
    t1 = time.perf_counter()
    _, configurations = enumerate_uvl_configurations(uvl)
    t2 = time.perf_counter()
    groups = group_by_active_modules(family, configurations)
    t3 = time.perf_counter()
    derive_seconds = analyze_seconds = 0.0
    outcomes: dict[frozenset[str], str] = {}
    for key, members in reg.released(groups.items()):
        a = time.perf_counter()
        product, context = derive_product_direct(reg, family, make_feature_configuration(reg, family.featureModel, members[0]))
        b = time.perf_counter()
        outcomes[key] = analyze_product_ecore(reg, family, product, context)["outcome"]
        derive_seconds += b - a
        analyze_seconds += time.perf_counter() - b
    stages = dict(load=t1 - t0, enumerate=t2 - t1, group=t3 - t2, derive=derive_seconds, analyze=analyze_seconds)
    return stages, groups, outcomes


def oracle_mismatches(name: str, k: int, groups: dict, outcomes: dict) -> int:
    return sum(1 for key, members in groups.items() for c in members
               if (outcomes[key] == "COMPATIBLE") != _expected_oracle_ok(name, k, c))  # fmt: skip


# --- resources --------------------------------------------------------------------------------------------


def run_memory(name: str, k: int) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as td:
        baseline, _ = working_set()
        symbolic_pipeline(name, k, Path(td), False)
        current, peak = working_set()
    return dict(baseline_working_set_bytes=baseline, peak_working_set_bytes=peak, final_working_set_bytes=current)


def run_heap(name: str, k: int) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as td:
        tracemalloc.start()
        symbolic_pipeline(name, k, Path(td), False)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
    return dict(python_heap_peak_bytes=peak)


class _Counters(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t)]  # fmt: skip


def working_set() -> tuple[int, int]:
    """(current, peak) working set of this process in bytes (Windows)."""
    kernel32, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Counters), wintypes.DWORD]
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    counters = _Counters()
    counters.cb = ctypes.sizeof(counters)
    if not psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        raise OSError("GetProcessMemoryInfo failed")
    return counters.WorkingSetSize, counters.PeakWorkingSetSize


if __name__ == "__main__":
    main()
