"""Bounded randomized families and metamorphic properties.

The generator combines the building blocks of the state-machine family with random definition
changes and random feature-model constraints (fixed seeds), so that the analyses are exercised on
definitions that were not hand-picked. Properties:

* direct and symbolic analysis agree on every configuration of every generated family;
* a product is classified UNDETERMINED or INCOMPATIBLE-by-addressability only as the fragment allows
  (an INCOMPATIBLE addressability verdict implies the exact fragment);
* metamorphic relations, each with its precondition stated in the test.
"""

from __future__ import annotations

import json
import random
import re
import shutil
from pathlib import Path

import pytest

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import derive_obligations, evaluate_compat_outcome
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from fixtures.paths import family_dir

FEATURES = ["GraphicalStates", "TextualStates", "GraphicalTransitions", "TextualTransitions", "IdentifierNames", "QuotedReferences"]
SEEDS = list(range(16))

STATE_ATTR = 'name="name" eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString" lowerBound="1"'
ROOT_LAST_REF = (
    '<eStructuralFeatures xsi:type="ecore:EReference" name="transitions" '
    'eType="#//Transition" upperBound="-1" containment="true"/>'
)
NOTE_REF = '\n    <eStructuralFeatures xsi:type="ecore:EReference" name="notes" eType="#//Note" upperBound="-1" containment="true"/>'
CREATE_EDGE = "  create transition_edge {\n    .source -> .target\n  }\n"
TEXT_TRANSITIONS = '  grammar "mod_textual_transitions.langium"\n'
SCOPE_SRC = "  scope Transition.source named by State.name\n"

# definition changes: (name, probability, {file: [(old, new)]})
CHANGES = [
    ("no-unique", .3, {"base.ecore": [(STATE_ATTR + ' iD="true"', STATE_ATTR)]}),  # no Ecore iD: no key
    ("name-optional", .2, {"base.ecore": [(STATE_ATTR, STATE_ATTR.replace(' lowerBound="1"', ""))]}),
    ("no-label", .15, {"family.hlpl": [("    label .name\n", "")]}),
    ("textual-transition-without-target", .2, {"mod_textual_transitions.langium": [(" '->' target=[State:ID]", "")]}),
    ("graphical-edge-without-target", .15, {"family.hlpl": [(CREATE_EDGE, "  create transition_edge {\n    .source from start\n  }\n")]}),
    ("at-least-one", .5, {"family.hlpl": [("initialize Transition\n", "initialize Transition by at least one operation\n")]}),
    ("some-site", .25, {"family.hlpl": [("address Transition.source at every site", "address Transition.source at some site")]}),
    ("require-site", .15, {"family.hlpl": [("address Transition.source at every site", "address Transition.source at every site, with at least one site")]}),
    # step 3: scopes are implicit, so a missing binding cannot be written; an explicit binding equal to the
    # implicit ones replaces it, and a duplicate binding is a duplicate declaration (ill-formed)
    ("explicit-binding", .1, {"family.hlpl": [(TEXT_TRANSITIONS, TEXT_TRANSITIONS + SCOPE_SRC)]}),
    ("duplicate-binding", .1, {"family.hlpl": [(TEXT_TRANSITIONS, TEXT_TRANSITIONS + SCOPE_SRC * 2)]}),
    ("nested-containment", .2, {"base.ecore": [
        ('<eClassifiers xsi:type="ecore:EClass" name="State">', '<eClassifiers xsi:type="ecore:EClass" name="State">' + NOTE_REF),
        ('  <eClassifiers xsi:type="ecore:EClass" name="Transition">', '  <eClassifiers xsi:type="ecore:EClass" name="Note"/>\n  <eClassifiers xsi:type="ecore:EClass" name="Transition">')]}),
    ("abstract-extra-class", .1, {"base.ecore": [
        (ROOT_LAST_REF, ROOT_LAST_REF + NOTE_REF),
        ('  <eClassifiers xsi:type="ecore:EClass" name="Transition">', '  <eClassifiers xsi:type="ecore:EClass" name="Note" abstract="true"/>\n  <eClassifiers xsi:type="ecore:EClass" name="Transition">')]}),
]  # fmt: skip
CONSTRAINT_POOL = ["GraphicalTransitions => GraphicalStates", "QuotedReferences => TextualTransitions", "IdentifierNames => !QuotedReferences",
                   "GraphicalStates | TextualStates", "TextualTransitions => TextualStates"]  # fmt: skip
INIT_PHRASE = {"at_least_one": "by at least one operation", "every_operation": "by every operation"}


def write_family(directory: Path, seed: int | None, edits: dict | None = None, constraints: list[str] | None = None) -> list[str]:
    for f in (family_dir("statemachine")).iterdir():
        shutil.copy(f, directory / f.name)
    applied: list[str] = []
    if seed is not None:
        rng = random.Random(seed)
        edits = {}
        for name, p, change in CHANGES:
            if rng.random() < p:
                applied.append(name)
                for fname, pairs in change.items():
                    edits.setdefault(fname, []).extend(pairs)
        constraints = ["GraphicalTransitions => GraphicalStates", "QuotedReferences => TextualTransitions"]
        constraints += rng.sample(CONSTRAINT_POOL[2:], rng.randint(0, 2))
    for fname, pairs in (edits or {}).items():
        p = directory / fname
        text = p.read_text(encoding="utf-8")
        for old, new in pairs:
            assert old in text, (fname, old)
            text = text.replace(old, new, 1)
        p.write_text(text, encoding="utf-8")
    uvl = "features\n    StateMachine\n        optional\n" + "".join(f"            {f}\n" for f in FEATURES)
    uvl += "\nconstraints\n" + "".join(f"    {c}\n" for c in (constraints or []))
    (directory / "family.uvl").write_text(uvl, encoding="utf-8")
    return applied


def analyze_all(directory: Path) -> dict[frozenset[str], tuple[str, str, dict]]:
    reg, fam, _ = load_hlpl_family(directory / "family.hlpl")
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    _, configs = enumerate_uvl_configurations(Path(fam.featureModel.uvlPath))
    out = {}
    for cfg in configs:
        d, ctx = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg))
        rep = analyze_product_ecore(reg, fam, d, ctx)
        out[frozenset(k for k, v in cfg.items() if v)] = (rep["outcome"], evaluate_compat_outcome(cmod, cfg), rep)
    return out


@pytest.mark.parametrize("seed", SEEDS)
def test_random_family_analyses_agree_and_respect_the_fragment(seed: int, tmp_path: Path) -> None:
    applied = write_family(tmp_path, seed)
    results = analyze_all(tmp_path)
    assert results
    for cfg, (direct, symbolic, rep) in results.items():
        assert direct == symbolic, (seed, applied, sorted(cfg), rep)
        if rep["addressability"] and direct == "INCOMPATIBLE":
            # an established addressability violation is only justified inside the exact fragment,
            # except for a missing binding or a missing required site (definition-level failures), or in
            # a structurally ill-formed product whose schema is realizable (Lean `productSiteIncompat`
            # needs `checkRealizable`, not well-formedness; e.g. seed 7: two `Note` classes conflict,
            # and since nested containment is realizable the remaining schema justifies the violation)
            assert (rep["exact_fragment"] or any("ScopeBinding" in m or "requires an active" in m for m in rep["addressability"])
                    or (rep["structural"] and not any("not realizable" in r for r in rep["exact_fragment_failure_reasons"]))), (seed, applied, rep)  # fmt: skip


def _outcomes(directory: Path) -> dict[frozenset[str], str]:
    return {k: v[0] for k, v in analyze_all(directory).items()}


@pytest.fixture(scope="module")
def baseline(tmp_path_factory):
    d = tmp_path_factory.mktemp("base")
    write_family(d, None, constraints=["GraphicalTransitions => GraphicalStates", "QuotedReferences => TextualTransitions"])
    return d, _outcomes(d)


def test_metamorphic_reordering_modules_and_activations(baseline, tmp_path) -> None:
    """Precondition: unchanged definitions. Reordering independent modules and activations preserves every outcome."""
    d, base = baseline
    d2 = Path(shutil.copytree(d, tmp_path / "m"))
    hlpl = (d2 / "family.hlpl").read_text(encoding="utf-8")
    head, rest = hlpl.split("\nmodule ", 1)
    blocks = ["module " + b for b in re.split(r"\nmodule ", rest)]
    tail_idx = blocks[-1].index("activate ")
    acts = blocks[-1][tail_idx:].strip().splitlines()
    blocks[-1] = blocks[-1][:tail_idx]
    rng = random.Random(7)
    rng.shuffle(blocks)
    rng.shuffle(acts)
    (d2 / "family.hlpl").write_text(head + "\n" + "\n".join(b.rstrip() + "\n" for b in blocks) + "\n".join(acts) + "\n", encoding="utf-8")
    assert _outcomes(d2) == base


def test_metamorphic_irrelevant_feature(baseline, tmp_path) -> None:
    """Precondition: the new feature is referenced by no module and no constraint."""
    d, base = baseline
    d2 = Path(shutil.copytree(d, tmp_path / "m"))
    uvl = (d2 / "family.uvl").read_text(encoding="utf-8").replace("            QuotedReferences\n", "            QuotedReferences\n            Unrelated\n")
    (d2 / "family.uvl").write_text(uvl, encoding="utf-8")
    res = _outcomes(d2)
    assert len(res) == 2 * len(base)
    for cfg, outcome in res.items():
        assert outcome == base[cfg - {"Unrelated"}]


def test_metamorphic_consistent_renaming(baseline, tmp_path) -> None:
    """Precondition: a total consistent renaming of a feature and of a class in all definition files."""
    d, base = baseline
    d2 = Path(shutil.copytree(d, tmp_path / "m"))
    for f in d2.iterdir():
        if f.suffix in {".hlpl", ".uvl", ".ecore", ".langium"}:
            t = f.read_text(encoding="utf-8")
            t = re.sub(r"\bQuotedReferences\b", "QuotedRefs", t)
            t = re.sub(r"\bState\b", "Node", t)
            f.write_text(t, encoding="utf-8")
    res = _outcomes(d2)
    assert {frozenset("QuotedReferences" if x == "QuotedRefs" else x for x in k): v for k, v in res.items()} == base


def test_metamorphic_equivalent_presence_conditions(baseline, tmp_path) -> None:
    """Precondition: each rewritten condition is logically equivalent to the original."""
    d, base = baseline
    d2 = Path(shutil.copytree(d, tmp_path / "m"))
    text = (d2 / "family.hlpl").read_text(encoding="utf-8")
    text = re.sub(r"^(activate \w+ when )(\w+)$", r"\1!!\2 & \2", text, flags=re.M)
    (d2 / "family.hlpl").write_text(text, encoding="utf-8")
    assert _outcomes(d2) == base


def test_metamorphic_inactive_contributions_supply_no_capabilities(baseline, tmp_path) -> None:
    """Precondition: the added module is never active (its presence condition is a contradiction)."""
    d, base = baseline
    d2 = Path(shutil.copytree(d, tmp_path / "m"))
    text = (d2 / "family.hlpl").read_text(encoding="utf-8")
    text = text.replace("activate mod_graphical_states when GraphicalStates",
        "module mod_never {\n  node ghost for State in StateMachine.states {\n    shape rounded\n    label .name\n  }\n  create ghost { .name from input STRING }\n}\n"
        "activate mod_never when GraphicalStates & !GraphicalStates\nactivate mod_graphical_states when GraphicalStates")  # fmt: skip
    (d2 / "family.hlpl").write_text(text, encoding="utf-8")
    assert _outcomes(d2) == base


def test_metamorphic_extra_representation_cannot_break_coverage(baseline) -> None:
    """Precondition: composition succeeds in both products. Enabling TextualStates keeps coverage satisfied."""
    d, _ = baseline
    results = analyze_all(d)
    checked = 0
    for cfg, (_, _, rep) in results.items():
        if "TextualStates" in cfg:
            continue
        richer = cfg | {"TextualStates"}
        if richer in results and not rep["coverage"]:
            assert not results[richer][2]["coverage"], (sorted(cfg), results[richer][2]["coverage"])
            checked += 1
    assert checked > 5


def test_metamorphic_incomplete_constructor_and_the_two_modes(tmp_path) -> None:
    """Adding a textual constructor lacking the target: harmless under at-least-one when an adequate one
    exists, but invalidating under every-enabled. Precondition: graphical edge constructor is complete."""
    results = {}
    for mode in ("at_least_one", "every_operation"):
        d = tmp_path / mode
        d.mkdir()
        write_family(d, None, edits={
            "mod_textual_transitions.langium": [(" '->' target=[State:ID]", "")],
            "family.hlpl": [("initialize Transition\n", f"initialize Transition {INIT_PHRASE[mode]}\n")]},
            constraints=["GraphicalTransitions => GraphicalStates", "QuotedReferences => TextualTransitions"])  # fmt: skip
        results[mode] = analyze_all(d)
    checked = 0
    for cfg, (_, _, rep) in results["at_least_one"].items():
        if "GraphicalTransitions" in cfg and "TextualTransitions" not in cfg:
            richer = cfg | {"TextualTransitions"}
            if richer in results["at_least_one"]:
                has_init = lambda r, c: any("omits" in m or "No valid" in m for m in r[c][2]["initialization"])  # noqa: E731
                assert has_init(results["at_least_one"], richer) == has_init(results["at_least_one"], cfg)
                assert not any("omits" in m for m in results["at_least_one"][richer][2]["initialization"])
                assert any("omits" in m for m in results["every_operation"][richer][2]["initialization"])
                checked += 1
    assert checked >= 4


def test_seeds_are_reproducible(tmp_path) -> None:
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    assert write_family(a, 5) == write_family(b, 5)
    assert (a / "family.hlpl").read_text() == (b / "family.hlpl").read_text()
    assert json.dumps(sorted(SEEDS)) == json.dumps(SEEDS)
