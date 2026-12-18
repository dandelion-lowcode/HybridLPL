"""Step 3: forest models (no root class), Ecore iD keys, inferred integration, and the Lean alignments.

* The running example ``examples/sm_example`` (Figure 1; the two-feature guard family): 92 valid
  configurations, 12 ill-formed, 80 well-formed, 34 compatible under ``every_operation`` and 40 under
  ``at_least_one``, the failing-property sets, and the exported clauses.
* Forests: a class that no containment holds is a top-level object (inferred top-level attachment), two
  containments with the same owner and target type are supported (explicit attachments; both analyses agree;
  a witness with objects in both containments is admissible), and an ambiguous inferred attachment is a
  load error.
* Implicit global scopes for a target attribute ``name``; an explicit ``scope`` replaces the implicit one.
* Lean mismatches fixed in step 3: a scope binding whose site is absent makes the product ill-formed
  (``TypedBinding``), and tool, site, attachment, and scope-binding ids are distinct per product
  (``declarationGroups``), in both analyses.
* DATASET D12: same-named features added by alternative modules resolve by the kind and type the statement
  needs, so the generated notations of both modules load and use their own module's feature.
"""

from __future__ import annotations

import json
import shutil
from collections import Counter
from functools import cache
from pathlib import Path

import pytest

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import (
    derive_obligations,
    evaluate_compat_outcome,
    export_uvl_constraints,
    solve_compatibility,
)
from analysis.witness_validator import (
    language_digest,
    materialize_witness,
    validate_witness_dir,
)
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.canonical_language import canonical_language
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from fixtures.forest_variants import two_containment_family
from fixtures.paths import family_dir
from models.paths import published_dir

SM = family_dir("sm_example")
PROPS = ("coverage", "initialization", "addressability")
SIX_CLAUSES = [
    "Graphical | TextualStates",
    "GraphicalTransitions | TextualTransitions",
    "!TextualTransitions | !UnrestrictedNames | QuotedReferences",
    "!Guards | TextualTransitions",
    "!Guards | !GraphicalTransitions | GuardInput",
    "!GuardInput | Guards",
]


def _clause_set(clauses: list[str]) -> set[frozenset[str]]:
    return {frozenset(c.split(" | ")) for c in clauses}


def _holds(clauses: set[frozenset[str]], selected: set[str]) -> bool:
    return all(any((lit[1:] not in selected) if lit.startswith("!") else (lit in selected) for lit in c) for c in clauses)


@cache
def _analyze(hlpl: Path) -> dict:
    """Every configuration: product outcome and findings, symbolic outcome, and the exported clauses."""
    reg, fam, meta = load_hlpl_family(hlpl)
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    sinfo = solve_compatibility(cmod, meta["fm_z3"])
    clauses = [str(c) for c in export_uvl_constraints(reg, cmod, meta["fm_z3"], sinfo, Path(fam.featureModel.uvlPath))]
    _, configs = enumerate_uvl_configurations(Path(fam.featureModel.uvlPath))
    recs: dict[tuple[str, ...], dict] = {}
    for cfg in sorted(configs, key=lambda x: json.dumps(x, sort_keys=True)):
        dlang, ctx = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg))
        comp_err = [d.message for d in dlang.diagnostics if d.severity == "ERROR"]
        rep = analyze_product_ecore(reg, fam, dlang, ctx)
        structural = sorted(set(comp_err) | set(rep["structural"]))
        recs[tuple(sorted(k for k, v in cfg.items() if v))] = dict(
            structural=structural, failing=tuple(p for p in PROPS if rep[p]) if not structural else (),
            outcome=rep["outcome"], symbolic=evaluate_compat_outcome(cmod, cfg),
        )  # fmt: skip
    return dict(records=recs, clauses=clauses)


def _disagreements(res: dict) -> list[tuple[str, ...]]:
    return [k for k, r in res["records"].items() if r["outcome"] != r["symbolic"]]


def _sm_variant(tmp: Path, name: str, text: str) -> Path:
    """A copy of the running example with ``text`` (modules and activations) appended to its family."""
    d = tmp / name
    shutil.copytree(SM, d)
    hlpl = d / "family.hlpl"
    hlpl.write_text(hlpl.read_text(encoding="utf-8") + "\n" + text, encoding="utf-8")
    return hlpl


@pytest.fixture(scope="module")
def sm_alo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("sm_alo")
    shutil.copytree(SM, d / "sm")
    hlpl = d / "sm" / "family.hlpl"
    text = hlpl.read_text(encoding="utf-8")
    assert text.count("initialize Transition by every operation") == 1
    hlpl.write_text(text.replace("initialize Transition by every operation", "initialize Transition by at least one operation"),
                    encoding="utf-8")  # fmt: skip
    return hlpl


# --- the running example -----------------------------------------------------------------------------


def test_running_example_every_operation() -> None:
    res = _analyze(SM / "family.hlpl")
    recs = res["records"]
    wf = [r for r in recs.values() if not r["structural"]]
    assert (len(recs), len(recs) - len(wf), len(wf)) == (92, 12, 80)
    assert sum(r["outcome"] == "COMPATIBLE" for r in recs.values()) == 34
    assert dict(Counter("+".join(r["failing"]) for r in wf if r["failing"])) == {
        "coverage": 4, "initialization": 6, "addressability": 10, "coverage+initialization": 22,
        "initialization+addressability": 2, "coverage+initialization+addressability": 2,
    }  # fmt: skip
    assert _disagreements(res) == []
    assert _clause_set(res["clauses"]) == _clause_set(SIX_CLAUSES)
    # the ill-formed configurations are exactly those with GuardInput and without Guards
    assert all(bool(r["structural"]) == ("GuardInput" in k and "Guards" not in k) for k, r in recs.items())


def test_running_example_at_least_one(sm_alo: Path) -> None:
    res = _analyze(sm_alo)
    recs = res["records"]
    assert sum(not r["structural"] for r in recs.values()) == 80
    assert sum(r["outcome"] == "COMPATIBLE" for r in recs.values()) == 40
    assert _disagreements(res) == []
    # at least one creation operation suffices: the guarded-edge clause disappears
    assert _clause_set(res["clauses"]) == _clause_set(SIX_CLAUSES) - {
        frozenset({"!Guards", "!GraphicalTransitions", "GuardInput"})
    }


def test_running_example_matches_figure_1() -> None:
    """Figure 1 conventions: key by Ecore iD, no root, the extension class `Guarded`, explicit scopes in the
    textual-transitions modules, inferred attachments, `every_operation`."""
    text = (SM / "family.hlpl").read_text(encoding="utf-8")
    assert "extend Transition from Guarded.guard" in text
    assert "initialize Transition by every operation" in text
    assert text.count("scope Transition.source named by State.name") == 2
    assert "attach " not in text and "root" not in text.split("family statemachine", 1)[1]
    assert 'iD="true"' in (SM / "base.ecore").read_text(encoding="utf-8")
    assert "id attr String[1] name;" in (SM / "base.emf").read_text(encoding="utf-8")
    guarded = (SM / "mod_textual_guarded_transitions_compact.langium").read_text(encoding="utf-8")
    assert "'transition' source=[State:ID] '->' target=[State:ID] '[' guard=STRING ']' ';'" in guarded


# --- forests, inferred integration, two containments with the same owner and target -----------------


def test_inferred_and_explicit_attachments(tmp_path: Path) -> None:
    _, fam, _ = load_hlpl_family(two_containment_family(tmp_path))
    atts = {(m.name, a.entryProduction.name): (a.kind.name, getattr(a.containment, "name", None))
            for m in fam.modules for itg in m.integrationFragments for a in itg.attachments}  # fmt: skip
    assert atts == {
        ("m_text", "Machine"): ("TOP_LEVEL", None),  # held by no containment: inferred, top level
        ("m_text", "Link"): ("OWNER", "inps"),  # two holders: explicit
        ("m_outs", "Link"): ("OWNER", "outps"),
        ("m_probe", "Probe"): ("TOP_LEVEL", None),
    }
    scopes = [(s.site.id, s.scopeExpr.kind.name, s.namingAttribute.name)
              for m in fam.modules for itg in m.integrationFragments for s in itg.scopes]  # fmt: skip
    assert scopes == [("Probe.l#1", "GLOBAL", "name")]  # implicit: the target has an attribute `name`


def test_ambiguous_inferred_attachment_is_a_load_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=r"ambiguous attachment of production 'Link'.*Machine\.inps, Machine\.outps"):
        load_hlpl_family(two_containment_family(tmp_path, attach_link=False))


def test_explicit_scope_replaces_the_implicit_one(tmp_path: Path) -> None:
    hlpl = two_containment_family(tmp_path)
    text = hlpl.read_text(encoding="utf-8")
    hlpl.write_text(text.replace('  grammar "probe.langium"\n', '  grammar "probe.langium"\n'
                                 "  scope Probe.l named by Link.name\n"), encoding="utf-8")  # fmt: skip
    _, fam, _ = load_hlpl_family(hlpl)
    assert [s.id for m in fam.modules for itg in m.integrationFragments for s in itg.scopes] == ["sb_m_probe_Probe.l#1"]


@pytest.mark.parametrize("key", [True, False])
def test_two_containments_same_owner_and_target(tmp_path: Path, key: bool) -> None:
    """Supported in both analyzers (containments are resolved by reference id): they agree on every
    configuration; with a key every product is compatible, without one the probe site collides."""
    res = _analyze(two_containment_family(tmp_path, key))
    assert len(res["records"]) == 8 and _disagreements(res) == []
    for k, r in res["records"].items():
        assert not r["structural"], (k, r)
        assert r["outcome"] == ("COMPATIBLE" if key or "Probes" not in k else "INCOMPATIBLE"), (k, r)


IDV3 = "some (HybridPLCore.SemVal.idVal 3)"


@pytest.mark.parametrize(("names", "valid"), [([IDV3, IDV3], True), ([IDV3, "some (HybridPLCore.SemVal.idVal 4)"], False)])
def test_two_containment_witness_is_admissible(tmp_path: Path, names: list[str], valid: bool) -> None:
    """A collision witness with top-level objects (Machine, Probe) and one Link in each of the two containments
    with the same owner and target: admissible forest within modelBound; a violation only for equal names."""
    reg, fam, _ = load_hlpl_family(two_containment_family(tmp_path, key=False))
    cfg = dict(TwoCont=True, Outs=True, Probes=True, Graphical=False)
    dlang, _ = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg))
    language = canonical_language(dlang)
    (tmp_path / "language.json").write_text(json.dumps(language, sort_keys=True, indent=1), encoding="utf-8")

    def obj(oid: int, cls: str, parent: list | None = None, attrs: dict | None = None, refs: dict | None = None) -> dict:
        return {"oid": oid, "class": cls, "parent": parent, "attributes": attrs or {}, "references": refs or {}}

    objects = [
        obj(0, "Machine", attrs={"Machine.name": "some (HybridPLCore.SemVal.idVal 1)"}),
        obj(1, "Link", [0, "Machine.inps"], {"Link.name": names[0]}),
        obj(2, "Link", [0, "Machine.outps"], {"Link.name": names[1]}),
        obj(3, "Probe", refs={"Probe.l": 1}),
    ]
    witness = dict(kind="collision", size=4, bound=4, context=3, target=1, objects=objects)
    meta = dict(family="twocont", configuration_id="c", product_digest=language_digest(language), site="Probe.l#1",
                production="Probe", reference="Probe.l", binding="sb_m_probe_Probe.l#1")  # fmt: skip
    result = validate_witness_dir(materialize_witness(dlang.productPackage, witness, meta, tmp_path / "w"))
    admissible = ("nonempty_model", "distinct_identities", "every_contained_object_has_one_parent",
                  "top_level_objects_have_no_parent", "containment_typing", "schema_realizable", "within_size_bound")  # fmt: skip
    assert all(result["checks"][c] for c in admissible), result["checks"]
    assert result["admissibility_result"] and result["theoretical_size_bound"] == 4  # (3 classes + 1) * 1
    assert result["valid"] is valid, result["checks"]


# --- Lean alignments: absent bound site, distinct ids per product ------------------------------------

DUPLICATES = {
    # a binding of the transitions' source site in a module active without the transitions grammar
    "absent-site": ("module mod_extra_scope {\n  scope Transition.source named by State.name\n}\n"
                    "activate mod_extra_scope when TextualStates\n",
                    "binds", lambda k: "TextualStates" in k and "TextualTransitions" not in k),
    "tool": ("module mod_dup_tool {\n  create state_node { .name from input STRING }\n}\n"
             "activate mod_dup_tool when Graphical\n",
             "Duplicate tool", lambda k: "Graphical" in k),
    "site": ('module mod_dup_grammar {\n  grammar "mod_textual_transitions.langium"\n}\n'
             "activate mod_dup_grammar when TextualTransitions & !Guards\n",
             "Duplicate", lambda k: "TextualTransitions" in k and "Guards" not in k),
    "scope": ("module mod_dup_scope {\n  scope Transition.source named by State.name\n"
              "  scope Transition.source named by State.name\n}\nactivate mod_dup_scope when TextualTransitions\n",
              "Duplicate scope binding", lambda k: "TextualTransitions" in k),
    "attachment": ("module mod_dup_attach {\n  attach State to StateMachine.states\n  attach State to StateMachine.states\n}\n"
                   "activate mod_dup_attach when TextualStates\n",
                   "Duplicate attachment", lambda k: "TextualStates" in k),
}  # fmt: skip


@pytest.mark.parametrize("case", list(DUPLICATES))
def test_ill_formed_identities_in_both_analyses(tmp_path: Path, case: str) -> None:
    text, message, affected = DUPLICATES[case]
    res = _analyze(_sm_variant(tmp_path, case, text))
    assert _disagreements(res) == []
    for k, r in res["records"].items():
        if affected(k):
            assert r["outcome"] == "INCOMPATIBLE" and any(message in m for m in r["structural"]), (k, r["structural"])
        else:
            assert not any(message in m for m in r["structural"]), (k, r["structural"])


# --- DATASET D12: same-named features of alternative modules --------------------------------------------



def _owner_of(sf: object) -> str:
    return sf.eContainingClass.name  # type: ignore[attr-defined]


def test_d12_factories_machine_inps() -> None:
    """RichLinks adds the containment `Machine.inps` (of `Link`), SimpleLink the cross-reference `Machine.inps`
    (to `Conveyor`): the node and the reference edge of the hand-adapted notation (D11,
    `corpus-adapted/capone-cs/Factories/notations.hlpl`) name `Machine.inps` and resolve to their own module's
    feature."""
    text = (published_dir("capone-cs", "Factories") / "family" / "family.hlpl").read_text(encoding="utf-8")
    assert "node LinkIn for Link in Machine.inps" in text
    assert "refedge MachineInputs for Machine.inps" in text
    _, fam, _ = load_hlpl_family(published_dir("capone-cs", "Factories") / "family" / "family.hlpl")
    maps = {mp.id: mp for m in fam.modules for gf in m.graphicalFragments for mp in gf.mappings}
    assert _owner_of(maps["LinkIn"].containment) == "MachineExt_6"  # RichLinks
    assert _owner_of(maps["LossProbNodeIn"].containment) == "MachineExt_6"  # RichLinks (LinkSpill)
    assert _owner_of(maps["MachineInputs"].reference) == "MachineExt_8"  # SimpleLink


@pytest.mark.parametrize("source", ["capone-cs", "capone-pl"])
def test_d12_petrinets_tokens_and_arcs(source: str) -> None:
    """IntTokens adds the attribute `Place.tokens`, ObjectTokens the containment `Place.tokens`; Unweighted and
    Weighted add `Transition.inPlaces`/`outPlaces` of different kinds or types. The generated mappings, labels,
    and grammar features of both modules resolve to their own module's feature."""
    _, fam, _ = load_hlpl_family(published_dir(source, "PetriNets") / "family" / "family.hlpl")
    feats: list[object] = []
    for m in fam.modules:
        for gf in m.graphicalFragments:
            for mp in gf.mappings:
                feats += [getattr(mp, "containment", None), getattr(mp, "reference", None)]
                feats += [lb.attribute for lb in getattr(mp, "labels", [])]
        for tf in m.textualFragments:
            for pr in tf.productions:
                feats += [n.feature for n in pr.eAllContents() if n.eClass.name in ("AttributeAssignment", "ReferenceSite")]
    owners: dict[str, set[str]] = {}
    for f in feats:
        if f is not None and f.name in ("tokens", "inPlaces", "outPlaces"):  # type: ignore[attr-defined]
            owners.setdefault(f.name, set()).add(_owner_of(f))  # type: ignore[attr-defined]
    assert owners["tokens"] == {"PlaceExt_8", "PlaceExt_9"}  # attribute (IntTokens), containment (ObjectTokens)
    assert owners["inPlaces"] == owners["outPlaces"] == {"TransitionExt_3", "TransitionExt_4"}
