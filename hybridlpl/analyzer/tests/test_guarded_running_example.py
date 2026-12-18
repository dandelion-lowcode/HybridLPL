"""The extended running example: an optional ``Guards`` domain feature adds a mandatory ``guard``
attribute to ``Transition``, and ``GraphicalGuards`` replaces the plain graphical edge by one that
displays and initializes the guard. The Transition intention requires at least one adequate
constructor. Expected outcomes follow from the three compatibility properties.
"""

from __future__ import annotations

from pathlib import Path

import pytest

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

FAMILY = family_dir("statemachine_guarded")
BASE = {
    "StateMachine": True, "Domain": True, "Notation": True, "Graphical": True, "Textual": True,
    "IdentifierNames": False, "Guards": False, "GraphicalStates": False, "GraphicalTransitions": False,
    "GraphicalGuards": False, "TextualStates": False, "TextualTransitions": False,
    "QuotedReferences": False,
}  # fmt: skip


def _on(*features: str) -> dict[str, bool]:
    return BASE | dict.fromkeys(features, True)


@pytest.fixture(scope="module")
def pipeline():
    reg, lfam, meta = load_hlpl_family(FAMILY / "family.hlpl")
    val = lift_family(reg, lfam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    info = solve_compatibility(cmod, meta["fm_z3"])
    _, cfgs = enumerate_uvl_configurations(Path(lfam.featureModel.uvlPath))
    return reg, lfam, meta, val, cmod, info, cfgs


def _product(pipeline, cfg):
    reg, lfam, _, _, cmod, _, cfgs = pipeline
    assert cfg in cfgs, "scenario must be a feature-model-valid configuration"
    d, ctx = derive_product_direct(reg, lfam, make_feature_configuration(reg, lfam.featureModel, cfg))
    report = analyze_product_ecore(reg, lfam, d, ctx)
    assert report["outcome"] == evaluate_compat_outcome(cmod, cfg), report
    return report


def test_both_analysis_paths_agree_on_every_configuration(pipeline) -> None:
    reg, lfam, _, val, cmod, _, cfgs = pipeline
    assert len(cfgs) == 96
    for i, cfg in enumerate(cfgs):
        fcfg = make_feature_configuration(reg, lfam.featureModel, cfg, cfg_id=f"g{i}")
        d1, ctx = derive_product_direct(reg, lfam, fcfg)
        d2, _ = specialize_lifted(reg, val, fcfg)
        assert _generic_ecore_signature(d1) == _generic_ecore_signature(d2)
        assert analyze_product_ecore(reg, lfam, d1, ctx)["outcome"] == evaluate_compat_outcome(cmod, cfg)


def test_domain_extension_without_guard_notation_breaks_coverage_and_initialization(pipeline) -> None:
    graphical = ("GraphicalStates", "GraphicalTransitions")
    assert _product(pipeline, _on(*graphical))["outcome"] == "COMPATIBLE"  # no domain extension
    report = _product(pipeline, _on(*graphical, "Guards"))
    assert report["outcome"] == "INCOMPATIBLE"
    assert any("guard" in m for m in report["coverage"])  # selected domain feature has no representation
    assert any("Transition" in m for m in report["initialization"])  # no adequate constructor


def test_guard_notation_repairs_the_product(pipeline) -> None:
    assert _product(pipeline, _on("GraphicalStates", "GraphicalTransitions", "GraphicalGuards", "Guards"))["outcome"] == "COMPATIBLE"


def test_notation_referring_to_absent_domain_element_is_structural(pipeline) -> None:
    report = _product(pipeline, _on("GraphicalStates", "GraphicalTransitions", "GraphicalGuards"))
    assert report["outcome"] == "INCOMPATIBLE"
    assert report["structural"] or report["coverage"] or report["initialization"]


def test_textual_constructor_without_guard_is_inadequate_alone_but_tolerated_beside_an_adequate_one(pipeline) -> None:
    textual = ("TextualStates", "TextualTransitions", "IdentifierNames")
    assert _product(pipeline, _on(*textual))["outcome"] == "COMPATIBLE"
    assert _product(pipeline, _on(*textual, "Guards"))["outcome"] == "INCOMPATIBLE"
    hybrid = _on("GraphicalStates", "GraphicalTransitions", "GraphicalGuards", "Guards",
                 "TextualTransitions", "QuotedReferences")  # fmt: skip
    assert _product(pipeline, hybrid)["outcome"] == "COMPATIBLE"  # at-least-one constructor suffices


def test_lexical_addressability_example_is_preserved(pipeline) -> None:
    states_graphical = ("GraphicalStates", "TextualTransitions")
    bad = _product(pipeline, _on(*states_graphical))
    assert bad["outcome"] == "INCOMPATIBLE" and any("STRING" in m for m in bad["addressability"])
    assert _product(pipeline, _on(*states_graphical, "QuotedReferences"))["outcome"] == "COMPATIBLE"
    assert _product(pipeline, _on(*states_graphical, "IdentifierNames"))["outcome"] == "COMPATIBLE"


def test_derived_constraints_state_the_domain_notation_dependency(pipeline) -> None:
    reg, lfam, meta, _, cmod, info, cfgs = pipeline
    clauses = export_uvl_constraints(reg, cmod, meta["fm_z3"], info, Path(lfam.featureModel.uvlPath))
    assert verify_export_equivalence(meta["fm_z3"], info, clauses)["equivalent"]

    def survives(cfg: dict[str, bool]) -> bool:
        return all(
            any((not cfg[p[1:]]) if p.startswith("!") else cfg[p] for p in (x.strip() for x in c.split(" | ")))
            for c in clauses
        )

    # A guard notation without the guard attribute, and a guard attribute without notation, are excluded.
    assert all(not survives(c) for c in cfgs if c["GraphicalGuards"] and not c["Guards"])
    assert all(not survives(c) for c in cfgs if c["Guards"] and not c["GraphicalGuards"] and c["GraphicalTransitions"])
