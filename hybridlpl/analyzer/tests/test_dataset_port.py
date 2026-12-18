"""Dataset decisions D3, D11, and D1 on the ported corpus.

* D3: the 10 MERLIN cardinality modifiers are emulated by two mutually exclusive declarations of the same
  feature (source multiplicity when the modifier's condition does not hold, modified multiplicity when it
  does); the 16 inheritance modifiers stay at the source default and are disclosed. A statement on such a
  feature resolves to the declaration whose module its own module entails (the loader's static resolution is
  exact because the declarations are exclusive: Lean resolves ids per configuration).
* D11: five families use hand-adapted notations (``datasets/<Dn>/<Family>/adapted/``), copied unchanged into
  ``family/`` with their provenance as ``NOTATIONS.md``.
* D1: an object that no containment of its product can hold is top-level: every concrete class gets a
  top-level attachment in the products where no containment can hold it.
"""

from __future__ import annotations

import re
from collections import Counter

import pytest
import z3

from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.direct_derive import derive_product_direct, make_feature_configuration
from scripts.generate_notations import Generator, adapted_dir, is_adapted, out_dir, read_domain
from scripts.port_corpus import FAMILIES, convert, family_dir

ADAPTED = {("capone-cs", "PetriNets"), ("capone-cs", "StateMachines"), ("capone-cs", "Networking"),
           ("capone-cs", "Factories"), ("merlin-a", "ProcessModelling")}  # fmt: skip


def _spec(source: str, label: str):  # noqa: ANN202
    return next(s for s in FAMILIES if (s.source, s.label) == (source, label))


def test_d3_ten_cardinality_and_sixteen_inheritance_modifiers() -> None:
    kinds: Counter[str] = Counter()
    per_family: Counter[str] = Counter()
    for spec in FAMILIES:
        for d in convert(spec).deviations:
            kinds[d.kind] += 1
            if d.kind == "cardinality-modifier":
                per_family[f"{spec.source}/{spec.label}"] += 1
    assert kinds["cardinality-modifier"] == 10
    assert kinds["modifier"] == 16
    assert per_family == {"merlin-examples/Graph": 3, "merlin-tse/GraphAlgorithms": 3,
                          "merlin-examples/PetriNetsSimple": 2, "merlin-tse/RunningExample": 2}  # fmt: skip


def test_d3_running_example_exclusive_declarations() -> None:
    """`Transition.ins` is [0..*] without `StateMachine` and [1..1] with it, in two exclusive modules; each
    derived product has exactly the active declaration, and the grammar sites resolve to it."""
    text = (family_dir(_spec("merlin-tse", "RunningExample")) / "family.hlpl").read_text(encoding="utf-8")
    assert re.search(r"activate (m_c\d+) when !StateMachine", text)
    assert "activate m_StateMachine when StateMachine" in text
    path = out_dir(_spec("merlin-tse", "RunningExample")) / "family.hlpl"
    reg, fam, _ = load_hlpl_family(path)
    _, configs = enumerate_uvl_configurations(fam.featureModel.uvlPath)
    seen = set()
    for i, cfg in enumerate(configs):
        if not cfg["TextualCore"]:
            continue
        dlang, ctx = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg, cfg_id=f"r{i}"))
        assert not [d for d in dlang.diagnostics if d.severity == "ERROR"]
        tr = next(c for c in dlang.productPackage.eClassifiers if c.name == "Transition")
        ins = tr.findEStructuralFeature("ins")
        bounds = (ins.lowerBound, ins.upperBound)
        assert bounds == ((1, 1) if cfg["StateMachine"] else (0, -1))
        sites = [n for gf in dlang.grammarFragments for p in gf.productions for n in p.eAllContents()
                 if n.eClass.name == "ReferenceSite" and n.feature.name == "ins"]  # fmt: skip
        assert sites and all(ctx["src_to_prod_feat"].get(s.feature, s.feature) is ins for s in sites)
        seen.add(cfg["StateMachine"])
    assert seen == {True, False}


@pytest.mark.parametrize("key", sorted(ADAPTED), ids=lambda k: f"{k[0]}/{k[1]}")
def test_d11_adapted_families(key: tuple[str, str]) -> None:
    spec = _spec(*key)
    assert is_adapted(spec)
    ad = adapted_dir(spec)
    notations = (out_dir(spec) / "NOTATIONS.md").read_text(encoding="utf-8")
    assert notations == (ad / "ADAPTED.md").read_text(encoding="utf-8")
    assert "hand-adapted notations" in notations.splitlines()[0]
    assert any(p.name.startswith("LICENSE") for p in (ad / "sources").iterdir())
    hlpl = (out_dir(spec) / "family.hlpl").read_text(encoding="utf-8")
    assert (ad / "notations.hlpl").read_text(encoding="utf-8").rstrip("\n") in hlpl
    for p in ad.glob("*.langium"):
        assert (out_dir(spec) / p.name).read_text(encoding="utf-8") == p.read_text(encoding="utf-8")


def test_d11_only_the_five_families_are_adapted() -> None:
    assert {(s.source, s.label) for s in FAMILIES if is_adapted(s)} == ADAPTED


@pytest.mark.parametrize("spec", [s for s in FAMILIES if not is_adapted(s)], ids=lambda s: f"{s.source}/{s.label}")
def test_d1_classes_without_a_holder_are_top_level(spec) -> None:  # noqa: ANN001
    """For every generated rule, the products in which it is attached nowhere are exactly those in which the
    rule's class and features are absent: where no containment can hold the class, it is attached at top
    level."""
    gen = Generator(read_domain(family_dir(spec)))
    gen.run()
    s = z3.Solver()
    s.add(gen.dom.fm)
    for r in gen.rules:
        present = gen.logic.dnf_z3(((tuple(m for m in r.mods if m is not None)),))
        attached = z3.Or(*[gen.logic.dnf_z3(a) for _, a in r.atts])
        assert s.check(present, z3.Not(attached)) == z3.unsat, r.name


def test_d1_capone_pl_uncontained_classes() -> None:
    """Capone-pl classes that no containment holds (Link, Arc, Automata's Automaton, InputElement,
    OutputElement) are attached at top level; Automata's State and Transition, held only by
    `HierarchicalState`, are top-level without `Hierarchical`."""
    expected = {"Networking": {"Link", "Network"}, "PetriNets": {"Arc", "PetriNet"},
                "Automata": {"Automaton", "InputElement", "OutputElement", "Alphabet", "State", "Transition",
                             "LambdaTransition"}}  # fmt: skip
    for label, classes in expected.items():
        _, fam, _ = load_hlpl_family(out_dir(_spec("capone-pl", label)) / "family.hlpl")
        top = {a.entryProduction.semanticType.name for m in fam.modules for i in m.integrationFragments
               for a in i.attachments if a.containment is None}  # fmt: skip
        assert classes <= top, (label, classes - top)
    text = (out_dir(_spec("capone-pl", "Automata")) / "family.hlpl").read_text(encoding="utf-8")
    assert re.search(r"activate txt_Base_top\d* when TextualCore & !Hierarchical", text)
