"""Exact target-wise addressability with presence invariants (the paper's example).

Targets have two optional identifier-valued key attributes ``a`` and ``b``; site A names targets by
``a`` and site B by ``b`` (global scopes, ``ID`` terminals). With the presence invariant
``present(a) | present(b)`` every target resolves at some site (Lean `TwGuaranteed` through the
invariant), although neither site alone addresses every admissible target; without the invariant a
target storing neither attribute is a counterexample (`targetWise_counterexample`). Every configuration
is analyzed per product and symbolically, and both must agree.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from pyecore.ecore import EAttribute, EClass, EPackage, EReference, EString
from pyecore.resources import URI

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import derive_obligations, evaluate_compat_outcome
from authoring.langium_importer import PREDEFINED_TERMINALS
from authoring.uvl_importer import ExpressionBuilder, enumerate_uvl_configurations, import_uvl_to_ecore
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from models.ecore_registry import MetamodelRegistry


def test_target_wise_with_invariant_is_exact() -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        uvl = tmp / "tw_inv.uvl"
        uvl.write_text("features\n  Root\n    optional\n      UseA\n      UseB\n      Inv\n", encoding="utf-8")
        reg = MetamodelRegistry()
        pool = reg.create("variability", "ExpressionPool", id="pool")
        fm, feat_map, _ = import_uvl_to_ecore(reg, uvl, pool)
        eb = ExpressionBuilder(reg, pool, feat_map)

        pkg = EPackage("twinv", nsURI="http://example.org/twinv", nsPrefix="twinv")
        root_c, tgt_c, holder_c = EClass("Root"), EClass("Target"), EClass("Holder")
        a_attr, b_attr = EAttribute("a", EString, lower=0), EAttribute("b", EString, lower=0)
        tgt_c.eStructuralFeatures.extend([a_attr, b_attr])
        r_ref = EReference("ref", tgt_c, containment=False, lower=0, upper=1)
        holder_c.eStructuralFeatures.append(r_ref)
        r_holders = EReference("holders", holder_c, containment=True, lower=0, upper=-1)
        root_c.eStructuralFeatures.extend([EReference("targets", tgt_c, containment=True, lower=0, upper=-1), r_holders])
        pkg.eClassifiers.extend([root_c, tgt_c, holder_c])
        reg.register_package(pkg)
        res = reg.rs.create_resource(URI(str(tmp / "twinv.ecore")))
        res.append(pkg)
        res.save()

        lfam = reg.create("family", "LanguageFamily", id="twinv", name="twinv", featureModel=fm,
                          expressionPool=pool)  # fmt: skip
        m_base = reg.create("family", "LanguageModule", id="m_base", name="m_base")
        cc = reg.create("family", "ClassifierContribution", id="cc")
        cc.classifiers.extend([root_c, tgt_c, holder_c])
        m_base.abstractContributions.append(cc)
        LexDom = reg.cls("constraints", "LexicalDomain")
        for attr in (a_attr, b_attr):
            m_base.constraints.extend([
                reg.create("constraints", "UniqueNameConstraint", id=f"unq_{attr.name}", attribute=attr,
                           context=reg.create("constraints", "GlobalSelector")),
                reg.create("constraints", "LexicalDomainConstraint", id=f"lex_{attr.name}", attribute=attr,
                           domain=LexDom.ID),
            ])  # fmt: skip
        AddrMode = reg.cls("constraints", "AddressabilityMode")
        m_base.intentions.append(reg.create("constraints", "AddressabilityRequirement", id="ar_tw", reference=r_ref,
                                            mode=AddrMode.EVERY_TARGET_SOME_SITE, requireSite=False))  # fmt: skip
        lfam.baseModule = m_base
        lfam.modules.append(m_base)
        lfam.activations.append(reg.create("family", "ModuleActivation", id="act_base", module=m_base,
                                           condition=eb.const(True)))  # fmt: skip

        m_inv = reg.create("family", "LanguageModule", id="m_inv", name="m_inv")
        m_inv.constraints.append(reg.create("constraints", "PresenceConstraint", id="pres_ab", owner=tgt_c,
                                            attributes=[a_attr, b_attr]))  # fmt: skip
        lfam.modules.append(m_inv)
        lfam.activations.append(reg.create("family", "ModuleActivation", id="act_inv", module=m_inv,
                                           condition=eb.feat("Inv")))  # fmt: skip

        AttKind = reg.cls("integration", "AttachmentKind")
        for feat, nattr in [("UseA", a_attr), ("UseB", b_attr)]:
            ms = reg.create("family", "LanguageModule", id=f"m_{feat}", name=f"m_{feat}")
            tf = reg.create("textual", "GrammarFragment", id=f"tf_{feat}", name=f"tf_{feat}")
            tid = reg.create("textual", "TerminalDefinition", id=f"tid_{feat}", name="ID",
                             pattern=PREDEFINED_TERMINALS["ID"]["pattern"], isPredefined=True)  # fmt: skip
            tf.terminals.append(tid)
            pr = reg.create("textual", "Production", id=f"pr_{feat}", name=f"Prod_{feat}", semanticType=holder_c,
                            isEntryCandidate=True)  # fmt: skip
            rs = reg.create("textual", "ReferenceSite", id=f"site_{feat}", feature=r_ref, targetType=tgt_c,
                            terminal=tid)  # fmt: skip
            pr.body = rs
            tf.productions.append(pr)
            itg = reg.create("integration", "IntegrationFragment", id=f"itg_{feat}")
            itg.attachments.append(reg.create("integration", "Attachment", id=f"att_{feat}", kind=AttKind.OWNER,
                                              entryProduction=pr, ownerType=root_c, containment=r_holders))  # fmt: skip
            itg.scopes.append(reg.create("integration", "ScopeBinding", id=f"sb_{feat}", site=rs,
                                         scopeExpr=reg.create("constraints", "GlobalSelector"), namingAttribute=nattr))  # fmt: skip
            ms.textualFragments.append(tf)
            ms.integrationFragments.append(itg)
            lfam.modules.append(ms)
            lfam.activations.append(reg.create("family", "ModuleActivation", id=f"act_{feat}", module=ms,
                                               condition=eb.feat(feat)))  # fmt: skip

        val = lift_family(reg, lfam)
        cap, _ = derive_guarded_capabilities(reg, val)
        cmod = derive_obligations(reg, val, cap)
        _, cfgs = enumerate_uvl_configurations(uvl)
        assert len(cfgs) == 8
        for c in cfgs:
            dlang, _ = derive_product_direct(reg, lfam, make_feature_configuration(reg, fm, c))
            rep = analyze_product_ecore(reg, None, dlang)
            out = dlang.outcome.name
            assert evaluate_compat_outcome(cmod, c) == out, (c, rep)
            assert rep["exact_fragment"], (c, rep)
            if not (c["UseA"] or c["UseB"]):
                expected = "COMPATIBLE"  # no site and none required
            elif c["UseA"] and c["UseB"] and c["Inv"]:
                expected = "COMPATIBLE"  # jointly addressed through the invariant
            else:
                expected = "INCOMPATIBLE"  # a target storing no naming attribute of an active site
            assert out == expected, (c, rep)
