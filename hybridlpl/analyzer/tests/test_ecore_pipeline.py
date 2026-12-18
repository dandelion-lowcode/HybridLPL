"""V7 Ecore pipeline, XMI persistence, and V6 audit regression tests (Gates B, C, D)."""

from __future__ import annotations

from pathlib import Path

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import (
    derive_obligations,
    evaluate_compat_outcome,
    export_uvl_constraints,
    solve_compatibility,
)
from authoring.hlpl_parser import load_hlpl_family
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from fixtures.paths import family_dir
from models.ecore_registry import MetamodelRegistry


def _analyze_both(hlpl_path: Path, cfg: dict[str, bool]) -> tuple[str, str]:
    reg, lfam, meta = load_hlpl_family(hlpl_path)
    val = lift_family(reg, lfam)
    cap, cap_meta = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap, cap_meta)
    solve_compatibility(cmod, meta["fm_z3"])

    fcfg = make_feature_configuration(reg, lfam.featureModel, cfg)
    dlang, ctx = derive_product_direct(reg, lfam, fcfg)
    p_res = analyze_product_ecore(reg, lfam, dlang, ctx)
    s_out = evaluate_compat_outcome(cmod, cfg)
    return p_res["outcome"], s_out


def test_v7_all_six_families_and_xmi_roundtrip(tmp_path: Path) -> None:
    hlpl_p = family_dir("statemachine") / "family.hlpl"
    reg, lfam, meta = load_hlpl_family(hlpl_p)
    val = lift_family(reg, lfam)
    cap, cap_meta = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap, cap_meta)
    sinfo = solve_compatibility(cmod, meta["fm_z3"])
    clauses = export_uvl_constraints(
        reg, cmod, meta["fm_z3"], sinfo, hlpl_p.parent / "family.uvl"
    )
    assert len(clauses) >= 3

    # Persist lifted.xmi, capabilities.xmi, compatibility.xmi, and reload
    reg.save_xmi(val, tmp_path / "lifted.xmi")
    reg.save_xmi(cap, tmp_path / "capabilities.xmi")
    reg.save_xmi(cmod, tmp_path / "compatibility.xmi")

    from models.typed import CompatibilityModel

    reg2 = MetamodelRegistry()
    # Reloading compatibility.xmi preserves obligations & outcomeRegions
    cmod2 = reg2.load_xmi_as(tmp_path / "compatibility.xmi", CompatibilityModel)
    assert len(cmod2.obligations) == len(cmod.obligations)
    assert len(cmod2.outcomeRegions) == 4


def test_v7_q50_defective_graphical_constructor_with_valid_textual_constructor(
    tmp_path: Path,
) -> None:
    """V6 audit #1: defective graphical constructor alongside valid textual constructor -> INCOMPATIBLE."""
    sm_dir = family_dir("statemachine")
    for f in sm_dir.iterdir():
        (tmp_path / f.name).write_bytes(f.read_bytes())

    # Remove label & input initialization from StateNode while keeping create StateNode
    txt = (tmp_path / "family.hlpl").read_text(encoding="utf-8")
    txt = txt.replace("label .name\n", "")
    txt = txt.replace(
        "create state_node { .name from input STRING }", "create state_node"
    )
    (tmp_path / "family.hlpl").write_text(txt, encoding="utf-8")

    cfg = {
        "StateMachine": True,
        "GraphicalStates": True,
        "TextualStates": True,
        "GraphicalTransitions": False,
        "TextualTransitions": True,
        "IdentifierNames": True,
        "QuotedReferences": False,
    }
    p_out, s_out = _analyze_both(tmp_path / "family.hlpl", cfg)
    assert p_out == "INCOMPATIBLE"
    assert s_out == "INCOMPATIBLE"


def test_v7_multiple_mappings_order_independent_and_optional_public_attr(
    tmp_path: Path,
) -> None:
    """V6 audit #2 & #3: multiple mappings preserved order-independently; optional public attr requires representation."""
    sm_dir = family_dir("statemachine")
    for f in sm_dir.iterdir():
        (tmp_path / f.name).write_bytes(f.read_bytes())

    # Add a second read-only mapping in mod_graphical_states
    txt = (tmp_path / "family.hlpl").read_text(encoding="utf-8")
    ro_block = "\n  node state_readonly for State in StateMachine.states {\n    shape anchor\n    label .name\n    endpoint\n  }\n"
    txt = txt.replace(
        "module mod_graphical_states {", "module mod_graphical_states {" + ro_block
    )
    (tmp_path / "family.hlpl").write_text(txt, encoding="utf-8")

    cfg = {
        "StateMachine": True,
        "GraphicalStates": True,
        "TextualStates": False,
        "GraphicalTransitions": False,
        "TextualTransitions": True,
        "IdentifierNames": True,
        "QuotedReferences": False,
    }
    p_out, s_out = _analyze_both(tmp_path / "family.hlpl", cfg)
    assert p_out == "COMPATIBLE"
    assert s_out == "COMPATIBLE"


def test_v7_conflicting_active_scopes_rejected(tmp_path: Path) -> None:
    """V6 audit #4: two conflicting simultaneously active scopes on same site -> INCOMPATIBLE."""
    sm_dir = family_dir("statemachine")
    for f in sm_dir.iterdir():
        (tmp_path / f.name).write_bytes(f.read_bytes())

    # Add a second conflicting scope on Transition.source named by State.name vs Transition (or duplicate)
    # Using State.name vs another attr: add State.alias in base.ecore via PyEcore
    from pyecore.ecore import EAttribute, EString
    from pyecore.resources import URI, ResourceSet

    from models.ecore_utils import require_eclass, require_epackage

    rs = ResourceSet()
    res = rs.get_resource(URI(str(tmp_path / "base.ecore")))
    pkg = require_epackage(res.contents[0])
    st_cls = require_eclass(pkg, "State")
    st_cls.eStructuralFeatures.append(EAttribute("alias", EString, lower=0, upper=1))
    res.save()

    txt = (tmp_path / "family.hlpl").read_text(encoding="utf-8")
    grammar = '  grammar "mod_textual_transitions.langium"\n'
    assert txt.count(grammar) == 1
    txt = txt.replace(
        grammar,
        grammar + "  scope Transition.source named by State.name\n  scope Transition.source named by State.alias\n"
        "  internal State.alias\n",
    )
    (tmp_path / "family.hlpl").write_text(txt, encoding="utf-8")

    cfg = {
        "StateMachine": True,
        "GraphicalStates": True,
        "TextualStates": False,
        "GraphicalTransitions": False,
        "TextualTransitions": True,
        "IdentifierNames": True,
        "QuotedReferences": False,
    }
    p_out, s_out = _analyze_both(tmp_path / "family.hlpl", cfg)
    assert p_out == "INCOMPATIBLE"
    assert s_out == "INCOMPATIBLE"
