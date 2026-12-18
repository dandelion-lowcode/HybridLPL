"""V11 Ecore audit tests: requireSite, existential site obligations, ownership/typing, solver unknown, and generic Ecore isomorphism."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any
from unittest.mock import patch

import z3
from pyecore.ecore import EAttribute, EClass, EInt, EPackage, EReference, EString
from pyecore.resources import URI

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import (
    derive_obligations,
    evaluate_compat_outcome,
    export_uvl_constraints,
    solve_compatibility,
)
from authoring.hlpl_parser import load_hlpl_family
from authoring.langium_importer import PREDEFINED_TERMINALS
from authoring.uvl_importer import (
    ExpressionBuilder,
    enumerate_uvl_configurations,
    import_uvl_to_ecore,
)
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family, specialize_lifted
from fixtures.paths import family_dir
from fixtures.signatures import _generic_ecore_signature
from models.ecore_registry import MetamodelRegistry


def test_v11_require_site_symbolic_and_product_agreement() -> None:
    """1.1: requireSite=True/False with 0, 1 optional, 2 optional sites & optional requirement."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for declared_sites in (0, 1, 2):
            uvl = tmp / f"rs_{declared_sites}.uvl"
            uvl.write_text(
                "features\n  Root\n    optional\n      Req\n      ReqSite\n      SiteA\n      SiteB\n",
                encoding="utf-8",
            )
            reg = MetamodelRegistry()
            pool = reg.create("variability", "ExpressionPool", id="pool")
            fm, feat_map, _ = import_uvl_to_ecore(reg, uvl, pool)
            eb = ExpressionBuilder(reg, pool, feat_map)

            pkg = EPackage(
                f"rsdom{declared_sites}",
                nsURI=f"http://example.org/rsdom{declared_sites}",
                nsPrefix=f"rsdom{declared_sites}",
            )
            root_c = EClass("Root")
            tgt_c = EClass("Target")
            a_name = EAttribute("name", EString, lower=1)
            tgt_c.eStructuralFeatures.append(a_name)
            r_tgts = EReference("targets", tgt_c, containment=True, lower=0, upper=-1)
            holder_c = EClass("Holder")
            r_ref = EReference("ref", tgt_c, containment=False, lower=0, upper=1)
            holder_c.eStructuralFeatures.append(r_ref)
            r_holders = EReference(
                "holders", holder_c, containment=True, lower=0, upper=-1
            )
            root_c.eStructuralFeatures.extend([r_tgts, r_holders])
            pkg.eClassifiers.extend([root_c, tgt_c, holder_c])
            reg.register_package(pkg)
            res = reg.rs.create_resource(URI(str(tmp / f"rs_{declared_sites}.ecore")))
            res.append(pkg)
            res.save()

            lfam = reg.create(
                "family",
                "LanguageFamily",
                id="fam",
                name="fam",
                featureModel=fm,
                expressionPool=pool,
            )
            m_base = reg.create("family", "LanguageModule", id="m_base", name="m_base")
            cc = reg.create("family", "ClassifierContribution", id="cc")
            cc.classifiers.extend([root_c, tgt_c, holder_c])
            m_base.abstractContributions.append(cc)
            m_base.constraints.append(
                reg.create(
                    "constraints",
                    "UniqueNameConstraint",
                    id="unq",
                    attribute=a_name,
                    context=reg.create("constraints", "GlobalSelector"),
                )
            )
            m_base.constraints.append(
                reg.create(
                    "constraints",
                    "LexicalDomainConstraint",
                    id="lex_id",
                    attribute=a_name,
                    domain=reg.cls("constraints", "LexicalDomain").ID,
                )
            )
            lfam.baseModule = m_base
            lfam.modules.append(m_base)
            lfam.activations.append(
                reg.create(
                    "family",
                    "ModuleActivation",
                    id="act_base",
                    module=m_base,
                    condition=eb.const(True),
                )
            )
            for mid, req_s, cond in [
                ("areq_t", True, eb.and_([eb.feat("Req"), eb.feat("ReqSite")])),
                (
                    "areq_f",
                    False,
                    eb.and_([eb.feat("Req"), eb.not_(eb.feat("ReqSite"))]),
                ),
            ]:
                ma = reg.create(
                    "family", "LanguageModule", id=f"m_{mid}", name=f"m_{mid}"
                )
                ma.intentions.append(
                    reg.create(
                        "constraints",
                        "AddressabilityRequirement",
                        id=mid,
                        reference=r_ref,
                        requireSite=req_s,
                    )
                )
                lfam.modules.append(ma)
                lfam.activations.append(
                    reg.create(
                        "family",
                        "ModuleActivation",
                        id=f"act_{mid}",
                        module=ma,
                        condition=cond,
                    )
                )

            AttKind = reg.cls("integration", "AttachmentKind")
            if declared_sites >= 1:
                for idx, feat in enumerate(
                    ("SiteA", "SiteB")[:declared_sites], start=1
                ):
                    ms = reg.create(
                        "family", "LanguageModule", id=f"m_{feat}", name=f"m_{feat}"
                    )
                    tf = reg.create(
                        "textual", "GrammarFragment", id=f"tf_{feat}", name=f"tf_{feat}"
                    )
                    tid = reg.create(
                        "textual",
                        "TerminalDefinition",
                        id=f"tid_{feat}",
                        name="ID",
                        pattern=PREDEFINED_TERMINALS["ID"]["pattern"],
                        isPredefined=True,
                    )
                    tf.terminals.append(tid)
                    pr = reg.create(
                        "textual",
                        "Production",
                        id=f"pr_{feat}",
                        name=f"Holder_{idx}",
                        semanticType=holder_c,
                        isEntryCandidate=True,
                    )
                    rs = reg.create(
                        "textual",
                        "ReferenceSite",
                        id=f"site_{feat}",
                        feature=r_ref,
                        targetType=tgt_c,
                        terminal=tid,
                    )
                    pr.body = rs
                    tf.productions.append(pr)
                    itg = reg.create(
                        "integration", "IntegrationFragment", id=f"itg_{feat}"
                    )
                    itg.attachments.append(
                        reg.create(
                            "integration",
                            "Attachment",
                            id=f"att_{feat}",
                            kind=AttKind.OWNER,
                            entryProduction=pr,
                            ownerType=root_c,
                            containment=r_holders,
                        )
                    )
                    itg.scopes.append(
                        reg.create(
                            "integration",
                            "ScopeBinding",
                            id=f"sb_{feat}",
                            site=rs,
                            scopeExpr=reg.create("constraints", "GlobalSelector"),
                            namingAttribute=a_name,
                        )
                    )
                    ms.textualFragments.append(tf)
                    ms.integrationFragments.append(itg)
                    lfam.modules.append(ms)
                    lfam.activations.append(
                        reg.create(
                            "family",
                            "ModuleActivation",
                            id=f"act_{feat}",
                            module=ms,
                            condition=eb.feat(feat),
                        )
                    )

            val = lift_family(reg, lfam)
            cap, _ = derive_guarded_capabilities(reg, val)
            cmod = derive_obligations(reg, val, cap)
            _, cfgs = enumerate_uvl_configurations(uvl)
            for c in cfgs:
                fcfg = make_feature_configuration(reg, fm, c)
                dlang, _ = derive_product_direct(reg, lfam, fcfg)
                rep = analyze_product_ecore(reg, None, dlang)
                sym_out = evaluate_compat_outcome(cmod, c)
                assert sym_out == dlang.outcome.name, (
                    f"sites={declared_sites} cfg={c}: sym={sym_out} vs exh={dlang.outcome.name}"
                )
                has_active_site = (declared_sites >= 1 and c["SiteA"]) or (
                    declared_sites == 2 and c["SiteB"]
                )
                expected = (
                    "INCOMPATIBLE"
                    if (c["Req"] and c["ReqSite"] and not has_active_site)
                    else "COMPATIBLE"
                )
                assert dlang.outcome.name == expected, f"{c}: {rep}"


def test_v11_existential_some_vs_every_site_obligations() -> None:
    """1.2: Two active sites for same EReference, one globally unique & one not; SOME passes, EVERY fails."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        uvl = tmp / "some_every.uvl"
        uvl.write_text(
            "features\n  Root\n    optional\n      UseA\n      UseB\n      EveryMode\n      ReqSite\n",
            encoding="utf-8",
        )
        reg = MetamodelRegistry()
        pool = reg.create("variability", "ExpressionPool", id="pool")
        fm, feat_map, _ = import_uvl_to_ecore(reg, uvl, pool)
        eb = ExpressionBuilder(reg, pool, feat_map)

        pkg = EPackage("sedom", nsURI="http://example.org/sedom", nsPrefix="sedom")
        root_c = EClass("Root")
        tgt_c = EClass("Target")
        a_uniq = EAttribute("name", EString, lower=1)
        a_nonuniq = EAttribute("alias", EString, lower=1)
        tgt_c.eStructuralFeatures.extend([a_uniq, a_nonuniq])
        r_tgts = EReference("targets", tgt_c, containment=True, lower=0, upper=-1)
        holder_c = EClass("Holder")
        r_ref = EReference("ref", tgt_c, containment=False, lower=0, upper=1)
        holder_c.eStructuralFeatures.append(r_ref)
        r_holders = EReference("holders", holder_c, containment=True, lower=0, upper=-1)
        root_c.eStructuralFeatures.extend([r_tgts, r_holders])
        pkg.eClassifiers.extend([root_c, tgt_c, holder_c])
        reg.register_package(pkg)
        res = reg.rs.create_resource(URI(str(tmp / "se.ecore")))
        res.append(pkg)
        res.save()

        lfam = reg.create(
            "family",
            "LanguageFamily",
            id="se_fam",
            name="se_fam",
            featureModel=fm,
            expressionPool=pool,
        )
        m_base = reg.create("family", "LanguageModule", id="m_base", name="m_base")
        cc = reg.create("family", "ClassifierContribution", id="cc")
        cc.classifiers.extend([root_c, tgt_c, holder_c])
        m_base.abstractContributions.append(cc)
        m_base.constraints.append(
            reg.create(
                "constraints",
                "UniqueNameConstraint",
                id="unq_name",
                attribute=a_uniq,
                context=reg.create("constraints", "GlobalSelector"),
            )
        )
        LexDom = reg.cls("constraints", "LexicalDomain")
        m_base.constraints.extend(
            [
                reg.create(
                    "constraints",
                    "LexicalDomainConstraint",
                    id="lex_uniq",
                    attribute=a_uniq,
                    domain=LexDom.ID,
                ),
                reg.create(
                    "constraints",
                    "LexicalDomainConstraint",
                    id="lex_nonuniq",
                    attribute=a_nonuniq,
                    domain=LexDom.ID,
                ),
            ]
        )
        lfam.baseModule = m_base
        lfam.modules.append(m_base)
        lfam.activations.append(
            reg.create(
                "family",
                "ModuleActivation",
                id="act_base",
                module=m_base,
                condition=eb.const(True),
            )
        )
        AddrMode = reg.cls("constraints", "AddressabilityMode")
        for mid, mode_val, req_s, cond in [
            (
                "ar_every_req",
                AddrMode.EVERY_ACTIVE_SITE,
                True,
                eb.and_([eb.feat("EveryMode"), eb.feat("ReqSite")]),
            ),
            (
                "ar_every_noreq",
                AddrMode.EVERY_ACTIVE_SITE,
                False,
                eb.and_([eb.feat("EveryMode"), eb.not_(eb.feat("ReqSite"))]),
            ),
            (
                "ar_some_req",
                AddrMode.SOME_ACTIVE_SITE_ALL_TARGETS,
                True,
                eb.and_([eb.not_(eb.feat("EveryMode")), eb.feat("ReqSite")]),
            ),
            (
                "ar_some_noreq",
                AddrMode.SOME_ACTIVE_SITE_ALL_TARGETS,
                False,
                eb.and_([eb.not_(eb.feat("EveryMode")), eb.not_(eb.feat("ReqSite"))]),
            ),
        ]:
            ma = reg.create("family", "LanguageModule", id=f"m_{mid}", name=f"m_{mid}")
            ma.intentions.append(
                reg.create(
                    "constraints",
                    "AddressabilityRequirement",
                    id=mid,
                    reference=r_ref,
                    mode=mode_val,
                    requireSite=req_s,
                )
            )
            lfam.modules.append(ma)
            lfam.activations.append(
                reg.create(
                    "family",
                    "ModuleActivation",
                    id=f"act_{mid}",
                    module=ma,
                    condition=cond,
                )
            )

        AttKind = reg.cls("integration", "AttachmentKind")
        for feat, nattr in [("UseA", a_uniq), ("UseB", a_nonuniq)]:
            ms = reg.create(
                "family", "LanguageModule", id=f"m_{feat}", name=f"m_{feat}"
            )
            tf = reg.create(
                "textual", "GrammarFragment", id=f"tf_{feat}", name=f"tf_{feat}"
            )
            tid = reg.create(
                "textual",
                "TerminalDefinition",
                id=f"tid_{feat}",
                name="ID",
                pattern=PREDEFINED_TERMINALS["ID"]["pattern"],
                isPredefined=True,
            )
            tf.terminals.append(tid)
            pr = reg.create(
                "textual",
                "Production",
                id=f"pr_{feat}",
                name=f"Prod_{feat}",
                semanticType=holder_c,
                isEntryCandidate=True,
            )
            rs = reg.create(
                "textual",
                "ReferenceSite",
                id=f"site_{feat}",
                feature=r_ref,
                targetType=tgt_c,
                terminal=tid,
            )
            pr.body = rs
            tf.productions.append(pr)
            itg = reg.create("integration", "IntegrationFragment", id=f"itg_{feat}")
            itg.attachments.append(
                reg.create(
                    "integration",
                    "Attachment",
                    id=f"att_{feat}",
                    kind=AttKind.OWNER,
                    entryProduction=pr,
                    ownerType=root_c,
                    containment=r_holders,
                )
            )
            itg.scopes.append(
                reg.create(
                    "integration",
                    "ScopeBinding",
                    id=f"sb_{feat}",
                    site=rs,
                    scopeExpr=reg.create("constraints", "GlobalSelector"),
                    namingAttribute=nattr,
                )
            )
            ms.textualFragments.append(tf)
            ms.integrationFragments.append(itg)
            lfam.modules.append(ms)
            lfam.activations.append(
                reg.create(
                    "family",
                    "ModuleActivation",
                    id=f"act_{feat}",
                    module=ms,
                    condition=eb.feat(feat),
                )
            )

        val = lift_family(reg, lfam)
        cap, _ = derive_guarded_capabilities(reg, val)
        cmod = derive_obligations(reg, val, cap)
        _, cfgs = enumerate_uvl_configurations(uvl)
        for c in cfgs:
            fcfg = make_feature_configuration(reg, fm, c)
            dlang, _ = derive_product_direct(reg, lfam, fcfg)
            rep = analyze_product_ecore(reg, None, dlang)
            sym_out = evaluate_compat_outcome(cmod, c)
            assert sym_out == dlang.outcome.name, (
                f"{c}: sym={sym_out} vs exh={dlang.outcome.name}"
            )
            if c["UseA"] and c["UseB"]:
                expected = "INCOMPATIBLE" if c["EveryMode"] else "COMPATIBLE"
                assert dlang.outcome.name == expected, f"{c}: {rep}"


def test_v11_ownership_typing_and_negative_mutations() -> None:
    """1.3: Positive baseline + single-field negative ownership/typing/totality mutations."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        uvl = tmp / "own.uvl"
        uvl.write_text("features\n  Root\n", encoding="utf-8")

        def _build(
            mutate: str | None,
        ) -> tuple[MetamodelRegistry, Any, dict[str, bool]]:
            reg = MetamodelRegistry()
            pool = reg.create("variability", "ExpressionPool", id="pool")
            fm, feat_map, _ = import_uvl_to_ecore(reg, uvl, pool)
            eb = ExpressionBuilder(reg, pool, feat_map)

            pkg = EPackage(
                "owndom", nsURI="http://example.org/owndom", nsPrefix="owndom"
            )
            root_c = EClass("Root")
            a_c = EClass("NodeA")
            a_name = EAttribute(
                "name", EString, lower=0 if mutate == "non_total_scope" else 1
            )
            a_num = EAttribute("count", EInt, lower=0)
            a_c.eStructuralFeatures.extend([a_name, a_num])
            b_c = EClass("NodeB")
            b_other = EAttribute("other", EString, lower=1)
            b_ref = EReference("toA", a_c, containment=False, lower=0, upper=1)
            b_c.eStructuralFeatures.extend([b_other, b_ref])
            r_as = EReference("as", a_c, containment=True, lower=0, upper=-1)
            r_bs = EReference("bs", b_c, containment=True, lower=0, upper=-1)
            root_c.eStructuralFeatures.extend([r_as, r_bs])
            pkg.eClassifiers.extend([root_c, a_c, b_c])
            reg.register_package(pkg)

            lfam = reg.create(
                "family",
                "LanguageFamily",
                id="own_fam",
                name="own_fam",
                featureModel=fm,
                expressionPool=pool,
            )
            m = reg.create("family", "LanguageModule", id="m", name="m")
            cc = reg.create("family", "ClassifierContribution", id="cc")
            cc.classifiers.extend([root_c, a_c, b_c])
            m.abstractContributions.append(cc)
            m.constraints.append(
                reg.create(
                    "constraints",
                    "UniqueNameConstraint",
                    id="unq",
                    attribute=a_name,
                    context=reg.create("constraints", "GlobalSelector"),
                )
            )
            gf = reg.create("graphical", "GraphicalFragment", id="gf", name="gf")
            nm_a = reg.create(
                "graphical", "NodeMapping", id="nm_a", domainClass=a_c, containment=r_as
            )
            nm_a.labels.append(
                reg.create(
                    "graphical",
                    "LabelMapping",
                    id="lbl_a",
                    attribute=b_other if mutate == "bad_label_owner" else a_name,
                )
            )
            gf.mappings.append(nm_a)
            InSrc = reg.cls("graphical", "InputSourceKind")
            LexDom = reg.cls("constraints", "LexicalDomain")
            cn_a = reg.create("graphical", "CreateNode", id="cn_a", mapping=nm_a)
            cn_a.initializations.append(
                reg.create(
                    "graphical",
                    "InitializationBinding",
                    id="ini_a",
                    feature=b_other if mutate == "bad_init_owner" else a_name,
                    sourceKind=InSrc.INPUT,
                    inputBinding=reg.create(
                        "graphical", "InputBinding", id="ib_a", domain=LexDom.STRING
                    ),  # the input reads the attribute's (unrestricted) domain
                )
            )
            gf.tools.append(cn_a)
            m.graphicalFragments.append(gf)

            tf = reg.create("textual", "GrammarFragment", id="tf", name="tf")
            tid = reg.create(
                "textual",
                "TerminalDefinition",
                id="tid",
                name="ID",
                pattern=PREDEFINED_TERMINALS["ID"]["pattern"],
                isPredefined=True,
            )
            tf.terminals.append(tid)
            pr_b = reg.create(
                "textual",
                "Production",
                id="pr_b",
                name="NodeB",
                semanticType=b_c,
                isEntryCandidate=True,
            )
            aa = reg.create(
                "textual",
                "AttributeAssignment",
                id="aa_b",
                feature=a_name if mutate == "bad_assign_owner" else b_other,
            )
            aa.terminals.append(tid)
            rs = reg.create(
                "textual",
                "ReferenceSite",
                id="rs_b",
                feature=b_ref,
                targetType=a_c,
                terminal=tid,
            )
            seq = reg.create("textual", "Sequence", id="seq_b")
            seq.elements.extend([aa, rs])
            pr_b.body = seq
            tf.productions.append(pr_b)
            m.textualFragments.append(tf)

            AttKind = reg.cls("integration", "AttachmentKind")
            itg = reg.create("integration", "IntegrationFragment", id="itg")
            itg.attachments.append(
                reg.create(
                    "integration",
                    "Attachment",
                    id="att_b",
                    kind=AttKind.OWNER,
                    entryProduction=pr_b,
                    ownerType=root_c,
                    containment=r_bs,
                )
            )
            n_attr = a_name
            if mutate == "bad_scope_owner":
                n_attr = b_other
            elif mutate == "bad_scope_type":
                n_attr = a_num
            itg.scopes.append(
                reg.create(
                    "integration",
                    "ScopeBinding",
                    id="sb_b",
                    site=rs,
                    scopeExpr=reg.create("constraints", "GlobalSelector"),
                    namingAttribute=n_attr,
                )
            )
            m.integrationFragments.append(itg)
            lfam.baseModule = m
            lfam.modules.append(m)
            lfam.activations.append(
                reg.create(
                    "family",
                    "ModuleActivation",
                    id="act",
                    module=m,
                    condition=eb.const(True),
                )
            )
            return reg, lfam, {"Root": True}

        # Positive baseline
        reg, lfam, cfg = _build(None)
        val = lift_family(reg, lfam)
        cap, _ = derive_guarded_capabilities(reg, val)
        cmod = derive_obligations(reg, val, cap)
        fcfg = make_feature_configuration(reg, lfam.featureModel, cfg)
        dlang, _ = derive_product_direct(reg, lfam, fcfg)
        analyze_product_ecore(reg, None, dlang)
        assert dlang.outcome.name == "COMPATIBLE"
        assert evaluate_compat_outcome(cmod, cfg) == "COMPATIBLE"

        for mut in (
            "bad_label_owner",
            "bad_init_owner",
            "bad_assign_owner",
            "bad_scope_owner",
        ):
            reg_m, lfam_m, cfg_m = _build(mut)
            val_m = lift_family(reg_m, lfam_m)
            cap_m, _ = derive_guarded_capabilities(reg_m, val_m)
            cmod_m = derive_obligations(reg_m, val_m, cap_m)
            fcfg_m = make_feature_configuration(reg_m, lfam_m.featureModel, cfg_m)
            dlang_m, _ = derive_product_direct(reg_m, lfam_m, fcfg_m)
            analyze_product_ecore(reg_m, None, dlang_m)
            assert dlang_m.outcome.name == "INCOMPATIBLE", mut
            assert evaluate_compat_outcome(cmod_m, cfg_m) == "INCOMPATIBLE", mut

        # A non-total or integer naming attribute is an addressability matter, not a structural
        # defect (Lean `TypedBinding` only requires an attribute of the target class): without an
        # AddressabilityRequirement no obligation concerns it (both analyzers agree).
        for mut in ("non_total_scope", "bad_scope_type"):
            reg_m, lfam_m, cfg_m = _build(mut)
            val_m = lift_family(reg_m, lfam_m)
            cap_m, _ = derive_guarded_capabilities(reg_m, val_m)
            cmod_m = derive_obligations(reg_m, val_m, cap_m)
            fcfg_m = make_feature_configuration(reg_m, lfam_m.featureModel, cfg_m)
            dlang_m, _ = derive_product_direct(reg_m, lfam_m, fcfg_m)
            analyze_product_ecore(reg_m, None, dlang_m)
            assert dlang_m.outcome.name == "COMPATIBLE", mut
            assert evaluate_compat_outcome(cmod_m, cfg_m) == "COMPATIBLE", mut


def test_v11_solver_unknown_explicitly_handled() -> None:
    """1.4: Solver z3.unknown is recorded explicitly and never silently treated as unsat/compatible."""
    hlpl_path = (
        family_dir("statemachine")
        / "family.hlpl"
    )
    reg, lfam, parsed = load_hlpl_family(hlpl_path)
    fm_z3 = parsed["fm_z3"]
    val = lift_family(reg, lfam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)

    with patch.object(z3.Solver, "check", return_value=z3.unknown):
        info = solve_compatibility(cmod, fm_z3)
        assert all(oreg.solverStatus == "UNKNOWN" for oreg in cmod.outcomeRegions)
        assert all(not sat for sat in info["sat"].values())
        try:
            export_uvl_constraints(
                reg, cmod, fm_z3, info, Path(lfam.featureModel.uvlPath)
            )
            raise AssertionError("Expected RuntimeError when Z3 returns unknown")
        except RuntimeError as exc:
            assert "unknown" in str(exc).lower()


def test_v11_generic_ecore_isomorphism_all_272_configs_and_mutations() -> None:
    """1.5: Generic recursive Ecore isomorphism comparator across all 272 configs + negative mutations."""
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
            assert _generic_ecore_signature(d1) == _generic_ecore_signature(d2)
            assert d1.outcome.name == d2.outcome.name
    assert total == 272

    # Negative mutations on state-machine product
    reg_s, lfam_s, _ = load_hlpl_family(
        family_dir("statemachine") / "family.hlpl"
    )
    fcfg_s = make_feature_configuration(
        reg_s,
        lfam_s.featureModel,
        {
            "StateMachine": True,
            "GraphicalStates": True,
            "TextualStates": False,
            "GraphicalTransitions": False,
            "TextualTransitions": True,
            "IdentifierNames": True,
            "QuotedReferences": False,
        },
    )
    d_base, _ = derive_product_direct(reg_s, lfam_s, fcfg_s)
    sig_base = _generic_ecore_signature(d_base)

    # 1. Mutate lexical domain on tool
    d_mut, _ = derive_product_direct(reg_s, lfam_s, fcfg_s)
    d_mut.graphicalFragments[0].tools[0].initializations[
        0
    ].inputBinding.domain = reg_s.cls("constraints", "LexicalDomain").INT  # STRING since step 3
    assert _generic_ecore_signature(d_mut) != sig_base

    # 2. Mutate ReferenceSite terminal
    d_mut2, _ = derive_product_direct(reg_s, lfam_s, fcfg_s)
    str_td = next(t for t in d_mut2.grammarFragments[0].terminals if t.name == "STRING")
    d_mut2.grammarFragments[0].productions[0].body.elements[1].terminal = str_td
    assert _generic_ecore_signature(d_mut2) != sig_base

    # 3. Mutate ScopeBinding namingAttribute
    d_mut3, _ = derive_product_direct(reg_s, lfam_s, fcfg_s)
    d_mut3.integrationFragments[0].scopes[0].namingAttribute = None
    assert _generic_ecore_signature(d_mut3) != sig_base

    # 4. Mutate intention requireSite
    d_mut4, _ = derive_product_direct(reg_s, lfam_s, fcfg_s)
    addr_int = next(
        it for it in d_mut4.intentions if it.eClass.name == "AddressabilityRequirement"
    )
    addr_int.requireSite = not addr_int.requireSite
    assert _generic_ecore_signature(d_mut4) != sig_base

    # 5. Mutate EReference multiplicity
    d_mut5, _ = derive_product_direct(reg_s, lfam_s, fcfg_s)
    st_cls = next(c for c in d_mut5.productPackage.eClassifiers if c.name == "State")
    st_cls.eStructuralFeatures[0].lowerBound = 2
    assert _generic_ecore_signature(d_mut5) != sig_base
