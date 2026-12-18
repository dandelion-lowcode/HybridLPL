"""Nested-containment realizable fragment (Lean ``NestedModels``, ``checkRealizable``; forests since
step 3, so no singleton targets): the four Lean regressions of ``Counterexamples.lean`` ("Nested
containment (regression)"), as families whose features vary the identifier restriction and the
containment structure, with and without a key (``fixtures/nested_variants.py``). Every configuration is analyzed per product and
symbolically (the symbolic analyzer uses an upper-bound fuel instead of the product's class count), and
both must agree with the expected outcome. The executable recursions are also checked directly.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import derive_obligations, evaluate_compat_outcome, solve_compatibility
from analysis.nested_fragment import NestedSchema, Role
from analysis.witness_validator import language_digest, materialize_witness, validate_witness_dir
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.canonical_language import canonical_language
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from fixtures.nested_variants import ALL_ON, FAMILIES, expected_outcome, nested_family


def _product(tmp: Path, family: str, cfg: dict[str, bool], key: bool = True) -> dict:
    reg, lfam, _ = load_hlpl_family(nested_family(tmp, family, key))
    dlang, ctx = derive_product_direct(reg, lfam, make_feature_configuration(reg, lfam.featureModel, cfg))
    return analyze_product_ecore(reg, lfam, dlang, ctx)


def _cfg(**on: bool) -> dict[str, bool]:
    return dict(ALL_ON, **on)


# --- the four Lean regressions ----------------------------------------------------------------------


def test_nested_repeatable_containment_is_exact(tmp_path: Path) -> None:
    """``nested_containment_exact``: R ⊃ A[*] ⊃ B[*]; a non-key name of B is a proved incompatibility
    (formerly UNDETERMINED outside the flat fragment), a key is compatible."""
    rep = _product(tmp_path, "nested", _cfg(Ext=False), key=False)
    assert rep["outcome"] == "INCOMPATIBLE" and rep["exact_fragment"], rep
    assert any("missing global uniqueness on 'B.name'" in m for m in rep["addressability"]), rep
    rep = _product(tmp_path, "nested", _cfg(Ext=False))
    assert rep["outcome"] == "COMPATIBLE" and rep["exact_fragment"], rep


def test_single_valued_chain_is_not_a_singleton_target(tmp_path: Path) -> None:
    """R.cfg[0..1] Cfg, Cfg.item[0..1] Item. Step 3: two top-level Items exist in a forest (Lean
    ``no_single_instance_class``), so a non-key name is incompatible (formerly a singleton target,
    compatible); a key is compatible."""
    rep = _product(tmp_path, "chain", _cfg(Ext=False), key=False)
    assert rep["outcome"] == "INCOMPATIBLE" and rep["exact_fragment"], rep
    rep = _product(tmp_path, "chain", _cfg(), key=False)
    assert rep["outcome"] == "INCOMPATIBLE" and rep["exact_fragment"], rep
    rep = _product(tmp_path, "chain", _cfg(Ext=False))
    assert rep["outcome"] == "COMPATIBLE" and rep["exact_fragment"], rep


def test_optional_recursion_is_exact(tmp_path: Path) -> None:
    """``optional_recursion_exact``: R.top[0..1] State, State.sub[0..1] State; the recursion yields
    several instances even through single-valued roles: non-key INCOMPATIBLE, key COMPATIBLE."""
    rep = _product(tmp_path, "recursion", _cfg(), key=False)
    assert rep["outcome"] == "INCOMPATIBLE" and rep["exact_fragment"], rep
    rep = _product(tmp_path, "recursion", _cfg())
    assert rep["outcome"] == "COMPATIBLE" and rep["exact_fragment"], rep
    rep = _product(tmp_path, "recursion", _cfg(Ext=False), key=False)  # no recursion: no singleton either (step 3)
    assert rep["outcome"] == "INCOMPATIBLE", rep


def test_mandatory_cycle_is_outside_the_fragment(tmp_path: Path) -> None:
    """``mandatory_cycle_outside_fragment``: A.b[1..1] B, B.a[1..1] A admits no finite model containing
    an A; the failed design condition is UNDETERMINED, never a proved incompatibility."""
    rep = _product(tmp_path, "cycle", _cfg(), key=False)
    assert rep["outcome"] == "UNDETERMINED" and not rep["exact_fragment"], rep
    assert any("cycle of required containments" in m for m in rep["exact_fragment_failure_reasons"]), rep
    rep = _product(tmp_path, "cycle", _cfg(Ext=False), key=False)  # acyclic: exact again
    assert rep["outcome"] == "INCOMPATIBLE" and rep["exact_fragment"], rep


# --- product and symbolic agreement over every configuration -----------------------------------------


@pytest.mark.parametrize("key", [True, False], ids=["key", "nokey"])
@pytest.mark.parametrize("family", sorted(FAMILIES))
def test_product_and_symbolic_agree_on_every_configuration(tmp_path: Path, family: str, key: bool) -> None:
    reg, lfam, meta = load_hlpl_family(nested_family(tmp_path, family, key))
    val = lift_family(reg, lfam)
    cap, cap_meta = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap, cap_meta)
    _, cfgs = enumerate_uvl_configurations(Path(lfam.featureModel.uvlPath))
    assert len(cfgs) == 4
    seen = set()
    for c in cfgs:
        dlang, ctx = derive_product_direct(reg, lfam, make_feature_configuration(reg, lfam.featureModel, c))
        rep = analyze_product_ecore(reg, lfam, dlang, ctx)
        assert rep["outcome"] == evaluate_compat_outcome(cmod, c) == expected_outcome(family, c, key), (c, rep)
        seen.add(rep["outcome"])
    assert "INCOMPATIBLE" in seen or (family == "cycle" and not key)
    # the presence-conditioned formulas also compile to Z3; the satisfiable regions are the outcomes seen
    sat = solve_compatibility(cmod, meta["fm_z3"])["sat"]
    assert {o for o, ok in sat.items() if ok} == seen


# --- the executable recursions -----------------------------------------------------------------------


def _schema(roles: list[tuple[str, str, str, bool, bool]], classes: list[str]) -> NestedSchema:
    return NestedSchema(classes, [Role(SimpleNamespace(name=n), o, t, True, req, one) for o, n, t, req, one in roles])


def test_mand_walk_and_acyclicity() -> None:
    """Forests (step 3): the only containment-graph condition is acyclic required containment; an
    uncontained class and a containment of any class are allowed (formerly: reachability from the root
    and no containment of the root, and the singleton recursion)."""
    nested = _schema([("R", "as", "A", False, False), ("A", "bs", "B", False, False)], ["R", "A", "B"])
    cycle = _schema([("R", "as", "A", False, False), ("A", "b", "B", True, True), ("B", "a", "A", True, True)],
                    ["R", "A", "B"])  # fmt: skip
    assert cycle.mand_walk(3, "A") and not nested.mand_walk(3, "A")
    assert cycle.graph_failures(str) and not nested.graph_failures(str)
    assert _schema([("A", "r", "R", False, False)], ["R", "A"]).graph_failures(str) == []
    assert _schema([("R", "r", "R", False, True)], ["R"]).graph_failures(str) == []
    assert _schema([("R", "r", "R", True, True)], ["R"]).graph_failures(str) == ["class 'R' starts a cycle of required containments"]


def test_model_bound() -> None:
    """modelBound = (n + 1) * maxComp, maxComp counting required containment walks of length at most n
    (the empty walk included)."""
    flat = _schema([("R", "as", "A", False, False)], ["R", "A"])
    assert flat.model_bound() == 3 * 1
    required = _schema([("R", "a", "A", True, True), ("A", "b", "B", True, True), ("A", "c", "B", True, False)],
                       ["R", "A", "B"])  # fmt: skip
    # from R: [], [a], [a b], [a c] -> 4 walks
    assert required.max_comp() == 4 and required.model_bound() == 4 * 4


# --- nested witnesses pass the independent validator ------------------------------------------------


def _nested_witness(names: list[str]) -> dict:
    """Two B objects under one A (``R.as`` / ``A.bs``) and a holder whose reference targets the first."""
    def obj(oid, cls, parent=None, attrs=None, refs=None):
        return {"oid": oid, "class": cls, "parent": parent, "attributes": attrs or {}, "references": refs or {}}

    objects = [obj(0, "R"), obj(1, "A", [0, "R.as"])]
    objects += [obj(2 + i, "B", [1, "A.bs"], {"B.name": n}) for i, n in enumerate(names)]
    objects.append(obj(2 + len(names), "Holder", [0, "R.holders"], refs={"Holder.r": [2]}))
    return dict(kind="collision", size=len(objects), bound=60, context=len(objects) - 1, target=2, objects=objects)


@pytest.mark.parametrize(("names", "valid"), [
    (["some (HybridPLCore.SemVal.idVal 3)"] * 2, True),
    (["some (HybridPLCore.SemVal.idVal 3)", "some (HybridPLCore.SemVal.idVal 4)"], False),  # distinct names
])  # fmt: skip
def test_nested_collision_witness_is_validated(tmp_path: Path, names: list[str], valid: bool) -> None:
    reg, lfam, _ = load_hlpl_family(nested_family(tmp_path, "nested", key=False))
    dlang, _ = derive_product_direct(reg, lfam, make_feature_configuration(reg, lfam.featureModel, _cfg(Ext=False)))
    language = canonical_language(dlang)
    (tmp_path / "language.json").write_text(json.dumps(language, sort_keys=True, indent=1), encoding="utf-8")
    meta = dict(family="nested", configuration_id="c", product_digest=language_digest(language), site="s",
                production="Holder", reference="Holder.r", binding="b")  # fmt: skip
    result = validate_witness_dir(materialize_witness(dlang.productPackage, _nested_witness(names), meta, tmp_path / "w"))
    assert result["checks"]["schema_realizable"] and result["admissibility_result"], result["checks"]
    assert result["theoretical_size_bound"] == 5 * 1  # modelBound: four classes, no required containment
    assert result["valid"] is valid, result["checks"]
