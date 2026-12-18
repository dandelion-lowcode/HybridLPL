"""Semantics-preserving hierarchical reorganization of the state-machine feature model.

The grouping features (Domain, Notation, Graphical, Textual) are mandatory, so the hierarchy must
neither add nor remove products. The test goes through the real UVL importer and the complete
derivation and analysis pipeline, and compares each original configuration with its unique
extension in the hierarchical feature model.
"""

from __future__ import annotations

from pathlib import Path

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
from fixtures.running_example_twin import flat_twin
from fixtures.signatures import _generic_ecore_signature

ORIGINAL_FEATURES = [
    "GraphicalStates",
    "TextualStates",
    "GraphicalTransitions",
    "TextualTransitions",
    "IdentifierNames",
    "QuotedReferences",
]


def _key(cfg: dict[str, bool]) -> tuple[bool, ...]:
    return tuple(cfg[f] for f in ORIGINAL_FEATURES)


def _load(name: str | Path):
    hlpl = name if isinstance(name, Path) else family_dir(name) / "family.hlpl"
    reg, lfam, meta = load_hlpl_family(hlpl)
    val = lift_family(reg, lfam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    info = solve_compatibility(cmod, meta["fm_z3"])
    _, cfgs = enumerate_uvl_configurations(Path(lfam.featureModel.uvlPath))
    return reg, lfam, meta, val, cmod, info, cfgs


def _holds(clause: str, cfg: dict[str, bool]) -> bool:
    if " & " in clause:
        return False
    return any(
        (not cfg[p[1:]]) if p.startswith("!") else cfg[p]
        for p in (x.strip() for x in clause.split(" | "))
    )


def test_projection_is_a_bijection_onto_the_original_product_space(tmp_path: Path) -> None:
    *_, old_cfgs = _load(flat_twin(tmp_path))
    *_, new_cfgs = _load("statemachine_hier")
    assert len(old_cfgs) == 36 == len(new_cfgs)
    # the added features are determined by the six original ones (no new independent choice)
    for c in new_cfgs:
        assert c["Domain"] and c["Notation"]  # mandatory
        assert c["UnrestrictedNames"] == (not c["IdentifierNames"])  # alternative group: exactly one
        assert c["Graphical"] == c["GraphicalStates"]  # mandatory child
        assert c["Textual"] == (c["TextualStates"] or c["TextualTransitions"])  # OR group: at least one
    old_keys = {_key(c) for c in old_cfgs}
    projected = [_key(c) for c in new_cfgs]
    assert set(projected) == old_keys
    assert len(set(projected)) == len(projected)  # exactly one extension per original configuration


def test_corresponding_configurations_agree_on_the_whole_pipeline(tmp_path: Path) -> None:
    reg_o, lfam_o, meta_o, val_o, cmod_o, info_o, old_cfgs = _load(flat_twin(tmp_path))
    reg_h, lfam_h, meta_h, val_h, cmod_h, info_h, new_cfgs = _load("statemachine_hier")
    new_by_key = {_key(c): c for c in new_cfgs}
    outcomes: set[str] = set()
    for i, old in enumerate(old_cfgs):
        new = new_by_key[_key(old)]
        fo = make_feature_configuration(reg_o, lfam_o.featureModel, old, cfg_id=f"c{i}")
        fh = make_feature_configuration(reg_h, lfam_h.featureModel, new, cfg_id=f"c{i}")
        d_o, ctx_o = derive_product_direct(reg_o, lfam_o, fo)
        d_h, ctx_h = derive_product_direct(reg_h, lfam_h, fh)
        s_h, _ = specialize_lifted(reg_h, val_h, fh)
        # active modules
        assert {m.name for m in ctx_o["active_mods"]} == {m.name for m in ctx_h["active_mods"]}
        # directly composed and specialized products
        assert _generic_ecore_signature(d_o) == _generic_ecore_signature(d_h)
        assert _generic_ecore_signature(d_h) == _generic_ecore_signature(s_h)
        # product analysis (all obligation lists) and symbolic outcome
        r_o = analyze_product_ecore(reg_o, lfam_o, d_o, ctx_o)
        r_h = analyze_product_ecore(reg_h, lfam_h, d_h, ctx_h)
        assert r_o == r_h
        assert evaluate_compat_outcome(cmod_o, old) == evaluate_compat_outcome(cmod_h, new) == r_o["outcome"]
        outcomes.add(r_o["outcome"])
    assert outcomes == {"COMPATIBLE", "INCOMPATIBLE"}


def test_derived_constraints_agree_under_feature_projection(tmp_path: Path) -> None:
    reg_o, lfam_o, meta_o, _, cmod_o, info_o, old_cfgs = _load(flat_twin(tmp_path))
    reg_h, lfam_h, meta_h, _, cmod_h, info_h, new_cfgs = _load("statemachine_hier")
    cl_o = export_uvl_constraints(reg_o, cmod_o, meta_o["fm_z3"], info_o, Path(lfam_o.featureModel.uvlPath))
    cl_h = export_uvl_constraints(reg_h, cmod_h, meta_h["fm_z3"], info_h, Path(lfam_h.featureModel.uvlPath))
    assert verify_export_equivalence(meta_o["fm_z3"], info_o, cl_o)["equivalent"]
    assert verify_export_equivalence(meta_h["fm_z3"], info_h, cl_h)["equivalent"]
    # Minimal clauses may use any feature, since several features are logically equivalent
    # (e.g. Graphical and GraphicalStates); only the excluded products must correspond.
    mentioned = {p.strip().lstrip("!") for c in cl_h for p in c.split(" | ")}
    assert mentioned <= set(new_cfgs[0])
    new_by_key = {_key(c): c for c in new_cfgs}
    for old in old_cfgs:
        new = new_by_key[_key(old)]
        assert all(_holds(c, old) for c in cl_o) == all(_holds(c, new) for c in cl_h)
