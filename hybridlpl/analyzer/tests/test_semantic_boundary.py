"""Regressions for the semantic boundary of the analysis (independent audit, findings A02 to A08).

Each case is a small variant of the hierarchical running example, built in a temporary directory.
For every feature-model-valid configuration of a variant, the product analysis and the symbolic
analysis must agree; the expected outcome of the configuration under test is stated beforehand.
Agreement with the reference semantics is checked by ``evaluation/focused_examples_reference.py``.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import cast

import pytest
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
from composition.lifted_ir import lift_family
from fixtures.boundary_variants import (
    GRAPHICAL,
    SOURCE,
    REQUIRE_STATE,
    STATES_CONTAINMENT,
    TEXTUAL,
    UNRESTRICTED_TEXTUAL,
    replace_once,
    variant,
)
from fixtures.boundary_variants import description_variant as _description
from fixtures.boundary_variants import machine_reference_variant as _machine_reference
from fixtures.paths import ANALYZER


def analyze_all(path: Path) -> dict:
    reg, fam, meta = load_hlpl_family(path)
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    _, cfgs = enumerate_uvl_configurations(Path(fam.featureModel.uvlPath))
    reports = {}
    for i, cfg in enumerate(cfgs):
        dlang, ctx = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg, cfg_id=f"b{i}"))
        rep = analyze_product_ecore(reg, fam, dlang, ctx)
        rep["symbolic"] = evaluate_compat_outcome(cmod, cfg)
        reports[json.dumps(cfg, sort_keys=True)] = rep
    disagreements = [(k, r["outcome"], r["symbolic"]) for k, r in reports.items() if r["outcome"] != r["symbolic"]]
    return dict(reports=reports, disagreements=disagreements, reg=reg, fam=fam, meta=meta, cmod=cmod)


def outcome(result: dict, cfg: dict) -> dict:
    return result["reports"][json.dumps(cfg, sort_keys=True)]


# --- A04: explicit attribute coverage, independent of initialization --------------------------------


@pytest.mark.parametrize(("represented", "explicit", "expected"), [
    (False, True, "INCOMPATIBLE"),  # coverage fails alone: the optional attribute needs no constructor
    (True, True, "COMPATIBLE"),
    (False, False, "COMPATIBLE"),  # internal attribute without explicit intention: nothing required
])
def test_explicit_attribute_coverage(tmp_path: Path, represented: bool, explicit: bool, expected: str) -> None:
    res = analyze_all(_description(tmp_path, represented, explicit))
    assert res["disagreements"] == []
    rep = outcome(res, TEXTUAL)
    assert rep["outcome"] == expected
    assert rep["initialization"] == [] and rep["addressability"] == []
    assert bool(rep["coverage"]) == (expected == "INCOMPATIBLE")


def test_disabled_representation_intention_imposes_nothing(tmp_path: Path) -> None:
    path = _description(tmp_path, represented=False, explicit=True)
    reg, fam, _ = load_hlpl_family(path)
    for m in fam.modules:
        for intent in m.intentions:
            if intent.eClass.name == "RepresentationRequirement" and getattr(intent.element, "name", "") == "description":
                intent.required = False
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    dlang, ctx = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, TEXTUAL))
    assert analyze_product_ecore(reg, fam, dlang, ctx)["outcome"] == evaluate_compat_outcome(cmod, TEXTUAL) == "COMPATIBLE"


# --- A03 (step 3): no root, so no schema-proved singleton; a target needs a key -------------------------


def test_formerly_root_target_needs_a_key(tmp_path: Path) -> None:
    # step 3 (no root): StateMachine is no longer a singleton, so its name must be a key (Lean
    # `single_valued_target_without_key_incompat`); before, the root made it unique without a key
    res = analyze_all(_machine_reference(tmp_path))
    assert res["disagreements"] == []
    rep = outcome(res, TEXTUAL)
    assert rep["outcome"] == "INCOMPATIBLE"
    assert any("uniqueness" in m for m in rep["addressability"]), rep["addressability"]


def test_formerly_root_target_with_a_key_is_compatible(tmp_path: Path) -> None:
    res = analyze_all(_machine_reference(tmp_path, key=True))
    assert res["disagreements"] == []
    rep = outcome(res, TEXTUAL)
    assert rep["outcome"] == "COMPATIBLE", rep["addressability"]


def test_formerly_root_target_still_needs_a_forced_name(tmp_path: Path) -> None:
    res = analyze_all(_machine_reference(tmp_path, name_lower=0, key=True))
    assert res["disagreements"] == []
    rep = outcome(res, TEXTUAL)
    assert rep["outcome"] == "INCOMPATIBLE"
    assert any("presence not forced" in m for m in rep["addressability"])


# --- A02: constructs outside the abstraction never yield a proved addressability failure ------------


def test_empty_containment_role_is_not_realizable(tmp_path: Path) -> None:
    # the empty role also makes the textual attachment structurally invalid (an established failure)
    path = variant(tmp_path, "upper_bound_0",
                   ecore=lambda s: replace_once(s, STATES_CONTAINMENT, STATES_CONTAINMENT.replace('upperBound="-1" containment="true"', 'upperBound="0" containment="true"')))  # fmt: skip
    res = analyze_all(path)
    assert res["disagreements"] == []
    rep = outcome(res, UNRESTRICTED_TEXTUAL)  # identifier-only references to unrestricted names
    assert not rep["exact_fragment"]
    assert rep["addressability"] == [] and rep["undetermined"]  # the lexical failure is not proved
    assert rep["outcome"] == "INCOMPATIBLE" and rep["structural"]


@pytest.mark.parametrize(("label", "containment", "relaxed"), [
    ("bounded upper", 'upperBound="5" containment="true"', False),  # upper bound >= 2: many
    ("lower bound 2", 'lowerBound="2" upperBound="-1" containment="true"', True),  # relaxed to 1..*
])
def test_cardinality_flavors_stay_exact(tmp_path: Path, label: str, containment: str, relaxed: bool) -> None:
    path = variant(tmp_path, label.replace(" ", "_"),
                   ecore=lambda s: replace_once(s, STATES_CONTAINMENT, STATES_CONTAINMENT.replace('upperBound="-1" containment="true"', containment)))  # fmt: skip
    res = analyze_all(path)
    assert res["disagreements"] == []
    rep = outcome(res, UNRESTRICTED_TEXTUAL)  # identifier-only references to unrestricted names
    assert rep["exact_fragment"]
    assert rep["addressability"] and rep["outcome"] == "INCOMPATIBLE"  # the lexical failure is proved
    assert bool(rep["relaxed_multiplicities"]) == relaxed


def test_multivalued_naming_attribute_is_unsupported(tmp_path: Path) -> None:
    key = 'lowerBound="1" iD="true"'  # the key attribute State.name
    path = variant(tmp_path, "multi", ecore=lambda s: replace_once(s, key, 'lowerBound="1" upperBound="-1" iD="true"'))
    res = analyze_all(path)
    assert res["disagreements"] == []
    assert outcome(res, TEXTUAL)["outcome"] == "UNSUPPORTED"


def test_non_global_key_is_unsupported(tmp_path: Path) -> None:
    path = variant(tmp_path, "key")
    reg, fam, _ = load_hlpl_family(path)
    owner_kind = reg.cls("constraints", "ScopeKind").OWNER
    for m in fam.modules:
        for cst in m.constraints:
            if cst.eClass.name == "UniqueNameConstraint":
                cst.context.kind = owner_kind
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    dlang, ctx = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, TEXTUAL))
    assert analyze_product_ecore(reg, fam, dlang, ctx)["outcome"] == evaluate_compat_outcome(cmod, TEXTUAL) == "UNSUPPORTED"


def test_class_visibility_override_is_unsupported(tmp_path: Path) -> None:
    res = analyze_all(variant(tmp_path, "vis", hlpl=lambda s: replace_once(s, REQUIRE_STATE, REQUIRE_STATE + "internal State\n")))
    assert res["disagreements"] == []
    assert outcome(res, GRAPHICAL)["outcome"] == "UNSUPPORTED"


# --- A08: effective refinements are checked structurally on both paths -------------------------------

NO_ADDR = lambda s: s.replace("address Transition.source at every site\n", "").replace(  # noqa: E731
    "address Transition.target at every site\n", "")


@pytest.mark.parametrize(("old", "new"), [
    ("replace terminal Transition.source with STRING", "replace terminal Transition.source with INT"),
], ids=["reference terminal"])  # step 3: `restrict node` / `restrict assignment` (input domain, assignment terminal) removed
def test_refined_values_are_checked_symbolically(tmp_path: Path, old: str, new: str) -> None:
    res = analyze_all(variant(tmp_path, "ref", hlpl=lambda s: replace_once(NO_ADDR(s), old, new)))
    assert res["disagreements"] == []
    assert any(r["outcome"] == "INCOMPATIBLE" and r["structural"] for r in res["reports"].values())


# --- A06: composition conflicts are excluded even where the outcome is UNSUPPORTED --------------------


def test_conflict_with_unsupported_construct_is_still_excluded(tmp_path: Path) -> None:
    # Two simultaneously active, contradictory reference-terminal refinements (a composition conflict)
    # together with an unsupported key in the same configurations.
    conflict = "\nmodule mod_conflict {\n  replace terminal Transition.source with ID\n}\nactivate mod_conflict when QuotedReferences\n"
    path = variant(tmp_path, "conflict", hlpl=lambda s: s + conflict)
    reg, fam, meta = load_hlpl_family(path)
    owner_kind = reg.cls("constraints", "ScopeKind").OWNER
    for m in fam.modules:
        for cst in m.constraints:
            if cst.eClass.name == "UniqueNameConstraint":
                cst.context.kind = owner_kind
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    info = solve_compatibility(cmod, meta["fm_z3"])
    clauses = export_uvl_constraints(reg, cmod, meta["fm_z3"], info, Path(fam.featureModel.uvlPath))
    assert verify_export_equivalence(meta["fm_z3"], info, clauses)["equivalent"]
    _, cfgs = enumerate_uvl_configurations(Path(fam.featureModel.uvlPath))
    quoted = [c for c in cfgs if c["QuotedReferences"]]
    assert quoted
    for cfg in quoted:
        assert evaluate_compat_outcome(cmod, cfg) == "UNSUPPORTED"
        solver = z3.Solver()
        solver.add(meta["fm_z3"], *[z3.Bool(k) == z3.BoolVal(v) for k, v in cfg.items()])
        solver.add(*[_clause(c) for c in clauses])
        assert solver.check() == z3.unsat  # the conflicting configuration is not selectable


def _clause(text: str) -> z3.BoolRef:
    lits = [x.strip() for x in text.split("|")]
    return cast(z3.BoolRef, z3.Or(*[z3.Not(z3.Bool(x[1:])) if x.startswith("!") else z3.Bool(x) for x in lits]))


# --- A07 and the emitted UVL: command-line checks --------------------------------------------------------


def _cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "scripts.hlpl", *args], cwd=ANALYZER, capture_output=True, text=True)


@pytest.mark.parametrize("change", [
    dict(IdentifierNames=True, UnrestrictedNames=True),  # alternative group: both selected
    dict(IdentifierNames=False, UnrestrictedNames=False),  # alternative group under a mandatory parent: none
    dict(Textual=False),  # child selected without its parent
])
def test_derive_rejects_invalid_configurations(tmp_path: Path, change: dict) -> None:
    cfg = tmp_path / "cfg.json"
    cfg.write_text(json.dumps(TEXTUAL | change), encoding="utf-8")
    proc = _cli("derive", str(SOURCE / "family.hlpl"), "--config", str(cfg), "--out", str(tmp_path / "out"))
    assert proc.returncode == 2 and "INVALID_CONFIGURATION" in proc.stderr
    assert not (tmp_path / "out").exists()


def test_derive_accepts_a_valid_configuration(tmp_path: Path) -> None:
    cfg = tmp_path / "cfg.json"
    cfg.write_text(json.dumps(TEXTUAL), encoding="utf-8")
    proc = _cli("derive", str(SOURCE / "family.hlpl"), "--config", str(cfg), "--out", str(tmp_path / "out"))
    assert proc.returncode == 0, proc.stderr
    assert json.loads((tmp_path / "out" / "product_analysis.json").read_text())["outcome"] == "COMPATIBLE"


def test_emitted_uvl_is_reimported_and_proved_equivalent(tmp_path: Path) -> None:
    proc = _cli("analyze", str(SOURCE / "family.hlpl"), "--out", str(tmp_path / "an"))
    assert proc.returncode == 0, proc.stderr
    summary = json.loads((tmp_path / "an" / "analysis_summary.json").read_text())
    assert summary["export_equivalence"]["equivalent"] and summary["emitted_uvl_equivalence"]["equivalent"]
    # negative control: dropping one exported clause from the emitted file breaks the equivalence
    import scripts.hlpl as cli

    aug = tmp_path / "an" / "augmented.uvl"
    lines = aug.read_text(encoding="utf-8").splitlines()
    first = next(i for i, ln in enumerate(lines) if ln.strip() in summary["derived_uvl_clauses"])
    aug.write_text("\n".join(lines[:first] + lines[first + 1:]) + "\n", encoding="utf-8")
    reg, fam, meta = load_hlpl_family(SOURCE / "family.hlpl")
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    info = solve_compatibility(derive_obligations(reg, val, cap), meta["fm_z3"])
    assert not cli.verify_emitted_uvl(meta["fm_z3"], info, aug)["equivalent"]
