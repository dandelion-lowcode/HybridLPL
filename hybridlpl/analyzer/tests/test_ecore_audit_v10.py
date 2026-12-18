"""V10 Ecore audit regressions: representation-only, requireSite, multi-path reachability, deep equivalence."""

from __future__ import annotations

import random
import tempfile
from pathlib import Path
from typing import Any

from pyecore.ecore import EAttribute, EClass, EPackage, EReference, EString
from pyecore.resources import URI

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import (
    derive_obligations,
    solve_compatibility,
)
from authoring.hlpl_parser import load_hlpl_family
from authoring.langium_importer import PREDEFINED_TERMINALS
from authoring.uvl_importer import (
    ExpressionBuilder,
    enumerate_uvl_configurations,
    eval_bexpr,
    import_uvl_to_ecore,
)
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family, specialize_lifted
from fixtures.paths import family_dir
from models.ecore_registry import MetamodelRegistry
from scripts.benchmark_scalability import (
    build_ecore_parametric_family,
    build_ecore_shared_coupled_family,
)


def _deep_derived_signature(dlang: Any) -> dict[str, Any]:
    """Canonical recursive semantic signature of DerivedLanguage (V10)."""
    pkg = dlang.productPackage
    classes_sig = {}
    for clf in sorted(pkg.eClassifiers, key=lambda c: c.name):
        if isinstance(clf, EClass):
            feats_sig = []
            for sf in sorted(clf.eStructuralFeatures, key=lambda f: f.name):
                if isinstance(sf, EAttribute):
                    feats_sig.append(
                        (
                            "attr",
                            sf.name,
                            sf.eType.name if sf.eType else None,
                            sf.lower,
                            sf.upper,
                            sf.default_value,
                        )
                    )
                elif isinstance(sf, EReference):
                    feats_sig.append(
                        (
                            "ref",
                            sf.name,
                            sf.eType.name if sf.eType else None,
                            sf.containment,
                            sf.lower,
                            sf.upper,
                        )
                    )
            classes_sig[clf.name] = {
                "abstract": clf.abstract,
                "supertypes": sorted(s.name for s in clf.eSuperTypes),
                "features": feats_sig,
            }

    mappings_sig = sorted(
        (
            m.eClass.name,
            m.id,
            m.domainClass.name if m.domainClass else None,
            m.containment.name if m.containment else None,
            tuple(sorted(lb.attribute.name for lb in m.labels if lb.attribute)),
        )
        for gf in dlang.graphicalFragments
        for m in gf.mappings
    )
    tools_sig = sorted(
        (
            t.eClass.name,
            t.id,
            t.mapping.id if t.mapping else None,
            tuple(
                sorted(
                    (
                        ib.feature.name if ib.feature else None,
                        ib.sourceKind.name
                        if hasattr(ib.sourceKind, "name")
                        else str(ib.sourceKind),
                        ib.inputBinding.domain.name
                        if ib.inputBinding and ib.inputBinding.domain
                        else None,
                    )
                    for ib in getattr(t, "initializations", [])
                )
            ),
        )
        for gf in dlang.graphicalFragments
        for t in gf.tools
    )
    prods_sig = sorted(
        (p.name, p.semanticType.name if p.semanticType else None)
        for tf in dlang.grammarFragments
        for p in tf.productions
    )
    terms_sig = sorted(
        (t.name, t.pattern, t.hidden)
        for tf in dlang.grammarFragments
        for t in tf.terminals
    )
    atts_sig = sorted(
        (
            a.id,
            a.ownerType.name if a.ownerType else None,
            a.containment.name if a.containment else None,
            a.entryProduction.name if a.entryProduction else None,
        )
        for itg in dlang.integrationFragments
        for a in itg.attachments
    )
    scopes_sig = sorted(
        (
            s.site.id if s.site else None,
            s.namingAttribute.name if s.namingAttribute else None,
            s.scopeExpr.kind.name if s.scopeExpr else None,
        )
        for itg in dlang.integrationFragments
        for s in itg.scopes
    )
    constraints_sig = sorted(
        (c.eClass.name, c.attribute.name if c.attribute else None)
        for c in dlang.semanticConstraints
    )
    intentions_sig = sorted(i.eClass.name for i in dlang.intentions)

    return {
        "classes": classes_sig,
        "mappings": mappings_sig,
        "tools": tools_sig,
        "productions": prods_sig,
        "terminals": terms_sig,
        "attachments": atts_sig,
        "scopes": scopes_sig,
        "constraints": constraints_sig,
        "intentions": intentions_sig,
    }


def test_v10_representation_only_requirement_enforced() -> None:
    """RepresentationRequirement without ConstructionRequirement must still reject unrepresented class."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        uvl = tmp / "rep.uvl"
        uvl.write_text("features\n    Root\n", encoding="utf-8")

        reg = MetamodelRegistry()
        pkg = EPackage("rep_only", nsURI="https://hlpl.org/test/reponly", nsPrefix="ro")
        root_c = EClass("Root")
        item_c = EClass("Item")
        name_a = EAttribute("name", EString, lower=0, upper=1)
        item_c.eStructuralFeatures.append(name_a)
        cref = EReference("items", item_c, containment=True, lower=0, upper=-1)
        root_c.eStructuralFeatures.append(cref)
        pkg.eClassifiers.extend([root_c, item_c])
        reg.register_package(pkg)
        res = reg.rs.create_resource(URI(str(tmp / "rep_only.ecore")))
        res.append(pkg)
        res.save()

        pool = reg.create("variability", "ExpressionPool", id="pool")
        fm, feat_map, fm_z3 = import_uvl_to_ecore(reg, uvl, pool)
        eb = ExpressionBuilder(reg, pool, feat_map)
        lfam = reg.create(
            "family",
            "LanguageFamily",
            id="fam",
            name="RepOnly",
            featureModel=fm,
            expressionPool=pool,
        )
        m_base = reg.create("family", "LanguageModule", id="m_base", name="m_base")
        cc = reg.create("family", "ClassifierContribution", id="cc")
        cc.classifiers.extend([root_c, item_c])
        m_base.abstractContributions.append(cc)
        m_base.intentions.append(
            reg.create(
                "constraints",
                "RepresentationRequirement",
                id="rreq_item",
                element=item_c,
                required=True,
            )
        )
        lfam.baseModule = m_base
        lfam.modules.append(m_base)
        lfam.activations.append(
            reg.create(
                "family",
                "ModuleActivation",
                id="act",
                module=m_base,
                condition=eb.const(True),
            )
        )

        fcfg = make_feature_configuration(reg, fm, {"Root": True})
        dlang, _ = derive_product_direct(reg, lfam, fcfg)
        analyze_product_ecore(reg, None, dlang)
        assert dlang.outcome.name == "INCOMPATIBLE"

        val = lift_family(reg, lfam)
        cap, _ = derive_guarded_capabilities(reg, val)
        cmod = derive_obligations(reg, val, cap)
        solve_compatibility(cmod, fm_z3)
        sat_map = {r.outcome.name: r.isSatisfiable for r in cmod.outcomeRegions}
        assert sat_map["INCOMPATIBLE"] is True
        assert sat_map["COMPATIBLE"] is False


def test_v10_require_site_zero_active_sites_rejected() -> None:
    """AddressabilityRequirement with requireSite=True and 0 active ReferenceSites must fail."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        uvl = tmp / "reqsite.uvl"
        uvl.write_text("features\n    Root\n", encoding="utf-8")

        reg = MetamodelRegistry()
        pkg = EPackage("req_site", nsURI="https://hlpl.org/test/reqsite", nsPrefix="rs")
        root_c = EClass("Root")
        tgt_c = EClass("Target")
        t_name = EAttribute("name", EString, lower=1, upper=1)
        tgt_c.eStructuralFeatures.append(t_name)
        src_c = EClass("Source")
        s_ref = EReference("target", tgt_c, containment=False, lower=1, upper=1)
        src_c.eStructuralFeatures.append(s_ref)
        pkg.eClassifiers.extend([root_c, tgt_c, src_c])
        reg.register_package(pkg)
        res = reg.rs.create_resource(URI(str(tmp / "reqsite.ecore")))
        res.append(pkg)
        res.save()

        pool = reg.create("variability", "ExpressionPool", id="pool")
        fm, feat_map, _ = import_uvl_to_ecore(reg, uvl, pool)
        eb = ExpressionBuilder(reg, pool, feat_map)
        lfam = reg.create(
            "family",
            "LanguageFamily",
            id="fam",
            name="ReqSite",
            featureModel=fm,
            expressionPool=pool,
        )
        m_base = reg.create("family", "LanguageModule", id="m_base", name="m_base")
        cc = reg.create("family", "ClassifierContribution", id="cc")
        cc.classifiers.extend([root_c, tgt_c, src_c])
        m_base.abstractContributions.append(cc)
        AddrMode = reg.cls("constraints", "AddressabilityMode")
        m_base.intentions.append(
            reg.create(
                "constraints",
                "AddressabilityRequirement",
                id="areq",
                reference=s_ref,
                intendedScope=reg.create("constraints", "GlobalSelector"),
                mode=AddrMode.EVERY_ACTIVE_SITE,
                requireSite=True,
            )
        )
        lfam.baseModule = m_base
        lfam.modules.append(m_base)
        lfam.activations.append(
            reg.create(
                "family",
                "ModuleActivation",
                id="act",
                module=m_base,
                condition=eb.const(True),
            )
        )

        fcfg = make_feature_configuration(reg, fm, {"Root": True})
        dlang, _ = derive_product_direct(reg, lfam, fcfg)
        rep = analyze_product_ecore(reg, None, dlang)
        assert dlang.outcome.name == "INCOMPATIBLE"
        assert any(
            "requires an active ReferenceSite" in msg for msg in rep["addressability"]
        )


def test_v10_multiple_reachability_paths_F_or_G() -> None:
    """Alternative reachability paths under F and G to same production yield F | G."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        uvl = tmp / "reach.uvl"
        uvl.write_text(
            "features\n    Root\n        optional\n            F\n            G\n",
            encoding="utf-8",
        )

        reg = MetamodelRegistry()
        pkg = EPackage(
            "reach_fg", nsURI="https://hlpl.org/test/reachfg", nsPrefix="rfg"
        )
        root_c = EClass("Root")
        item_c = EClass("Item")
        name_a = EAttribute("name", EString, lower=1, upper=1)
        item_c.eStructuralFeatures.append(name_a)
        cref = EReference("items", item_c, containment=True, lower=0, upper=-1)
        root_c.eStructuralFeatures.append(cref)
        pkg.eClassifiers.extend([root_c, item_c])
        reg.register_package(pkg)
        res = reg.rs.create_resource(URI(str(tmp / "reach.ecore")))
        res.append(pkg)
        res.save()

        pool = reg.create("variability", "ExpressionPool", id="pool")
        fm, feat_map, _ = import_uvl_to_ecore(reg, uvl, pool)
        eb = ExpressionBuilder(reg, pool, feat_map)
        lfam = reg.create(
            "family",
            "LanguageFamily",
            id="fam",
            name="ReachFG",
            featureModel=fm,
            expressionPool=pool,
        )
        m_base = reg.create("family", "LanguageModule", id="m_base", name="m_base")
        cc = reg.create("family", "ClassifierContribution", id="cc")
        cc.classifiers.extend([root_c, item_c])
        m_base.abstractContributions.append(cc)
        m_base.intentions.append(
            reg.create(
                "constraints", "ConstructionRequirement", id="creq", domainClass=item_c
            )
        )

        # Target production P in base module
        tfrag = reg.create("textual", "GrammarFragment", id="tf_base", name="tf_base")
        id_term = reg.create(
            "textual",
            "TerminalDefinition",
            id="tid",
            name="ID",
            pattern=PREDEFINED_TERMINALS["ID"]["pattern"],
            isPredefined=True,
        )
        tfrag.terminals.append(id_term)
        p_target = reg.create(
            "textual",
            "Production",
            id="p_item",
            name="Item",
            semanticType=item_c,
            isEntryCandidate=True,
        )
        aa = reg.create("textual", "AttributeAssignment", id="aa_name", feature=name_a)
        aa.terminals.append(id_term)
        p_target.body = aa

        tfrag.productions.append(p_target)
        m_base.textualFragments.append(tfrag)
        lfam.baseModule = m_base
        lfam.modules.append(m_base)
        lfam.activations.append(
            reg.create(
                "family",
                "ModuleActivation",
                id="act_b",
                module=m_base,
                condition=eb.const(True),
            )
        )

        AttKind = reg.cls("integration", "AttachmentKind")
        # Path 1 under F: direct root attachment to p_target
        mf = reg.create("family", "LanguageModule", id="m_f", name="m_f")
        itg_f = reg.create("integration", "IntegrationFragment", id="itg_f")
        itg_f.attachments.append(
            reg.create(
                "integration",
                "Attachment",
                id="att_f",
                kind=AttKind.OWNER,
                entryProduction=p_target,
                ownerType=root_c,
                containment=cref,
            )
        )
        mf.integrationFragments.append(itg_f)
        lfam.modules.append(mf)
        lfam.activations.append(
            reg.create(
                "family",
                "ModuleActivation",
                id="act_f",
                module=mf,
                condition=eb.feat("F"),
            )
        )

        # Path 2 under G: root attachment to p_mid -> p_target
        mg = reg.create("family", "LanguageModule", id="m_g", name="m_g")
        tfrag_g = reg.create("textual", "GrammarFragment", id="tf_g", name="tf_g")
        p_mid = reg.create(
            "textual",
            "Production",
            id="p_mid",
            name="Mid",
            semanticType=item_c,
            isEntryCandidate=True,
        )
        aa_mid = reg.create(
            "textual", "AttributeAssignment", id="aa_mid", feature=name_a
        )
        aa_mid.terminals.append(id_term)
        rc_mid = reg.create("textual", "RuleCall", id="rc_mid", target=p_target)
        seq_mid = reg.create("textual", "Sequence", id="seq_mid")
        seq_mid.elements.extend([aa_mid, rc_mid])
        p_mid.body = seq_mid
        tfrag_g.productions.append(p_mid)
        mg.textualFragments.append(tfrag_g)
        itg_g = reg.create("integration", "IntegrationFragment", id="itg_g")
        itg_g.attachments.append(
            reg.create(
                "integration",
                "Attachment",
                id="att_g",
                kind=AttKind.OWNER,
                entryProduction=p_mid,
                ownerType=root_c,
                containment=cref,
            )
        )
        mg.integrationFragments.append(itg_g)
        lfam.modules.append(mg)
        lfam.activations.append(
            reg.create(
                "family",
                "ModuleActivation",
                id="act_g",
                module=mg,
                condition=eb.feat("G"),
            )
        )

        val = lift_family(reg, lfam)
        cap, _ = derive_guarded_capabilities(reg, val)
        cmod = derive_obligations(reg, val, cap)
        reg_map = {r.outcome.name: r.condition for r in cmod.outcomeRegions}

        _, cfgs = enumerate_uvl_configurations(uvl)
        for c in cfgs:
            fcfg = make_feature_configuration(reg, fm, c)
            dlang, _ = derive_product_direct(reg, lfam, fcfg)
            rep = analyze_product_ecore(reg, None, dlang)
            expected = "COMPATIBLE" if (c["F"] or c["G"]) else "INCOMPATIBLE"
            assert dlang.outcome.name == expected, f"{c}: {rep}"
            sym_outs = [o for o, cond in reg_map.items() if eval_bexpr(cond, c)]
            assert sym_outs == [expected]


def test_v10_benchmark_families_small_k_semantic_validity() -> None:
    """Both repaired benchmark families must have mixed COMPATIBLE/INCOMPATIBLE and sym == exh."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for builder, k in [
            (build_ecore_parametric_family, 2),
            (build_ecore_shared_coupled_family, 4),
        ]:
            reg, lfam, _, uvl_path = builder(k, tmp)
            val = lift_family(reg, lfam)
            cap, _ = derive_guarded_capabilities(reg, val)
            cmod = derive_obligations(reg, val, cap)
            reg_map = {r.outcome.name: r.condition for r in cmod.outcomeRegions}
            _, cfgs = enumerate_uvl_configurations(uvl_path)
            outcomes = []
            for c in cfgs:
                fcfg = make_feature_configuration(reg, lfam.featureModel, c)
                dlang, _ = derive_product_direct(reg, lfam, fcfg)
                analyze_product_ecore(reg, None, dlang)
                outcomes.append(dlang.outcome.name)
                sym_outs = [o for o, cond in reg_map.items() if eval_bexpr(cond, c)]
                assert sym_outs == [dlang.outcome.name]
            assert "COMPATIBLE" in outcomes and "INCOMPATIBLE" in outcomes


def test_v10_full_recursive_model_equivalence_and_negative_mutation() -> None:
    """Deep recursive DerivedLanguage comparator agrees for direct vs specialized and detects tool mutation."""
    hlpl_path = (
        family_dir("statemachine")
        / "family.hlpl"
    )
    reg, lfam, _ = load_hlpl_family(hlpl_path)
    val = lift_family(reg, lfam)

    cfg_map = {
        "StateMachine": True,
        "GraphicalStates": True,
        "TextualStates": False,
        "GraphicalTransitions": False,
        "TextualTransitions": True,
        "IdentifierNames": True,
        "QuotedReferences": False,
    }
    fcfg = make_feature_configuration(reg, lfam.featureModel, cfg_map)
    d_dir, _ = derive_product_direct(reg, lfam, fcfg)
    d_spec, _ = specialize_lifted(reg, val, fcfg)
    sig_dir = _deep_derived_signature(d_dir)
    sig_spec = _deep_derived_signature(d_spec)
    assert sig_dir == sig_spec

    # Negative mutation test: mutate tool inputBinding domain and verify comparator detects it
    LexDom = reg.cls("constraints", "LexicalDomain")
    d_dir.graphicalFragments[0].tools[0].initializations[
        0
    ].inputBinding.domain = LexDom.INT  # the input is STRING since step 3 (no `restrict node`)
    assert _deep_derived_signature(d_dir) != sig_spec


def test_v10_inherited_required_attribute_checked() -> None:
    """Both exhaustive and symbolic Ecore analyzers check inherited required attributes."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        uvl = tmp / "inherit.uvl"
        uvl.write_text(
            "features\n  Root\n    optional\n      InitName\n", encoding="utf-8"
        )

        reg = MetamodelRegistry()
        pool = reg.create("variability", "ExpressionPool", id="pool")
        fm, feat_map, _ = import_uvl_to_ecore(reg, uvl, pool)
        eb = ExpressionBuilder(reg, pool, feat_map)

        pkg = EPackage(
            "inheritdom", nsURI="http://example.org/inheritdom", nsPrefix="inheritdom"
        )
        root_c = EClass("Root")
        named_c = EClass("NamedElement")
        named_c.abstract = True
        a_name = EAttribute("name", EString, lower=1)
        named_c.eStructuralFeatures.append(a_name)
        task_c = EClass("Task")
        task_c.eSuperTypes.append(named_c)
        r_tasks = EReference("tasks", task_c, containment=True, lower=0, upper=-1)
        root_c.eStructuralFeatures.append(r_tasks)
        pkg.eClassifiers.extend([root_c, named_c, task_c])
        reg.register_package(pkg)
        res = reg.rs.create_resource(URI(str(tmp / "inherit.ecore")))
        res.append(pkg)
        res.save()

        lfam = reg.create(
            "family",
            "LanguageFamily",
            id="inherit_fam",
            name="inherit_fam",
            featureModel=fm,
            expressionPool=pool,
        )
        m_base = reg.create("family", "LanguageModule", id="m_base", name="m_base")
        cc = reg.create("family", "ClassifierContribution", id="cc_base")
        cc.classifiers.extend([root_c, named_c, task_c])
        m_base.abstractContributions.append(cc)
        m_base.intentions.append(
            reg.create(
                "constraints",
                "ConstructionRequirement",
                id="creq_task",
                domainClass=task_c,
            )
        )

        gf = reg.create("graphical", "GraphicalFragment", id="gf_base", name="gf_base")
        nm = reg.create(
            "graphical",
            "NodeMapping",
            id="task_node",
            domainClass=task_c,
            containment=r_tasks,
        )
        nm.labels.append(
            reg.create("graphical", "LabelMapping", id="task_lbl", attribute=a_name)
        )
        gf.mappings.append(nm)
        m_base.graphicalFragments.append(gf)

        m_noinit = reg.create(
            "family", "LanguageModule", id="m_noinit", name="m_noinit"
        )
        gf_noinit = reg.create(
            "graphical", "GraphicalFragment", id="gf_noinit", name="gf_noinit"
        )
        gf_noinit.tools.append(
            reg.create("graphical", "CreateNode", id="cn_task", mapping=nm)
        )
        m_noinit.graphicalFragments.append(gf_noinit)

        m_init = reg.create("family", "LanguageModule", id="m_init", name="m_init")
        gf_init = reg.create(
            "graphical", "GraphicalFragment", id="gf_init", name="gf_init"
        )
        cn_ok = reg.create("graphical", "CreateNode", id="cn_task_ok", mapping=nm)
        InSrc = reg.cls("graphical", "InputSourceKind")
        LexDom = reg.cls("constraints", "LexicalDomain")
        cn_ok.initializations.append(
            reg.create(
                "graphical",
                "InitializationBinding",
                id="init_task_name",
                feature=a_name,
                sourceKind=InSrc.INPUT,
                inputBinding=reg.create(
                    "graphical", "InputBinding", id="ib_task_name", domain=LexDom.STRING
                ),  # the input reads the attribute's (unrestricted) domain
            )
        )
        gf_init.tools.append(cn_ok)
        m_init.graphicalFragments.append(gf_init)

        lfam.baseModule = m_base
        lfam.modules.extend([m_base, m_noinit, m_init])
        lfam.activations.extend(
            [
                reg.create(
                    "family",
                    "ModuleActivation",
                    id="act_base",
                    module=m_base,
                    condition=eb.const(True),
                ),
                reg.create(
                    "family",
                    "ModuleActivation",
                    id="act_noinit",
                    module=m_noinit,
                    condition=eb.not_(eb.feat("InitName")),
                ),
                reg.create(
                    "family",
                    "ModuleActivation",
                    id="act_init",
                    module=m_init,
                    condition=eb.feat("InitName"),
                ),
            ]
        )

        val = lift_family(reg, lfam)
        cap, _ = derive_guarded_capabilities(reg, val)
        cmod = derive_obligations(reg, val, cap)
        reg_map = {r.outcome.name: r.condition for r in cmod.outcomeRegions}

        _, cfgs = enumerate_uvl_configurations(uvl)
        for c in cfgs:
            fcfg = make_feature_configuration(reg, fm, c)
            dlang, _ = derive_product_direct(reg, lfam, fcfg)
            rep = analyze_product_ecore(reg, None, dlang)
            expected = "COMPATIBLE" if c["InitName"] else "INCOMPATIBLE"
            assert dlang.outcome.name == expected, f"{c}: {rep}"
            sym_outs = [o for o, cond in reg_map.items() if eval_bexpr(cond, c)]
            assert sym_outs == [expected]
            if not c["InitName"]:
                assert any("name" in msg for msg in rep["initialization"])


def test_v10_randomized_ecore_families() -> None:
    """10 randomized Ecore families: direct == specialized and symbolic == exhaustive across all configs."""
    rng = random.Random(42)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for seed_idx in range(10):
            f_names = ["GItem", "TItem", "TLink"]
            if rng.random() < 0.5:
                f_names.append("Quoted")
            uvl_lines = ["features", "  Root", "    optional"] + [
                f"      {fn}" for fn in f_names
            ]
            uvl = tmp / f"rand_{seed_idx}.uvl"
            uvl.write_text("\n".join(uvl_lines) + "\n", encoding="utf-8")

            reg = MetamodelRegistry()
            pool = reg.create("variability", "ExpressionPool", id="pool")
            fm, feat_map, _ = import_uvl_to_ecore(reg, uvl, pool)
            eb = ExpressionBuilder(reg, pool, feat_map)

            pkg = EPackage(
                f"rdom{seed_idx}",
                nsURI=f"http://example.org/rdom{seed_idx}",
                nsPrefix=f"rdom{seed_idx}",
            )
            root_c = EClass("Root")
            item_c = EClass("Item")
            a_name = EAttribute("name", EString, lower=1)
            item_c.eStructuralFeatures.append(a_name)
            r_items = EReference("items", item_c, containment=True, lower=0, upper=-1)
            link_c = EClass("Link")
            r_src = EReference("src", item_c, containment=False, lower=1, upper=1)
            r_tgt = EReference("tgt", item_c, containment=False, lower=1, upper=1)
            link_c.eStructuralFeatures.extend([r_src, r_tgt])
            r_links = EReference("links", link_c, containment=True, lower=0, upper=-1)
            root_c.eStructuralFeatures.extend([r_items, r_links])
            pkg.eClassifiers.extend([root_c, item_c, link_c])
            reg.register_package(pkg)
            res = reg.rs.create_resource(URI(str(tmp / f"rdom_{seed_idx}.ecore")))
            res.append(pkg)
            res.save()

            lfam = reg.create(
                "family",
                "LanguageFamily",
                id=f"rfam_{seed_idx}",
                name=f"rfam_{seed_idx}",
                featureModel=fm,
                expressionPool=pool,
            )
            m_abs = reg.create("family", "LanguageModule", id="m_abs", name="m_abs")
            cc = reg.create("family", "ClassifierContribution", id="cc_abs")
            cc.classifiers.extend([root_c, item_c, link_c])
            m_abs.abstractContributions.append(cc)
            m_abs.constraints.append(
                reg.create(
                    "constraints",
                    "UniqueNameConstraint",
                    id="unq",
                    attribute=a_name,
                    context=reg.create("constraints", "GlobalSelector"),
                )
            )
            m_abs.intentions.append(
                reg.create(
                    "constraints",
                    "ConstructionRequirement",
                    id="creq_item",
                    domainClass=item_c,
                )
            )
            lfam.baseModule = m_abs
            lfam.modules.append(m_abs)
            lfam.activations.append(
                reg.create(
                    "family",
                    "ModuleActivation",
                    id="act_abs",
                    module=m_abs,
                    condition=eb.const(True),
                )
            )

            # Graphical Item module
            InSrc = reg.cls("graphical", "InputSourceKind")
            LexDom = reg.cls("constraints", "LexicalDomain")
            g_dom = LexDom.STRING if rng.random() < 0.5 else LexDom.ID
            m_g = reg.create("family", "LanguageModule", id="m_g", name="m_g")
            gf = reg.create("graphical", "GraphicalFragment", id="gf", name="gf")
            nm = reg.create(
                "graphical",
                "NodeMapping",
                id="nm_item",
                domainClass=item_c,
                containment=r_items,
            )
            nm.labels.append(
                reg.create("graphical", "LabelMapping", id="lbl_item", attribute=a_name)
            )
            gf.mappings.append(nm)
            cn = reg.create("graphical", "CreateNode", id="cn_item", mapping=nm)
            cn.initializations.append(
                reg.create(
                    "graphical",
                    "InitializationBinding",
                    id="init_item",
                    feature=a_name,
                    sourceKind=InSrc.INPUT,
                    inputBinding=reg.create(
                        "graphical", "InputBinding", id="ib_item", domain=g_dom
                    ),
                )
            )
            gf.tools.append(cn)
            m_g.graphicalFragments.append(gf)
            lfam.modules.append(m_g)
            lfam.activations.append(
                reg.create(
                    "family",
                    "ModuleActivation",
                    id="act_g",
                    module=m_g,
                    condition=eb.feat("GItem"),
                )
            )

            # Textual Item module
            tf_i = reg.create("textual", "GrammarFragment", id="tf_i", name="tf_i")
            t_id_i = reg.create(
                "textual",
                "TerminalDefinition",
                id="tid_i",
                name="ID",
                pattern=PREDEFINED_TERMINALS["ID"]["pattern"],
                isPredefined=True,
            )
            t_str_i = reg.create(
                "textual",
                "TerminalDefinition",
                id="tstr_i",
                name="STRING",
                pattern=PREDEFINED_TERMINALS["STRING"]["pattern"],
                isPredefined=True,
            )
            tf_i.terminals.extend([t_id_i, t_str_i])
            p_item = reg.create(
                "textual",
                "Production",
                id="pr_item",
                name="Item",
                semanticType=item_c,
                isEntryCandidate=True,
            )
            aa_item = reg.create(
                "textual", "AttributeAssignment", id="aa_item", feature=a_name
            )
            aa_item.terminals.extend(
                [t_id_i, t_str_i] if g_dom == LexDom.STRING else [t_id_i]
            )
            seq_i = reg.create("textual", "Sequence", id="seq_i")
            seq_i.elements.extend(
                [reg.create("textual", "Keyword", id="kw_item", text="item"), aa_item]
            )
            p_item.body = seq_i
            tf_i.productions.append(p_item)
            itg_i = reg.create("integration", "IntegrationFragment", id="itg_i")
            AttKind = reg.cls("integration", "AttachmentKind")
            itg_i.attachments.append(
                reg.create(
                    "integration",
                    "Attachment",
                    id="att_i",
                    kind=AttKind.OWNER,
                    entryProduction=p_item,
                    ownerType=root_c,
                    containment=r_items,
                )
            )
            m_ti = reg.create("family", "LanguageModule", id="m_ti", name="m_ti")
            m_ti.textualFragments.append(tf_i)
            m_ti.integrationFragments.append(itg_i)
            lfam.modules.append(m_ti)
            lfam.activations.append(
                reg.create(
                    "family",
                    "ModuleActivation",
                    id="act_ti",
                    module=m_ti,
                    condition=eb.feat("TItem"),
                )
            )

            # Textual Link module
            tf_l = reg.create("textual", "GrammarFragment", id="tf_l", name="tf_l")
            t_id_l = reg.create(
                "textual",
                "TerminalDefinition",
                id="tid_l",
                name="ID",
                pattern=PREDEFINED_TERMINALS["ID"]["pattern"],
                isPredefined=True,
            )
            t_str_l = reg.create(
                "textual",
                "TerminalDefinition",
                id="tstr_l",
                name="STRING",
                pattern=PREDEFINED_TERMINALS["STRING"]["pattern"],
                isPredefined=True,
            )
            tf_l.terminals.extend([t_id_l, t_str_l])
            p_link = reg.create(
                "textual",
                "Production",
                id="pr_link",
                name="Link",
                semanticType=link_c,
                isEntryCandidate=True,
            )
            rs_src = reg.create(
                "textual",
                "ReferenceSite",
                id="rs_src",
                feature=r_src,
                targetType=item_c,
                terminal=t_str_l if ("Quoted" in f_names) else t_id_l,
            )
            rs_tgt = reg.create(
                "textual",
                "ReferenceSite",
                id="rs_tgt",
                feature=r_tgt,
                targetType=item_c,
                terminal=t_id_l,
            )
            seq_l = reg.create("textual", "Sequence", id="seq_l")
            seq_l.elements.extend(
                [
                    reg.create("textual", "Keyword", id="kw_link", text="link"),
                    rs_src,
                    rs_tgt,
                ]
            )
            p_link.body = seq_l
            tf_l.productions.append(p_link)
            itg_l = reg.create("integration", "IntegrationFragment", id="itg_l")
            itg_l.attachments.append(
                reg.create(
                    "integration",
                    "Attachment",
                    id="att_l",
                    kind=AttKind.OWNER,
                    entryProduction=p_link,
                    ownerType=root_c,
                    containment=r_links,
                )
            )
            itg_l.scopes.extend(
                [
                    reg.create(
                        "integration",
                        "ScopeBinding",
                        id="sb_src",
                        site=rs_src,
                        scopeExpr=reg.create("constraints", "GlobalSelector"),
                        namingAttribute=a_name,
                    ),
                    reg.create(
                        "integration",
                        "ScopeBinding",
                        id="sb_tgt",
                        site=rs_tgt,
                        scopeExpr=reg.create("constraints", "GlobalSelector"),
                        namingAttribute=a_name,
                    ),
                ]
            )
            m_tl = reg.create("family", "LanguageModule", id="m_tl", name="m_tl")
            m_tl.textualFragments.append(tf_l)
            m_tl.integrationFragments.append(itg_l)
            m_tl.intentions.append(
                reg.create(
                    "constraints",
                    "ConstructionRequirement",
                    id="creq_link",
                    domainClass=link_c,
                )
            )
            lfam.modules.append(m_tl)
            lfam.activations.append(
                reg.create(
                    "family",
                    "ModuleActivation",
                    id="act_tl",
                    module=m_tl,
                    condition=eb.feat("TLink"),
                )
            )

            val = lift_family(reg, lfam)
            cap, _ = derive_guarded_capabilities(reg, val)
            cmod = derive_obligations(reg, val, cap)
            reg_map = {r.outcome.name: r.condition for r in cmod.outcomeRegions}

            _, cfgs = enumerate_uvl_configurations(uvl)
            for c in cfgs:
                fcfg = make_feature_configuration(reg, fm, c)
                d_dir, _ = derive_product_direct(reg, lfam, fcfg)
                d_spec, _ = specialize_lifted(reg, val, fcfg)
                analyze_product_ecore(reg, None, d_dir)
                assert _deep_derived_signature(d_dir) == _deep_derived_signature(d_spec)
                sym_outs = [o for o, cond in reg_map.items() if eval_bexpr(cond, c)]
                assert sym_outs == [d_dir.outcome.name], (
                    f"seed={seed_idx} cfg={c}: sym={sym_outs} vs exh={d_dir.outcome.name}"
                )
