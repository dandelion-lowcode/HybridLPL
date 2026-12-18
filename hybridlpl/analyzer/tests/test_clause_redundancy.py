"""Export, final pass: clauses implied by the feature model and the other clauses are dropped.

The greedy cube enumeration of ``export_uvl_constraints`` is locally minimal per clause, but depending on Z3's
model choices it can keep a clause implied by the others (observed on the running example:
``!GuardInput | TextualTransitions``, implied by ``!GuardInput | Guards`` and ``!Guards | TextualTransitions``).
``drop_implied_clauses`` removes such clauses in a fixed order without changing the exported constraint.
"""

from __future__ import annotations

import random
from pathlib import Path

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_symbolic_analyzer import (
    derive_obligations,
    drop_implied_clauses,
    export_uvl_constraints,
    solve_compatibility,
    verify_export_equivalence,
)
from authoring.hlpl_parser import load_hlpl_family
from composition.lifted_ir import lift_family
from models.paths import family_dir

SIX_CLAUSES = [
    "Graphical | TextualStates",
    "GraphicalTransitions | TextualTransitions",
    "!TextualTransitions | !UnrestrictedNames | QuotedReferences",
    "!Guards | TextualTransitions",
    "!Guards | !GraphicalTransitions | GuardInput",
    "!GuardInput | Guards",
]
REDUNDANT = "!GuardInput | TextualTransitions"


def _set(clauses: list[str]) -> set[frozenset[str]]:
    return {frozenset(c.split(" | ")) for c in clauses}


def _running_example() -> tuple:
    reg, fam, meta = load_hlpl_family(family_dir("sm_example") / "family.hlpl")
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    sinfo = solve_compatibility(cmod, meta["fm_z3"])
    return reg, fam, meta, cmod, sinfo


def test_running_example_exports_exactly_six_clauses() -> None:
    reg, fam, meta, cmod, sinfo = _running_example()
    clauses = export_uvl_constraints(reg, cmod, meta["fm_z3"], sinfo, Path(fam.featureModel.uvlPath))
    assert len(clauses) == 6 and _set(clauses) == _set(SIX_CLAUSES)
    assert _set([dc.uvlText for dc in cmod.derivedConstraints]) == _set(SIX_CLAUSES)


def test_implied_clause_is_dropped_in_any_order() -> None:
    _, _, meta, cmod, sinfo = _running_example()
    rng = random.Random(7)
    for _ in range(5):
        given = [*SIX_CLAUSES, REDUNDANT]
        rng.shuffle(given)
        kept = drop_implied_clauses(cmod, meta["fm_z3"], sinfo["sym_map"], given)
        assert sorted(kept) == sorted(SIX_CLAUSES)
        assert verify_export_equivalence(meta["fm_z3"], sinfo, kept)["equivalent"]
        assert verify_export_equivalence(meta["fm_z3"], sinfo, given)["equivalent"]


def test_irredundant_set_is_unchanged() -> None:
    _, _, meta, cmod, sinfo = _running_example()
    assert drop_implied_clauses(cmod, meta["fm_z3"], sinfo["sym_map"], list(SIX_CLAUSES)) == SIX_CLAUSES
