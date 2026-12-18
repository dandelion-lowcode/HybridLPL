"""Feature-constraint export: the exported clauses must exclude exactly the incompatible products.

Conservative exclusion is ``F and not B and not I`` (B: checked composition and structural failures,
excluded even where an unsupported construct makes the outcome UNSUPPORTED; I: established
incompatibility); undetermined products, and unsupported ones without such a failure, are *not*
excluded. Equivalence is established by the solver on the exported UVL text; ``unknown`` fails.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_symbolic_analyzer import (
    derive_obligations,
    evaluate_compat_outcome,
    export_uvl_constraints,
    solve_compatibility,
    verify_export_equivalence,
)
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.lifted_ir import lift_family
from fixtures.nested_variants import nested_family
from fixtures.paths import family_dir

FAMILIES = [
    "statemachine",
    "statemachine_extended",
    "statemachine_no_unique",
    "project_workloads",
    "guarded_workflows",
    "guarded_workflows_modular",
]


def _export(directory: Path):
    reg, lfam, meta = load_hlpl_family(directory / "family.hlpl")
    val = lift_family(reg, lfam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    info = solve_compatibility(cmod, meta["fm_z3"])
    clauses = export_uvl_constraints(reg, cmod, meta["fm_z3"], info, Path(lfam.featureModel.uvlPath))
    return cmod, meta, info, clauses, lfam


def _check(directory: Path):
    cmod, meta, info, clauses, lfam = _export(directory)
    proof = verify_export_equivalence(meta["fm_z3"], info, clauses)
    assert proof["equivalent"], (proof, clauses)
    return cmod, clauses, lfam


@pytest.mark.parametrize("family", FAMILIES)
def test_exported_constraints_equivalent_on_corpus(family: str, examples: Path) -> None:
    cmod, clauses, lfam = _check(family_dir(family))
    _, configs = enumerate_uvl_configurations(Path(lfam.featureModel.uvlPath))
    outcomes = [evaluate_compat_outcome(cmod, c) for c in configs]
    # Undetermined and unsupported products are retained: only INCOMPATIBLE ones are excluded.
    assert "UNSUPPORTED" not in outcomes
    # The three formerly UNDETERMINED guarded_workflows products lay outside the flat fragment only; the
    # nested-containment fragment establishes their failures (test_undetermined_products_are_retained).
    assert "UNDETERMINED" not in outcomes


def test_undetermined_products_are_retained(tmp_path: Path) -> None:
    """A mandatory containment cycle leaves the realizable fragment: its failed design conditions are
    UNDETERMINED and the exported constraints keep those products."""
    cmod, clauses, lfam = _check(nested_family(tmp_path, "cycle", key=False).parent)
    _, configs = enumerate_uvl_configurations(Path(lfam.featureModel.uvlPath))
    outcomes = [evaluate_compat_outcome(cmod, c) for c in configs]
    # the cycle (Ext) with or without Ids; step 3 made the key a family parameter (4 configurations, was 8)
    assert outcomes.count("UNDETERMINED") == 2 and "INCOMPATIBLE" in outcomes and clauses


def test_no_incompatible_products_exports_nothing(copy_example) -> None:
    d = copy_example()
    hlpl = d / "family.hlpl"
    text = hlpl.read_text(encoding="utf-8")
    for line in (
        "initialize State\n",
        "initialize Transition\n",
        "address Transition.source at every site\n",
        "address Transition.target at every site\n",
    ):
        text = text.replace(line, "")
    hlpl.write_text(text, encoding="utf-8")
    cmod, clauses, lfam = _check(d)
    assert clauses == []
    _, configs = enumerate_uvl_configurations(Path(lfam.featureModel.uvlPath))
    assert {evaluate_compat_outcome(cmod, c) for c in configs} == {"COMPATIBLE"}


def test_all_products_incompatible_exports_contradiction(copy_example) -> None:
    d = copy_example()
    hlpl = d / "family.hlpl"
    hlpl.write_text(
        hlpl.read_text(encoding="utf-8").replace(
            "address Transition.source at every site",
            "address Transition.source at every site, with at least one site",
        ),
        encoding="utf-8",
    )
    uvl = d / "family.uvl"
    uvl.write_text(uvl.read_text(encoding="utf-8") + "    !TextualTransitions\n", encoding="utf-8")
    cmod, clauses, lfam = _check(d)
    assert clauses == ["StateMachine & !StateMachine"]
    _, configs = enumerate_uvl_configurations(Path(lfam.featureModel.uvlPath))
    assert configs and {evaluate_compat_outcome(cmod, c) for c in configs} == {"INCOMPATIBLE"}


def test_feature_model_without_valid_configuration(copy_example) -> None:
    d = copy_example()
    uvl = d / "family.uvl"
    uvl.write_text(uvl.read_text(encoding="utf-8") + "    !StateMachine\n", encoding="utf-8")
    cmod, meta, info, clauses, _ = _export(d)
    assert clauses == []  # nothing to exclude from an empty product space
    assert verify_export_equivalence(meta["fm_z3"], info, clauses)["equivalent"]


def test_verifier_rejects_wrong_clauses(copy_example) -> None:
    """The verifier must fail on a clause set that excludes a compatible product or too little."""
    d = copy_example()
    cmod, meta, info, clauses, _ = _export(d)
    assert clauses
    assert not verify_export_equivalence(meta["fm_z3"], info, [])["equivalent"]
    assert not verify_export_equivalence(meta["fm_z3"], info, clauses + ["!StateMachine"])["equivalent"]


def test_several_overlapping_incompatibilities(copy_example) -> None:
    """Uniqueness removal and lexical mismatch overlap; the export remains exact."""
    d = copy_example()
    hlpl = d / "family.hlpl"
    hlpl.write_text(
        hlpl.read_text(encoding="utf-8").replace("unique State.name within root\n", ""),
        encoding="utf-8",
    )
    cmod, clauses, _ = _check(d)
    assert len(clauses) >= 1
