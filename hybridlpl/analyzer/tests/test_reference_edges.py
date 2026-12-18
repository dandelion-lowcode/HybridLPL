"""Reference-based edges.

A reference edge draws each stored target of a non-containment reference ``Owner.ref`` as an edge
from the owner's node to the target's node. It has well-formedness obligations only (checked alike by
the product and the symbolic analysis) and no effect on coverage, initialization, or addressability.
The cases are small variants of the hierarchical running example with a multi-valued reference
``State.next : State``.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_symbolic_analyzer import derive_obligations
from authoring.hlpl_parser import load_hlpl_family, parse_hlpl_ast
from authoring.uvl_importer import eval_bexpr
from composition.canonical_language import canonical_signature
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family, specialize_lifted
from fixtures.boundary_variants import GRAPHICAL, TEXTUAL, replace_once
from fixtures.reference_edge_variants import REFEDGE
from fixtures.reference_edge_variants import derive as _derive
from fixtures.reference_edge_variants import next_variant as _next_variant
from generators.ecore_product_generator import build_product_descriptor
from tests.test_semantic_boundary import analyze_all, outcome

STATE_TOOLS = "  delete state_node\n"
BOTH = GRAPHICAL | dict(Textual=True, TextualStates=True, TextualTransitions=True)


# --- DSL ---------------------------------------------------------------------------------------------


def test_parse_refedge_and_tools(tmp_path: Path) -> None:
    items = parse_hlpl_ast(_next_variant(tmp_path, "parse"))
    mod = next(i for i in items if i["kind"] == "module" and i["name"] == "mod_graphical_states")
    stmts = {s["kind"]: s for s in mod["items"]}
    assert stmts["refedge"] == {"kind": "refedge", "id": "next_edge", "owner": "State", "reference": "next",
                                "source": "state_node", "target": "state_node", "label": "name"}  # fmt: skip
    assert stmts["connect"] == {"kind": "connect", "mapping_id": "next_edge"}
    assert stmts["disconnect"] == {"kind": "disconnect", "mapping_id": "next_edge"}


def test_label_is_optional(tmp_path: Path) -> None:
    path = _next_variant(tmp_path, "nolabel", edge=REFEDGE.replace("    label .name\n", ""))
    _, fam, _ = load_hlpl_family(path)
    rem = next(m for mod in fam.modules for gf in mod.graphicalFragments for m in gf.mappings if m.id == "next_edge")
    assert list(rem.labels) == []


@pytest.mark.parametrize(("edge", "message"), [
    (REFEDGE.replace("    state_node -> state_node\n", ""), "exactly one 'source'"),
    (REFEDGE.replace("    label .name\n", "    label .name\n    label .name\n"), "at most one 'label'"),
    (REFEDGE.replace("state_node -> state_node", "transition_edge -> state_node"), "is not a node mapping"),
    (REFEDGE.replace("for State.next", "for State.name"), "is not a reference"),
    (REFEDGE.replace("connect next_edge", "connect state_node"), "does not name a refedge"),
])  # fmt: skip
def test_malformed_refedge_is_rejected(tmp_path: Path, edge: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        load_hlpl_family(_next_variant(tmp_path, "bad", edge=edge))


def test_refedge_model_and_order_independence(tmp_path: Path) -> None:
    """The refedge may name node mappings of modules declared later (second parser pass)."""
    path = _next_variant(tmp_path, "order", edge=None)
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("module mod_graphical_states {", "module mod_refedge {\n" + REFEDGE + "}\n\n"
                                 "module mod_graphical_states {", 1)  # fmt: skip
                    + "activate mod_refedge when GraphicalStates\n", encoding="utf-8")
    _, fam, _ = load_hlpl_family(path)
    mod = next(m for m in fam.modules if m.name == "mod_refedge")
    (rem,) = mod.graphicalFragments[0].mappings
    assert rem.eClass.name == "ReferenceEdgeMapping"
    assert (rem.domainClass.name, rem.reference.name, rem.sourceNode.id, rem.targetNode.id) == (
        "State", "next", "state_node", "state_node")  # fmt: skip
    assert rem.containment is None and [lbl.attribute.name for lbl in rem.labels] == ["name"]
    assert {(t.eClass.name, t.id, t.mapping.id) for t in mod.graphicalFragments[0].tools} == {
        ("ConnectReference", "connect_next_edge", "next_edge"),
        ("DisconnectReference", "disconnect_next_edge", "next_edge"),
    }


# --- derivation and product descriptor ------------------------------------------------------------------


def test_descriptor_shape(tmp_path: Path) -> None:
    dlang, _ = _derive(_next_variant(tmp_path, "desc"), GRAPHICAL)
    desc = build_product_descriptor(dlang)
    (edge,) = [m for m in desc["graphical"]["mappings"] if m["kind"] == "ReferenceEdgeMapping"]
    assert edge == {"id": "next_edge", "kind": "ReferenceEdgeMapping", "domain_class": "State", "reference": "next",
                    "target_class": "State", "source_node": "state_node", "target_node": "state_node",
                    "labels": ["name"]}  # fmt: skip
    tools = [t for t in desc["graphical"]["tools"] if t["mapping"] == "next_edge"]
    assert tools == [{"id": "connect_next_edge", "kind": "ConnectReference", "mapping": "next_edge"},
                     {"id": "disconnect_next_edge", "kind": "DisconnectReference", "mapping": "next_edge"}]  # fmt: skip
    (state,) = [c for c in desc["classes"] if c["name"] == "State"]
    assert {"name": "next", "target": "State", "containment": False, "lower": 0, "upper": "*"} in state["references"]


def test_inactive_refedge_is_absent(tmp_path: Path) -> None:
    dlang, _ = _derive(_next_variant(tmp_path, "absent"), TEXTUAL)
    desc = build_product_descriptor(dlang)
    assert all(m["kind"] != "ReferenceEdgeMapping" for m in desc["graphical"]["mappings"])
    assert all(t["kind"] not in ("ConnectReference", "DisconnectReference") for t in desc["graphical"]["tools"])


@pytest.mark.parametrize("cfg", [GRAPHICAL, TEXTUAL, BOTH], ids=["graphical", "textual", "both"])
def test_lifted_specialization_equals_direct_derivation(tmp_path: Path, cfg: dict) -> None:
    path = _next_variant(tmp_path, "lifted")
    reg, fam, _ = load_hlpl_family(path)
    direct, _ = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg, cfg_id="d"))
    lifted, _ = specialize_lifted(reg, lift_family(reg, fam), make_feature_configuration(reg, fam.featureModel, cfg, cfg_id="l"))
    assert canonical_signature(direct) == canonical_signature(lifted)


# --- analyses: no effect on outcomes ---------------------------------------------------------------------


def _outcomes(res: dict) -> dict:
    keep = ("outcome", "coverage", "initialization", "addressability", "structural")
    return {cfg: {k: rep[k] for k in keep} for cfg, rep in res["reports"].items()}


@pytest.mark.parametrize("lower", [0, 1])
def test_no_effect_on_outcomes(tmp_path: Path, lower: int) -> None:
    """Same per-configuration findings with and without the reference edge; with a mandatory
    ``State.next`` the node creation tool still fails initialization (the edge does not initialize)."""
    with_edge = analyze_all(_next_variant(tmp_path, f"with{lower}", lower=lower))
    without = analyze_all(_next_variant(tmp_path, f"without{lower}", edge=None, lower=lower))
    assert with_edge["disagreements"] == [] and without["disagreements"] == []
    assert _outcomes(with_edge) == _outcomes(without)
    rep = outcome(with_edge, GRAPHICAL)
    assert rep["structural"] == []
    if lower == 0:
        assert rep["outcome"] == "COMPATIBLE"
    else:
        assert rep["initialization"] and rep["outcome"] == "INCOMPATIBLE"


# --- analyses: well-formedness, identical in the product and the symbolic analysis ------------------------


def _ref_edge_findings(res: dict) -> dict[str, tuple[bool, bool]]:
    """Per configuration: (product reports a reference-edge violation, symbolic analysis does)."""
    obligations = [ob for ob in res["cmod"].obligations if ob.category == "structural"
                   and any(getattr(o, "eClass", None) is not None and o.eClass.name in
                           ("ReferenceEdgeMapping", "LabelMapping", "ConnectReference", "DisconnectReference")
                           for o in ob.origins)]  # fmt: skip
    out = {}
    for key, rep in res["reports"].items():
        cfg = json.loads(key)
        product = any("Reference edge" in s or "reference edge" in s for s in rep["structural"])
        symbolic = any(eval_bexpr(ob.failCondition, cfg) for ob in obligations)
        out[key] = (product, symbolic)
    return out


Case = tuple[str, str, Callable[[dict], bool]]
CASES: list[Case] = [
    # node mappings of another module: violated wherever the textual module is active without graphical states
    ("cross_module", "mod_textual_states", lambda c: c["TextualStates"] and not c["GraphicalStates"]),
    # the source class (State) does not conform to the owner (Transition)
    ("owner_mismatch", "mod_graphical_states", lambda c: c["GraphicalStates"]),
    # containment reference, source class not the owner
    ("containment", "mod_graphical_states", lambda c: c["GraphicalStates"]),
]
EDGES = {
    "cross_module": REFEDGE,
    "owner_mismatch": REFEDGE.replace("for State.next", "for Transition.target"),
    "containment": REFEDGE.replace("for State.next", "for StateMachine.states").replace("    label .name\n", ""),
}


@pytest.mark.parametrize(("case", "module", "violated"), CASES, ids=[c[0] for c in CASES])
def test_well_formedness_violations_agree(tmp_path: Path, case: str, module: str, violated: Callable[[dict], bool]) -> None:
    res = analyze_all(_next_variant(tmp_path, case, edge=EDGES[case], module=module))
    assert res["disagreements"] == []
    findings = _ref_edge_findings(res)
    for key, (product, symbolic) in findings.items():
        expected = violated(json.loads(key))
        assert product == symbolic == expected, (key, product, symbolic)
        if expected:
            assert res["reports"][key]["outcome"] == "INCOMPATIBLE"
    assert any(p for p, _ in findings.values()) and not all(p for p, _ in findings.values())


def test_tool_of_inactive_refedge_agrees(tmp_path: Path) -> None:
    """Connect tool in a module whose reference edge is inactive: both analyses flag the tool."""
    path = _next_variant(tmp_path, "tool", edge=REFEDGE.replace("  connect next_edge\n  disconnect next_edge\n", ""))
    text = path.read_text(encoding="utf-8")
    head = "module mod_textual_states {\n"
    path.write_text(replace_once(text, head, head + "  connect next_edge\n"), encoding="utf-8")
    res = analyze_all(path)
    assert res["disagreements"] == []
    for key, (product, symbolic) in _ref_edge_findings(res).items():
        cfg = json.loads(key)
        assert product == symbolic == bool(cfg["TextualStates"] and not cfg["GraphicalStates"]), key


def test_symbolic_structure_has_no_refedge_capabilities(tmp_path: Path) -> None:
    reg, fam, _ = load_hlpl_family(_next_variant(tmp_path, "caps"))
    cap, _ = derive_guarded_capabilities(reg, lift_family(reg, fam))
    assert all(getattr(f, "sourceElement", None) is None or f.sourceElement.eClass.name != "ReferenceEdgeMapping"
               for f in cap.facts)  # fmt: skip
    assert all(getattr(f, "provenance", None) is None or f.provenance.eClass.name != "ReferenceEdgeMapping"
               for f in cap.facts)  # fmt: skip
    cmod = derive_obligations(reg, lift_family(reg, fam), cap)
    assert any("Reference edge 'next_edge'" in ob.explanation for ob in cmod.obligations)
