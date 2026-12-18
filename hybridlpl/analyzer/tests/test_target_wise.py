"""Target-wise addressability (`at some site per target`, Lean `AddrMode.everyTargetSomeSite`).

The analysis is exact inside the exact fragment (`TwGuaranteed`, `productTwIncompat`,
`exact_targetWise_addressability` in `proofs/lean/HybridPLCore`): with S the active sites of the reference,
an attribute is eligible when a global binding of some site in S names by it with a covering terminal
and a key (or singleton target); the intention is guaranteed when an eligible attribute is required
without default or a presence invariant of the target class lists only eligible attributes;

* incompatible through `with at least one site` with S empty, or when S is nonempty, not guaranteed, the schema
  is realizable, and every binding of S is global with a supported naming domain;
* undetermined when S is nonempty and not guaranteed otherwise;
* compatible otherwise.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import lark
import pytest
from pyecore.ecore import EAttribute, EClass, EPackage, EReference, EString
from pyecore.resources import URI

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import derive_obligations, evaluate_compat_outcome
from authoring.hlpl_parser import (
    ADDRESSABILITY_MODES,
    addressability_mode_literal,
    load_hlpl_family,
    parse_hlpl_ast,
)
from authoring.langium_importer import PREDEFINED_TERMINALS
from authoring.uvl_importer import (
    ExpressionBuilder,
    enumerate_uvl_configurations,
    import_uvl_to_ecore,
)
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from fixtures.paths import family_dir
from fixtures.property_cases import NO_KEY, Case, _run
from models.ecore_registry import MetamodelRegistry

SOURCE_REQ = "address Transition.source at every site"
TARGET_REQ = "address Transition.target at every site"
ADDR_PHRASE = {"every_site": "at every site", "some_site": "at some site", "target_wise": "at some site per target"}


# --- DSL -------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("keyword", "literal"),
    [
        ("every_site", "EVERY_ACTIVE_SITE"),
        ("some_site", "SOME_ACTIVE_SITE_ALL_TARGETS"),
        ("target_wise", "EVERY_TARGET_SOME_SITE"),
    ],
)
def test_mode_keywords_map_to_literals(keyword: str, literal: str, tmp_path: Path) -> None:
    assert addressability_mode_literal(keyword) == literal
    for f in (family_dir("statemachine")).iterdir():
        (tmp_path / f.name).write_bytes(f.read_bytes())
    hlpl = tmp_path / "family.hlpl"
    text = hlpl.read_text(encoding="utf-8")
    assert SOURCE_REQ in text
    hlpl.write_text(text.replace(SOURCE_REQ, f"address Transition.source {ADDR_PHRASE[keyword]}, with at least one site"),
                    encoding="utf-8")  # fmt: skip
    stmts = [s for s in parse_hlpl_ast(hlpl) if s["kind"] == "require_addressability" and s["feature"] == "source"]
    assert [(s["mode"], s["require_site"]) for s in stmts] == [(keyword, True)]
    _, lfam, _ = load_hlpl_family(hlpl)
    reqs = {
        i.id: i
        for m in lfam.modules
        for i in m.intentions
        if i.eClass.name == "AddressabilityRequirement"
    }
    assert reqs["addr_Transition_source"].mode.name == literal
    assert reqs["addr_Transition_source"].requireSite is True
    assert reqs["addr_Transition_target"].mode.name == "EVERY_ACTIVE_SITE"  # default and unchanged


def test_mode_literal_appended_to_enum() -> None:
    """The new literal is appended, so existing literal values (and defaults) are unchanged."""
    AddrMode = MetamodelRegistry().cls("constraints", "AddressabilityMode")
    assert [(lit.name, lit.value) for lit in AddrMode.eLiterals] == [
        ("EVERY_ACTIVE_SITE", 0),
        ("SOME_ACTIVE_SITE_ALL_TARGETS", 1),
        ("EVERY_TARGET_SOME_SITE", 2),
    ]
    assert sorted(ADDRESSABILITY_MODES.values()) == sorted(lit.name for lit in AddrMode.eLiterals)


def test_unknown_mode_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unknown addressability mode"):
        addressability_mode_literal("all_sites")
    for f in (family_dir("statemachine")).iterdir():
        (tmp_path / f.name).write_bytes(f.read_bytes())
    hlpl = tmp_path / "family.hlpl"
    hlpl.write_text(hlpl.read_text(encoding="utf-8").replace(SOURCE_REQ, SOURCE_REQ.replace("at every site", "at all sites")),
                    encoding="utf-8")  # fmt: skip
    with pytest.raises(lark.exceptions.LarkError):
        parse_hlpl_ast(hlpl)


# --- Exhaustive symbolic-vs-product agreement on a flat schema -------------------------------------


def test_target_wise_vs_some_site_obligations() -> None:
    """Two sites for one reference: site A names targets by a unique attribute (sufficient contract
    holds), site B by a non-unique one in a flat schema (refuted). Some-site and target-wise
    intentions, with and without require_site, are switched by features; every configuration is
    analyzed per product and symbolically, and both must agree."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        uvl = tmp / "target_wise.uvl"
        uvl.write_text(
            "features\n  Root\n    optional\n      UseA\n      UseB\n      SomeMode\n      TwMode\n      ReqSite\n",
            encoding="utf-8",
        )
        reg = MetamodelRegistry()
        pool = reg.create("variability", "ExpressionPool", id="pool")
        fm, feat_map, _ = import_uvl_to_ecore(reg, uvl, pool)
        eb = ExpressionBuilder(reg, pool, feat_map)

        pkg = EPackage("twdom", nsURI="http://example.org/twdom", nsPrefix="twdom")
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
        res = reg.rs.create_resource(URI(str(tmp / "tw.ecore")))
        res.append(pkg)
        res.save()

        lfam = reg.create("family", "LanguageFamily", id="tw_fam", name="tw_fam", featureModel=fm,
                          expressionPool=pool)  # fmt: skip
        m_base = reg.create("family", "LanguageModule", id="m_base", name="m_base")
        cc = reg.create("family", "ClassifierContribution", id="cc")
        cc.classifiers.extend([root_c, tgt_c, holder_c])
        m_base.abstractContributions.append(cc)
        LexDom = reg.cls("constraints", "LexicalDomain")
        m_base.constraints.extend(
            [
                reg.create("constraints", "UniqueNameConstraint", id="unq_name", attribute=a_uniq,
                           context=reg.create("constraints", "GlobalSelector")),
                reg.create("constraints", "LexicalDomainConstraint", id="lex_uniq", attribute=a_uniq, domain=LexDom.ID),
                reg.create("constraints", "LexicalDomainConstraint", id="lex_nonuniq", attribute=a_nonuniq,
                           domain=LexDom.ID),
            ]
        )  # fmt: skip
        lfam.baseModule = m_base
        lfam.modules.append(m_base)
        lfam.activations.append(
            reg.create("family", "ModuleActivation", id="act_base", module=m_base, condition=eb.const(True))
        )
        AddrMode = reg.cls("constraints", "AddressabilityMode")
        for mid, mode_val, req_s, cond in [
            ("ar_some_req", AddrMode.SOME_ACTIVE_SITE_ALL_TARGETS, True,
             eb.and_([eb.feat("SomeMode"), eb.feat("ReqSite")])),
            ("ar_some_noreq", AddrMode.SOME_ACTIVE_SITE_ALL_TARGETS, False,
             eb.and_([eb.feat("SomeMode"), eb.not_(eb.feat("ReqSite"))])),
            ("ar_tw_req", AddrMode.EVERY_TARGET_SOME_SITE, True,
             eb.and_([eb.feat("TwMode"), eb.feat("ReqSite")])),
            ("ar_tw_noreq", AddrMode.EVERY_TARGET_SOME_SITE, False,
             eb.and_([eb.feat("TwMode"), eb.not_(eb.feat("ReqSite"))])),
        ]:  # fmt: skip
            ma = reg.create("family", "LanguageModule", id=f"m_{mid}", name=f"m_{mid}")
            ma.intentions.append(
                reg.create("constraints", "AddressabilityRequirement", id=mid, reference=r_ref, mode=mode_val,
                           requireSite=req_s)
            )  # fmt: skip
            lfam.modules.append(ma)
            lfam.activations.append(
                reg.create("family", "ModuleActivation", id=f"act_{mid}", module=ma, condition=cond)
            )

        AttKind = reg.cls("integration", "AttachmentKind")
        for feat, nattr in [("UseA", a_uniq), ("UseB", a_nonuniq)]:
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
            itg.attachments.append(
                reg.create("integration", "Attachment", id=f"att_{feat}", kind=AttKind.OWNER, entryProduction=pr,
                           ownerType=root_c, containment=r_holders)
            )  # fmt: skip
            itg.scopes.append(
                reg.create("integration", "ScopeBinding", id=f"sb_{feat}", site=rs,
                           scopeExpr=reg.create("constraints", "GlobalSelector"), namingAttribute=nattr)
            )  # fmt: skip
            ms.textualFragments.append(tf)
            ms.integrationFragments.append(itg)
            lfam.modules.append(ms)
            lfam.activations.append(
                reg.create("family", "ModuleActivation", id=f"act_{feat}", module=ms, condition=eb.feat(feat))
            )

        val = lift_family(reg, lfam)
        cap, _ = derive_guarded_capabilities(reg, val)
        cmod = derive_obligations(reg, val, cap)
        _, cfgs = enumerate_uvl_configurations(uvl)
        assert len(cfgs) == 32
        seen: set[str] = set()
        for c in cfgs:
            fcfg = make_feature_configuration(reg, fm, c)
            dlang, _ = derive_product_direct(reg, lfam, fcfg)
            rep = analyze_product_ecore(reg, None, dlang)
            out = dlang.outcome.name
            assert evaluate_compat_outcome(cmod, c) == out, (c, rep)
            seen.add(out)
            # Exact fragment: flat schema with global bindings, whatever the mode; never undetermined.
            if c["TwMode"] or c["SomeMode"]:
                assert rep["exact_fragment"] is True, (c, rep)
            if rep["exact_fragment"]:
                assert out != "UNDETERMINED", (c, rep)

            if c["SomeMode"]:
                continue  # some-site outcomes are covered by test_v11; only the contrast below
            if not c["TwMode"]:
                assert out == "COMPATIBLE", (c, rep)
            elif c["UseA"]:
                assert out == "COMPATIBLE", (c, rep)  # the unique name is eligible and required
            elif c["UseB"]:
                assert out == "INCOMPATIBLE", (c, rep)  # only a non-unique alias: collision witness
                assert rep["addressability"], (c, rep)
            elif c["ReqSite"]:
                assert out == "INCOMPATIBLE", (c, rep)  # no active site, site required
                assert any("requires an active ReferenceSite" in m for m in rep["addressability"]), (c, rep)
            else:
                assert out == "COMPATIBLE", (c, rep)  # no active site, none required
        assert seen == {"COMPATIBLE", "INCOMPATIBLE"}

        # On the refuted site alone both modes are definitely incompatible.
        only_b = {"Root": True, "UseA": False, "UseB": True, "ReqSite": False}
        for mode_feats, expected in [({"SomeMode": True, "TwMode": False}, "INCOMPATIBLE"),
                                     ({"SomeMode": False, "TwMode": True}, "INCOMPATIBLE")]:  # fmt: skip
            c = {**only_b, **mode_feats}
            assert evaluate_compat_outcome(cmod, c) == expected, c


# --- DSL end to end on the state-machine family -----------------------------------------------------


def _tw(require_site: bool, target_too: bool = False) -> list[tuple[str, str]]:
    suffix = ", with at least one site" if require_site else ""
    edits = [(SOURCE_REQ, f"address Transition.source at some site per target{suffix}")]
    if target_too:
        edits.append((TARGET_REQ, f"address Transition.target at some site per target{suffix}"))
    return edits


TW_CASES = [
    Case("tw-required-site-absent", "INCOMPATIBLE", {"TextualTransitions": False}, edits={"family.hlpl": _tw(True)},
         message=("addressability", "requires an active ReferenceSite"), exact=True),
    Case("tw-no-site-not-required", "COMPATIBLE", {"TextualTransitions": False}, edits={"family.hlpl": _tw(False)},
         exact=True),
    Case("tw-required-site-present", "COMPATIBLE", edits={"family.hlpl": _tw(True)}, exact=True),
    Case("tw-no-uniqueness", "INCOMPATIBLE", edits={"base.ecore": NO_KEY, "family.hlpl": _tw(False, target_too=True)},
         message=("addressability", "Not every target"), exact=True),
    Case("every-site-no-uniqueness-control", "INCOMPATIBLE",
         edits={"base.ecore": NO_KEY}, exact=True),
]  # fmt: skip


@pytest.mark.parametrize("case", TW_CASES, ids=[c.id for c in TW_CASES])
def test_target_wise_state_machine(case: Case, tmp_path: Path) -> None:
    product, symbolic, report = _run(case, tmp_path)
    assert product == symbolic == case.expected, (product, symbolic, report)
    if case.message:
        key, needle = case.message
        assert any(needle in m for m in report[key]), (key, needle, report)
    assert report["exact_fragment"] is case.exact, report
