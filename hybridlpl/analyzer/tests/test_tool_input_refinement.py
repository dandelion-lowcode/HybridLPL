"""Lexical refinements narrow the graphical inputs that set the refined attribute (Lean
``applyToolRefinements``; regression lemmas ``toolInit_refinement_wellFormed`` and
``toolInit_unrefined_mismatch_malformed``).

* In the running example, ``IdentifierNames`` restricts ``State.name`` to ``ID``; the creation and edit
  tools of states read ``STRING`` in the family, and ``ID`` in every product with the restriction.
* ``TypedGraph`` requires each tool input to read exactly the attribute's lexical domain: an unrefined
  mismatch is ill-formed in the product analysis and in the symbolic analysis, while a refinement makes
  the input read the refined domain (so the same tool is well-formed where the refinement is active).
* The running example keeps its counts (92 valid, 12 ill-formed, 80 well-formed, 34 compatible, six
  exported clauses; ``test_v23_forests``).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import derive_obligations, evaluate_compat_outcome
from analysis.supported_fragment import attribute_lexical_domain, tool_input_ok
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from fixtures.paths import family_dir
from generators.ecore_product_generator import build_product_descriptor

SM = family_dir("sm_example")
CREATE = "create state_node { .name from input STRING }"


def _name_inputs(dlang) -> dict[str, str]:
    """Input domain of every product tool that sets ``State.name``, by tool kind."""
    out: dict[str, str] = {}
    for t in dlang.graphicalFragments[0].tools:
        if t.eClass.name == "CreateNode":
            for i in t.initializations:
                if i.feature.name == "name" and i.inputBinding is not None and "state" in t.id:
                    out["create"] = i.inputBinding.domain.name
        elif t.eClass.name == "EditAttribute" and t.attribute.name == "name" and "state" in t.id:
            out["edit"] = t.inputBinding.domain.name
    return out


def _evaluate(hlpl: Path) -> dict[tuple[str, ...], dict]:
    """Per configuration: product structural findings, product outcome, symbolic outcome, tool inputs."""
    reg, fam, _ = load_hlpl_family(hlpl)
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    _, configs = enumerate_uvl_configurations(Path(fam.featureModel.uvlPath))
    recs: dict[tuple[str, ...], dict] = {}
    for cfg in sorted(configs, key=lambda x: json.dumps(x, sort_keys=True)):
        dlang, ctx = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg))
        rep = analyze_product_ecore(reg, fam, dlang, ctx)
        recs[tuple(sorted(k for k, v in cfg.items() if v))] = dict(
            structural=rep["structural"], outcome=rep["outcome"], symbolic=evaluate_compat_outcome(cmod, cfg),
            inputs=_name_inputs(dlang), descriptor=build_product_descriptor(dlang) if cfg.get("Graphical") else None,
        )  # fmt: skip
    return recs


def _variant(tmp: Path, old: str, new: str) -> Path:
    d = tmp / "sm"
    shutil.copytree(SM, d)
    hlpl = d / "family.hlpl"
    text = hlpl.read_text(encoding="utf-8")
    assert text.count(old) == 1
    hlpl.write_text(text.replace(old, new), encoding="utf-8")
    return hlpl


def test_refinement_narrows_the_state_name_inputs() -> None:
    recs = _evaluate(SM / "family.hlpl")
    assert len(recs) == 92
    graphical = {k: r for k, r in recs.items() if "Graphical" in k}
    assert graphical
    for key, r in graphical.items():
        expected = "ID" if "IdentifierNames" in key else "STRING"
        assert r["inputs"] == {"create": expected, "edit": expected}, key
        assert not any("inputBinding" in s for s in r["structural"]), key
        # the generated editor metadata carries the narrowed input domain
        tools = r["descriptor"]["graphical"]["tools"]
        create = next(t for t in tools if t["id"] == "create_state_node")
        assert [i["input_domain"] for i in create["initializations"] if i["feature"] == "name"] == [expected]
    assert all(r["outcome"] == r["symbolic"] for r in recs.values())


def test_unrefined_input_mismatch_is_ill_formed_in_both_analyses(tmp_path: Path) -> None:
    """A creation tool reading INT for the string attribute ``State.name``: without a restriction the input
    does not read the attribute's domain (ill-formed in both analyses); with ``IdentifierNames`` the
    restriction narrows the input to ID, so the same tool is well-formed (Lean replaces the input domain)."""
    recs = _evaluate(_variant(tmp_path, CREATE, CREATE.replace("STRING", "INT")))
    graphical = {k: r for k, r in recs.items() if "Graphical" in k}
    for key, r in graphical.items():
        mismatch = any("create_state_node" in s and "inputBinding" in s for s in r["structural"])
        assert mismatch == ("IdentifierNames" not in key), key
        assert r["inputs"]["create"] == ("ID" if "IdentifierNames" in key else "INT"), key
    assert any("IdentifierNames" not in k for k in graphical) and any("IdentifierNames" in k for k in graphical)
    # the symbolic analysis agrees on every configuration (an ill-formed product is INCOMPATIBLE in both)
    assert all(r["outcome"] == r["symbolic"] for r in recs.values())
    assert all(r["outcome"] == "INCOMPATIBLE" for k, r in graphical.items() if "IdentifierNames" not in k)


def test_identifier_input_on_unrestricted_string_is_ill_formed(tmp_path: Path) -> None:
    """The converse mismatch: an ID input on an unrestricted string attribute is ill-formed (the input
    domain must equal the attribute's domain, not merely be contained in it)."""
    recs = _evaluate(_variant(tmp_path, CREATE, CREATE.replace("STRING", "ID")))
    for key, r in recs.items():
        if "Graphical" not in key:
            continue
        mismatch = any("create_state_node" in s and "inputBinding" in s for s in r["structural"])
        assert mismatch == ("IdentifierNames" not in key), key
    assert all(r["outcome"] == r["symbolic"] for r in recs.values())


def test_tool_input_ok_mirrors_typed_graph() -> None:
    reg, fam, _ = load_hlpl_family(SM / "family.hlpl")
    cfg = {f.name: True for f in fam.featureModel.features}
    dlang, _ = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg))
    name = dlang.productPackage.getEClassifier("State").findEStructuralFeature("name")
    assert attribute_lexical_domain(name, []) == "STRING"
    assert attribute_lexical_domain(name, ["STRING", "ID"]) == "ID"
    assert tool_input_ok("STRING", name, []) and not tool_input_ok("ID", name, [])
    assert tool_input_ok("ID", name, ["ID"]) and not tool_input_ok("STRING", name, ["ID"])
