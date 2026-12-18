"""V8 Ecore Migration & Scientific Analysis Regression Suite."""

from __future__ import annotations

import json
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from pyecore.ecore import EAttribute, EClass, EPackage, EReference, EString
from pyecore.resources import URI

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import (
    derive_obligations,
    evaluate_compat_outcome,
    solve_compatibility,
)
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import (
    enumerate_uvl_configurations,
    eval_bexpr,
    import_uvl_to_ecore,
)
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family, specialize_lifted
from fixtures.paths import WORKBENCH, family_dir
from generators.ecore_product_generator import generate_editor_from_derived
from models.ecore_registry import MetamodelRegistry
from models.ecore_utils import require_epackage
from models.typed import (
    CapabilityModel,
    CompatibilityModel,
    DerivedLanguage,
    VariabilityAwareLanguage,
)


def test_v8_relocated_xmi_bundle_and_reevaluation(tmp_path: Path) -> None:
    """Persisted family/lifted/capabilities/compatibility XMI has no blank/abs hrefs and reloads cleanly."""
    reg, lfam, _ = load_hlpl_family(
        family_dir("guarded_workflows_modular") / "family.hlpl"
    )
    val = lift_family(reg, lfam)
    cap, cap_meta = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap, cap_meta)

    src_dir = tmp_path / "src_bundle"
    dst_dir = tmp_path / "relocated_bundle"
    reg.save_analysis_bundle(src_dir, lfam, val=val, cap=cap, cmod=cmod)
    shutil.move(str(src_dir), str(dst_dir))

    for xmi_p in dst_dir.glob("*.xmi"):
        txt = xmi_p.read_text(encoding="utf-8")
        assert '=""' not in txt, f"Empty reference in {xmi_p.name}"
        root = ET.fromstring(txt)
        for el in root.iter():
            h = el.attrib.get("href", "")
            if h:
                assert "C:" not in h and "\\" not in h, (
                    f"Non-portable href in {xmi_p.name}: {h}"
                )

    reg2 = MetamodelRegistry()
    for ep in sorted(dst_dir.glob("*.ecore")):
        reg2.register_package(require_epackage(reg2.load_xmi(ep)))

    val2 = reg2.load_xmi_as(dst_dir / "lifted.xmi", VariabilityAwareLanguage)
    cap2 = reg2.load_xmi_as(dst_dir / "capabilities.xmi", CapabilityModel)
    cmod2 = reg2.load_xmi_as(dst_dir / "compatibility.xmi", CompatibilityModel)

    assert len(val2.declarations) == len(val.declarations)
    assert all(
        d.activation is not None and d.availability is not None
        for d in val2.declarations
    )
    assert all(f.condition is not None for f in cap2.facts)
    assert all(
        ob.applicability is not None
        and ob.passCondition is not None
        and ob.failCondition is not None
        for ob in cmod2.obligations
    )
    cfg = {f.name: True for f in val2.family.featureModel.features}
    assert len([eval_bexpr(ob.passCondition, cfg) for ob in cmod2.obligations]) == len(
        cmod.obligations
    )


def _gexpr_sig(expr: Any) -> Any:
    if expr is None:
        return None
    cn = expr.eClass.name
    m = getattr(expr, "multiplicity", "1")
    if cn == "Keyword":
        return ("kw", expr.value, m)
    if cn == "Sequence":
        return ("seq", m, tuple(_gexpr_sig(e) for e in expr.elements))
    if cn == "Alternative":
        return ("alt", m, tuple(_gexpr_sig(o) for o in expr.options))
    if cn == "AttributeAssignment":
        return (
            "aa",
            expr.id,
            expr.feature.name if expr.feature else None,
            expr.operator,
            m,
            tuple(t.name for t in expr.terminals),
        )
    if cn == "ReferenceSite":
        return (
            "rs",
            expr.id,
            expr.feature.name if expr.feature else None,
            expr.targetType.name if expr.targetType else None,
            expr.terminal.name if expr.terminal else None,
            m,
        )
    if cn == "ContainmentAssignment":
        return (
            "ca",
            expr.feature.name if expr.feature else None,
            expr.productionCall.name if expr.productionCall else None,
            expr.operator,
            m,
        )
    if cn == "RuleCall":
        return ("rc", expr.target.name if expr.target else None, m)
    return (cn, m)


def _product_structural_signature(reg: Any, dlang: Any) -> tuple[Any, ...]:
    pkg = dlang.productPackage
    cls_sig = tuple(
        sorted(
            (
                c.name,
                bool(c.abstract),
                tuple(sorted(s.name for s in c.eSuperTypes)),
                tuple(
                    sorted(
                        (
                            f.name,
                            f.eType.name if f.eType else None,
                            int(f.lower),
                            int(f.upper),
                            isinstance(f, EReference) and bool(f.containment),
                            getattr(f, "default_value", None),
                        )
                        for f in c.eStructuralFeatures
                    )
                ),
            )
            for c in pkg.eClassifiers
        )
    )
    map_sig = tuple(
        sorted(
            (
                m.id,
                m.eClass.name,
                m.domainClass.name if m.domainClass else None,
                m.containment.name if m.containment else None,
                tuple(l.attribute.name for l in m.labels if l.attribute),
            )
            for gf in dlang.graphicalFragments
            for m in gf.mappings
        )
    )
    tool_sig = tuple(
        sorted(
            (tl.id, tl.eClass.name, tl.mapping.id if tl.mapping else None)
            for gf in dlang.graphicalFragments
            for tl in gf.tools
        )
    )
    prod_sig = tuple(
        sorted(
            (
                p.name,
                p.semanticType.name if p.semanticType else None,
                _gexpr_sig(p.body),
            )
            for tf in dlang.grammarFragments
            for p in tf.productions
        )
    )
    att_sig = tuple(
        sorted(
            (
                a.id,
                a.kind.name,
                a.ownerType.name if a.ownerType else None,
                a.containment.name if a.containment else None,
                a.entryProduction.name if a.entryProduction else None,
            )
            for itg in dlang.integrationFragments
            for a in itg.attachments
        )
    )
    out = analyze_product_ecore(reg, None, dlang)["outcome"]
    return (cls_sig, map_sig, tool_sig, prod_sig, att_sig, out)


def test_v8_direct_vs_specialize_lifted_equivalence_all_272_configs() -> None:
    """specialize_lifted produces structurally isomorphic DerivedLanguage & identical outcomes to derive_product_direct."""
    fams = [
        "statemachine",
        "statemachine_extended",
        "project_workloads",
        "guarded_workflows",
        "guarded_workflows_modular",
        "statemachine_no_unique",
    ]
    total = 0
    for fn in fams:
        reg, lfam, _ = load_hlpl_family(family_dir(fn) / "family.hlpl")
        val = lift_family(reg, lfam)
        _, cfgs = enumerate_uvl_configurations(Path(lfam.featureModel.uvlPath))
        for i, cfg in enumerate(cfgs):
            total += 1
            fcfg = make_feature_configuration(
                reg, lfam.featureModel, cfg, cfg_id=f"c{i}"
            )
            d1, _ = derive_product_direct(reg, lfam, fcfg)
            d2, _ = specialize_lifted(reg, val, fcfg)
            assert _product_structural_signature(
                reg, d1
            ) == _product_structural_signature(reg, d2)
    assert total == 272


def test_v8_optional_assignment_on_required_attr_rejected(tmp_path: Path) -> None:
    """Mutating a compatible baseline ('state' name=(ID | STRING)?;) turns COMPATIBLE -> INCOMPATIBLE."""
    sm_dir = family_dir("statemachine")
    for f in sm_dir.iterdir():
        (tmp_path / f.name).write_bytes(f.read_bytes())

    cfg = {
        "StateMachine": True,
        "GraphicalStates": True,
        "TextualStates": True,
        "GraphicalTransitions": True,
        "TextualTransitions": False,
        "IdentifierNames": True,
        "QuotedReferences": False,
    }

    # 1. Verify baseline is genuinely COMPATIBLE
    reg0, lfam0, meta0 = load_hlpl_family(tmp_path / "family.hlpl")
    val0 = lift_family(reg0, lfam0)
    cap0, _ = derive_guarded_capabilities(reg0, val0)
    cmod0 = derive_obligations(reg0, val0, cap0)
    solve_compatibility(cmod0, meta0["fm_z3"])
    d0, _ = derive_product_direct(
        reg0, lfam0, make_feature_configuration(reg0, lfam0.featureModel, cfg)
    )
    assert analyze_product_ecore(reg0, lfam0, d0)["outcome"] == "COMPATIBLE"
    assert evaluate_compat_outcome(cmod0, cfg) == "COMPATIBLE"

    # 2. Mutate State.name assignment to optional (name=(ID | STRING)?)
    ts_langium = tmp_path / "mod_textual_states.langium"
    txt = ts_langium.read_text(encoding="utf-8")
    mut_txt = txt.replace("name=(ID | STRING)", "name=(ID | STRING)?")
    assert mut_txt != txt, "Mutation must change the grammar text"
    ts_langium.write_text(mut_txt, encoding="utf-8")

    reg, lfam, meta = load_hlpl_family(tmp_path / "family.hlpl")
    val = lift_family(reg, lfam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    solve_compatibility(cmod, meta["fm_z3"])

    fcfg = make_feature_configuration(reg, lfam.featureModel, cfg)
    dlang, _ = derive_product_direct(reg, lfam, fcfg)
    p_res = analyze_product_ecore(reg, lfam, dlang)
    s_out = evaluate_compat_outcome(cmod, cfg)
    assert p_res["outcome"] == "INCOMPATIBLE"
    assert any("omits required features" in msg for msg in p_res["initialization"])
    assert s_out == "INCOMPATIBLE"


def test_v8_cyclic_reachability_terminates_and_unsupported_node_detected(
    tmp_path: Path,
) -> None:
    """Cyclic RuleCall terminates finitely; UnsupportedGrammarNode -> UNSUPPORTED in both paths."""
    uvl_p = tmp_path / "family.uvl"
    uvl_p.write_text("features\n    Root\n", encoding="utf-8")

    pkg = EPackage("cyc", nsURI="https://example.org/cyc", nsPrefix="cyc")
    root_c = EClass("Root")
    item_c = EClass("Item")
    name_a = EAttribute("name", EString, lower=1, upper=1)
    item_c.eStructuralFeatures.append(name_a)
    items_r = EReference("items", item_c, containment=True, lower=0, upper=-1)
    root_c.eStructuralFeatures.append(items_r)
    pkg.eClassifiers.extend([root_c, item_c])

    reg = MetamodelRegistry()
    reg.register_package(pkg)
    ecore_p = tmp_path / "base.ecore"
    res = reg.rs.create_resource(URI(str(ecore_p)))
    res.append(pkg)
    res.save()

    pool = reg.create("variability", "ExpressionPool", id="pool_cyc")
    fm, feat_map, _ = import_uvl_to_ecore(reg, uvl_p, pool)
    from authoring.uvl_importer import ExpressionBuilder

    eb = ExpressionBuilder(reg, pool, feat_map)
    lfam = reg.create(
        "family",
        "LanguageFamily",
        id="fam_cyc",
        name="cyc",
        featureModel=fm,
        expressionPool=pool,
    )
    mod = reg.create("family", "LanguageModule", id="m_base", name="m_base")
    cc = reg.create("family", "ClassifierContribution", id="cc_base")
    cc.classifiers.extend([root_c, item_c])
    mod.abstractContributions.append(cc)

    tfrag = reg.create("textual", "GrammarFragment", id="tf_cyc", name="tf_cyc")
    id_term = reg.create(
        "textual",
        "TerminalDefinition",
        id="t_id",
        name="ID",
        pattern="/[a-z]+/",
        hidden=False,
        isPredefined=True,
    )
    tfrag.terminals.append(id_term)
    p_item = reg.create(
        "textual",
        "Production",
        id="p_item",
        name="Item",
        semanticType=item_c,
        isEntryCandidate=True,
    )
    seq = reg.create("textual", "Sequence")
    aa = reg.create(
        "textual", "AttributeAssignment", id="aa_name", feature=name_a, operator="="
    )
    aa.terminals.append(id_term)
    rc_self = reg.create("textual", "RuleCall", target=p_item)
    unsup = reg.create("textual", "UnsupportedGrammarNode", kind="PredicatedAction")
    seq.elements.extend([aa, rc_self, unsup])
    p_item.body = seq
    tfrag.productions.append(p_item)
    mod.textualFragments.append(tfrag)

    itg = reg.create("integration", "IntegrationFragment", id="itg_cyc")
    AttKind = reg.cls("integration", "AttachmentKind")
    att = reg.create(
        "integration",
        "Attachment",
        id="att_item",
        kind=AttKind.OWNER,
        entryProduction=p_item,
        ownerType=root_c,
        containment=items_r,
    )
    itg.attachments.append(att)
    mod.integrationFragments.append(itg)
    lfam.baseModule = mod
    lfam.modules.append(mod)
    lfam.activations.append(
        reg.create(
            "family",
            "ModuleActivation",
            id="act_base",
            module=mod,
            condition=eb.const(True),
        )
    )

    val = lift_family(reg, lfam)
    cap, cap_meta = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap, cap_meta)
    cfg = {"Root": True}
    fcfg = make_feature_configuration(reg, fm, cfg)
    dlang, ctx = derive_product_direct(reg, lfam, fcfg)
    p_res = analyze_product_ecore(reg, lfam, dlang, ctx)
    s_out = evaluate_compat_outcome(cmod, cfg)
    assert p_res["outcome"] == "UNSUPPORTED"
    assert s_out == "UNSUPPORTED"


def test_v8_derived_xmi_to_langium_and_ecorejs_store(tmp_path: Path) -> None:
    """Full V8 Ecore E2E: .hlpl -> derived.xmi + product.ecore -> generate -> ecore.js store."""
    reg, lfam, _ = load_hlpl_family(family_dir("statemachine") / "family.hlpl")
    cfg = {
        "StateMachine": True,
        "GraphicalStates": True,
        "TextualStates": False,
        "GraphicalTransitions": False,
        "TextualTransitions": True,
        "IdentifierNames": False,
        "QuotedReferences": True,
    }
    fcfg = make_feature_configuration(reg, lfam.featureModel, cfg)
    dlang, ctx = derive_product_direct(reg, lfam, fcfg)
    res = analyze_product_ecore(reg, lfam, dlang, ctx)
    assert res["outcome"] == "COMPATIBLE"

    drv_dir = tmp_path / "drv"
    reg.save_analysis_bundle(drv_dir, lfam)
    reg.save_xmi(fcfg, drv_dir / "configuration.xmi")
    reg.save_xmi(dlang.productPackage, drv_dir / "product.ecore")
    reg.save_xmi(dlang, drv_dir / "derived.xmi")

    # Reload DerivedLanguage in a fresh registry and generate editor
    reg2 = MetamodelRegistry()
    for ep in sorted(drv_dir.glob("*.ecore")):
        reg2.register_package(require_epackage(reg2.load_xmi(ep)))
    dlang2 = reg2.load_xmi_as(drv_dir / "derived.xmi", DerivedLanguage)

    gen_dir = tmp_path / "gen"
    gen_res = generate_editor_from_derived(dlang2, gen_dir)
    assert gen_res["runnable"] is True
    assert (gen_dir / "langium" / "doc_StateMachine" / "generated" / "module.ts").exists()  # session document
    desc = json.loads((gen_dir / "product_descriptor.json").read_text(encoding="utf-8"))
    assert desc["session_class"] == "StateMachine"

    # Load product.ecore into ecore.js EcoreSessionStore.fromProductEcoreXmi and round-trip XMI
    ecore_xmi = (drv_dir / "product.ecore").read_text(encoding="utf-8")
    ts_probe = tmp_path / "probe_store.ts"
    ts_probe.write_text(
        f"""
import {{ EcoreSessionStore }} from "{(WORKBENCH / "runtime" / "ecore_store.ts").as_posix()}";
const store = EcoreSessionStore.fromProductEcoreXmi({json.dumps(ecore_xmi)}, "StateMachine");
const State = store.pkg.get("eClassifiers").array().find((c: any) => c.get("name") === "State");
const s1 = State.create({{ name: "Idle" }});
store.root.get("states").add(s1);
const xmi = store.toXmi();
store.loadXmi(xmi);
if (store.root.get("states").size() !== 1 || store.root.get("states").at(0).get("name") !== "Idle") {{
  throw new Error("Round-trip mismatch");
}}
console.log("V8_ECORE_STORE_FROM_PRODUCT_OK");
""",
        encoding="utf-8",
    )
    proc = subprocess.run(
        ["bun", "run", str(ts_probe)],
        cwd=str(WORKBENCH),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    assert "V8_ECORE_STORE_FROM_PRODUCT_OK" in proc.stdout


def test_v9_cross_root_forward_ref_copier() -> None:
    """Global two-phase clone_eobjects resolves forward cross-root references A->B without mutating sources."""
    from models.ecore_copier import clone_eobjects

    pkg = EPackage("fwd", nsURI="https://example.org/fwd", nsPrefix="fwd")
    a_cls = EClass("A")
    b_cls = EClass("B")
    b_cls.eStructuralFeatures.append(EAttribute("label", EString, lower=1, upper=1))
    a_cls.eStructuralFeatures.append(
        EReference("refB", b_cls, containment=False, lower=0, upper=1)
    )
    pkg.eClassifiers.extend([a_cls, b_cls])

    b_orig = b_cls(label="target_b")
    a_orig = a_cls(refB=b_orig)

    rebind: dict[Any, Any] = {}
    a_copy, b_copy = clone_eobjects([a_orig, b_orig], rebind)
    assert a_copy is not a_orig and b_copy is not b_orig
    assert a_copy.eGet("refB") is b_copy
    assert a_orig.eGet("refB") is b_orig


def test_v9_standalone_obligations_from_reloaded_xmi_without_cap_meta(
    tmp_path: Path,
) -> None:
    """derive_obligations(reg, val, cap) works with cap_meta=None from freshly reloaded XMI."""
    reg, lfam, meta = load_hlpl_family(
        family_dir("statemachine") / "family.hlpl"
    )
    val = lift_family(reg, lfam)
    cap, _ = derive_guarded_capabilities(reg, val)
    reg.save_analysis_bundle(tmp_path, lfam, val=val, cap=cap)

    reg2 = MetamodelRegistry()
    for ep in sorted(tmp_path.glob("*.ecore")):
        reg2.register_package(require_epackage(reg2.load_xmi(ep)))
    val2 = reg2.load_xmi_as(tmp_path / "lifted.xmi", VariabilityAwareLanguage)
    cap2 = reg2.load_xmi_as(tmp_path / "capabilities.xmi", CapabilityModel)
    cmod2 = derive_obligations(reg2, val2, cap2)

    cfg_ok = {
        "StateMachine": True,
        "GraphicalStates": True,
        "TextualStates": False,
        "GraphicalTransitions": False,
        "TextualTransitions": True,
        "IdentifierNames": False,
        "QuotedReferences": True,
    }
    cfg_bad = {
        "StateMachine": True,
        "GraphicalStates": True,
        "TextualStates": False,
        "GraphicalTransitions": False,
        "TextualTransitions": True,
        "IdentifierNames": False,
        "QuotedReferences": False,
    }
    assert evaluate_compat_outcome(cmod2, cfg_ok) == "COMPATIBLE"
    assert evaluate_compat_outcome(cmod2, cfg_bad) == "INCOMPATIBLE"
