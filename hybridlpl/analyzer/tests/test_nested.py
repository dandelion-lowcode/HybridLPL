"""Genuine hierarchical variability: OR group, alternative group, mandatory child of an optional
feature, optional descendants of optional features, and a cross-tree exclusion between branches.

The feature-model semantics are checked against a manually written truth predicate, independently of
the UVL importer, and then against both consumers of the model: the configuration enumeration
(used by exhaustive analysis) and the Z3 formula (used by symbolic analysis).
"""

from __future__ import annotations

import itertools
from pathlib import Path

import z3

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import (
    derive_obligations,
    evaluate_compat_outcome,
    export_uvl_constraints,
    solve_compatibility,
    verify_export_equivalence,
)
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family, specialize_lifted
from fixtures.paths import family_dir
from fixtures.signatures import _generic_ecore_signature

FAMILY = family_dir("statemachine_nested")
FEATURES = [
    "StateMachine", "Domain", "IdentifierNames", "Notation", "Graphical", "GraphicalStates",
    "GraphicalTransitions", "Textual", "TextualStates", "TextualTransitions", "References",
    "BareReferences", "QuotedReferences",
]  # fmt: skip


def valid(c: dict[str, bool]) -> bool:
    """Manual truth conditions of the feature model (written from its intended meaning)."""
    child_needs_parent = [
        ("Domain", "StateMachine"), ("Notation", "StateMachine"),
        ("IdentifierNames", "Domain"), ("Graphical", "Notation"), ("Textual", "Notation"),
        ("GraphicalStates", "Graphical"), ("GraphicalTransitions", "GraphicalStates"),
        ("TextualStates", "Textual"), ("TextualTransitions", "Textual"),
        ("References", "TextualTransitions"),
        ("BareReferences", "References"), ("QuotedReferences", "References"),
    ]  # fmt: skip
    return (
        c["StateMachine"]
        and all(not c[ch] or c[pa] for ch, pa in child_needs_parent)  # parent absent => child absent
        and c["Domain"] and c["Notation"]  # mandatory children of the root
        and (c["Graphical"] or c["Textual"])  # OR group
        and (c["References"] == c["TextualTransitions"])  # mandatory child of an optional feature
        and (not c["References"] or (c["BareReferences"] != c["QuotedReferences"]))  # alternative group
        and (not c["IdentifierNames"] or not c["QuotedReferences"])  # cross-tree exclusion
    )


def _assignments():
    for bits in itertools.product([False, True], repeat=len(FEATURES)):
        yield dict(zip(FEATURES, bits, strict=True))


def test_feature_model_matches_manual_truth_conditions() -> None:
    reg, lfam, meta = load_hlpl_family(FAMILY / "family.hlpl")
    _, enumerated = enumerate_uvl_configurations(Path(lfam.featureModel.uvlPath))
    expected = [c for c in _assignments() if valid(c)]
    assert len(expected) == 46  # 27 notation combinations x 2 name restrictions - 8 excluded
    as_key = lambda c: tuple(c[f] for f in FEATURES)  # noqa: E731
    assert {as_key(c) for c in enumerated} == {as_key(c) for c in expected}
    assert len(enumerated) == len(expected)

    # The Z3 formula used by symbolic analysis must characterize the same configurations.
    solver = z3.Solver()
    solver.add(meta["fm_z3"])
    syms = {f: z3.Bool(f) for f in FEATURES}
    for c in _assignments():
        lits = [syms[f] if v else z3.Not(syms[f]) for f, v in c.items()]
        assert (solver.check(*lits) == z3.sat) == valid(c), c


def test_named_variability_scenarios() -> None:
    base = dict.fromkeys(FEATURES, False) | {"StateMachine": True, "Domain": True, "Notation": True}
    on = lambda *fs: base | dict.fromkeys(fs, True)  # noqa: E731
    assert valid(on("Graphical"))  # parent selected, children absent
    assert valid(on("Graphical", "GraphicalStates", "GraphicalTransitions"))  # parent and child selected
    assert not valid(on("GraphicalStates"))  # parent absent, child selected
    assert not valid(on())  # OR group needs a member
    assert valid(on("Graphical", "Textual"))  # several OR members
    assert not valid(on("Textual", "TextualTransitions", "References"))  # alternative needs exactly one
    assert not valid(on("Textual", "TextualTransitions", "References", "BareReferences", "QuotedReferences"))
    assert not valid(on("Textual", "TextualTransitions", "BareReferences"))  # mandatory child missing
    assert valid(on("Textual", "TextualTransitions", "References", "QuotedReferences"))
    assert not valid(on("Textual", "TextualTransitions", "References", "QuotedReferences", "IdentifierNames"))


def _pipeline():
    reg, lfam, meta = load_hlpl_family(FAMILY / "family.hlpl")
    val = lift_family(reg, lfam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    info = solve_compatibility(cmod, meta["fm_z3"])
    _, cfgs = enumerate_uvl_configurations(Path(lfam.featureModel.uvlPath))
    return reg, lfam, meta, val, cmod, info, cfgs


def test_direct_and_symbolic_analysis_agree_on_nested_family() -> None:
    reg, lfam, meta, val, cmod, info, cfgs = _pipeline()
    outcomes = {}
    for i, c in enumerate(cfgs):
        fcfg = make_feature_configuration(reg, lfam.featureModel, c, cfg_id=f"n{i}")
        d1, ctx = derive_product_direct(reg, lfam, fcfg)
        d2, _ = specialize_lifted(reg, val, fcfg)
        assert _generic_ecore_signature(d1) == _generic_ecore_signature(d2)
        report = analyze_product_ecore(reg, lfam, d1, ctx)
        assert report["outcome"] == evaluate_compat_outcome(cmod, c), (c, report)
        outcomes[tuple(sorted(f for f, v in c.items() if v))] = report["outcome"]
    assert {"COMPATIBLE", "INCOMPATIBLE"} <= set(outcomes.values())

    def outcome_of(*selected: str) -> str:
        key = tuple(sorted({"StateMachine", "Domain", "Notation", *selected}))
        return outcomes[key]

    # Expected outcomes follow from the properties, not from analyzer output.
    assert outcome_of("Graphical", "GraphicalStates", "GraphicalTransitions") == "COMPATIBLE"
    assert outcome_of("Graphical") == "INCOMPATIBLE"  # notation selected, no mapping: no representation
    text = ("Textual", "TextualStates", "TextualTransitions", "References")
    assert outcome_of(*text, "BareReferences") == "INCOMPATIBLE"  # names may contain spaces; ID terminal
    assert outcome_of(*text, "BareReferences", "IdentifierNames") == "COMPATIBLE"
    assert outcome_of(*text, "QuotedReferences") == "COMPATIBLE"


def test_exported_constraints_refer_to_nested_features_and_are_exact() -> None:
    reg, lfam, meta, val, cmod, info, cfgs = _pipeline()
    clauses = export_uvl_constraints(reg, cmod, meta["fm_z3"], info, Path(lfam.featureModel.uvlPath))
    assert verify_export_equivalence(meta["fm_z3"], info, clauses)["equivalent"]
    mentioned = {p.strip().lstrip("!") for c in clauses for p in c.split(" | ")}
    nested = {"Graphical", "Textual", "References", "BareReferences", "QuotedReferences", "GraphicalStates"}
    assert mentioned & nested, clauses
