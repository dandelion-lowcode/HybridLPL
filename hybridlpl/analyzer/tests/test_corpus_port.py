"""Corpus port, phase 1: the 28 published language product lines in HLPL format.

Every generated family under ``corpus/`` loads (``load_hlpl_family``), lifts (``lift_family``), carries
no notation or intention, is in sync with the converter (``scripts/port_corpus.py``), and its UVL
feature model, as read by Flamapy, has the same number of valid configurations as the source
FeatureIDE model.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest
from flamapy.core.models.ast import ASTOperation
from flamapy.metamodels.fm_metamodel.transformations import UVLReader

from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.lifted_ir import lift_family
from models.paths import upstream_dir
from scripts.port_corpus import (
    FAMILIES,
    FamilySpec,
    convert,
    count_configurations,
    family_dir,
    read_feature_model,
    render,
)

# Configuration counts of the source models recorded by the corpus inventory.
INVENTORY_COUNTS: dict[tuple[str, str], int] = {
    ("capone-cs", "StateMachines"): 48,
    ("capone-cs", "PetriNets"): 64,
    ("capone-cs", "Networking"): 32,
    ("capone-cs", "Factories"): 96,
    ("capone-pl", "Automata"): 1440,
    ("capone-pl", "GPL"): 16,
    ("capone-pl", "Networking"): 24,
    ("capone-pl", "PetriNets"): 64,
    ("capone-pl", "StateMachines"): 48,
    ("merlin-tse", "Automata"): 2016,
    ("merlin-tse", "DDBBSchema"): 24,
    ("merlin-tse", "GPL"): 840,
    ("merlin-tse", "GraphAlgorithms"): 192,
    ("merlin-tse", "ProcessModelling"): 960,
    ("merlin-a", "ClassDiagrams"): 288,
    ("merlin-a", "PetriNets"): 256,
    ("merlin-a", "ProcessModelling"): 1920,
    ("merlin-a", "Relational"): 576,
    ("merlin-a", "StateMachines"): 12288,
}

# Families small enough to cross-check with the prototype's SAT enumeration of the UVL model.
ENUMERATION_LIMIT = 3000

IDS = [f"{s.source}/{s.label}" for s in FAMILIES]


def test_all_28_families_generated() -> None:
    assert len(FAMILIES) == 28
    assert len({(s.source, s.label) for s in FAMILIES}) == 28
    for spec in FAMILIES:
        assert (family_dir(spec) / "family.hlpl").is_file(), spec
        assert (family_dir(spec) / "PROVENANCE.md").is_file(), spec


@pytest.mark.parametrize("spec", FAMILIES, ids=IDS)
def test_generated_files_in_sync(spec: FamilySpec) -> None:
    """The committed family directory is exactly what the converter produces from corpus/upstream."""
    files = render(convert(spec))
    on_disk = {p.name for p in family_dir(spec).iterdir()}
    assert on_disk == set(files)
    for name, text in files.items():
        assert (family_dir(spec) / name).read_text(encoding="utf-8") == text, name


@pytest.mark.parametrize("spec", FAMILIES, ids=IDS)
def test_family_loads_and_lifts(spec: FamilySpec) -> None:
    reg, lfam, info = load_hlpl_family(family_dir(spec) / "family.hlpl")
    # forests: no root annotation; keys are Ecore iD attributes (loaded as uniqueness constraints)
    assert "urn:hlpl:domain" not in (family_dir(spec) / "base.ecore").read_text(encoding="utf-8")
    # phase 1: abstract syntax and modules only
    for m in lfam.modules:
        assert len(m.graphicalFragments) == 0 and len(m.textualFragments) == 0
        assert len(m.integrationFragments) == 0 and len(m.intentions) == 0
    assert all(c.eClass.name == "UniqueNameConstraint" for m in lfam.modules for c in m.constraints)
    val = lift_family(reg, lfam)
    assert len(val.declarations) > 0
    assert set(info["feature_map"]) == set(read_feature_model(_source_fm(spec)).names())


def _source_fm(spec: FamilySpec) -> Path:
    header = (family_dir(spec) / "family.uvl").read_text(encoding="utf-8").splitlines()[0]
    rel = header.split(" from ", 1)[1].split(";", 1)[0]
    path = upstream_dir(spec.source).parent / rel
    assert path.is_file(), path
    return path


# ---------------------------------------------------------------------------------------------
# Configuration counting of the UVL model as parsed by Flamapy
# ---------------------------------------------------------------------------------------------


def _ast_vars(node: Any) -> set[str]:
    if node is None:
        return set()
    if not node.is_op():
        return {str(node.data)}
    return _ast_vars(node.left) | _ast_vars(node.right)


def _eval3(node: Any, fixed: dict[str, bool]) -> bool | None:
    if not node.is_op():
        return fixed.get(str(node.data))
    op = node.data
    if op == ASTOperation.NOT:
        v = _eval3(node.left, fixed)
        return None if v is None else not v
    a, b = _eval3(node.left, fixed), _eval3(node.right, fixed)
    if op == ASTOperation.AND:
        return False if False in (a, b) else (None if None in (a, b) else True)
    if op == ASTOperation.OR:
        return True if True in (a, b) else (None if None in (a, b) else False)
    if op in (ASTOperation.IMPLIES, ASTOperation.REQUIRES):
        if a is False or b is True:
            return True
        return False if (a is True and b is False) else None
    if op == ASTOperation.EXCLUDES:
        return _eval3_not_both(a, b)
    if op == ASTOperation.EQUIVALENCE:
        return None if (a is None or b is None) else a == b
    raise AssertionError(f"unexpected operator {op}")


def _eval3_not_both(a: bool | None, b: bool | None) -> bool | None:
    if a is False or b is False:
        return True
    return False if (a is True and b is True) else None


def count_uvl_configurations(uvl_path: Path) -> int:
    """Exact count over Flamapy's model: group relations with cardinalities [min..max], cross-tree
    constraints over the parsed AST; assignments of the constraint variables are enumerated
    (three-valued pruning) and tree completions are counted by dynamic programming."""
    fm = UVLReader(str(uvl_path)).transform()
    assert fm.root is not None
    rels: dict[str, list[Any]] = {}
    for r in fm.get_relations():
        rels.setdefault(r.parent.name, []).append(r)
    cons = [c.ast.root for c in fm.get_constraints()]
    order = {f.name: i for i, f in enumerate(fm.get_features())}
    cvars = sorted(set().union(*(_ast_vars(c) for c in cons)) if cons else set(), key=lambda v: order[v])
    fixed: dict[str, bool] = {}

    def unsel(name: str) -> int:
        if fixed.get(name) is True:
            return 0
        return int(all(unsel(c.name) for r in rels.get(name, []) for c in r.children))

    def sel(name: str) -> int:
        if fixed.get(name) is False:
            return 0
        total = 1
        for r in rels.get(name, []):
            # number of ways with exactly k children selected, k in [card_min, card_max]
            ways = [1]
            for c in r.children:
                s, u = sel(c.name), unsel(c.name)
                nxt = [0] * (len(ways) + 1)
                for k, w in enumerate(ways):
                    nxt[k] += w * u
                    nxt[k + 1] += w * s
                ways = nxt
            hi = len(r.children) if r.card_max == -1 else r.card_max
            total *= sum(ways[k] for k in range(r.card_min, min(hi, len(r.children)) + 1))
            if total == 0:
                return 0
        return total

    def dfs(i: int) -> int:
        states = [_eval3(c, fixed) for c in cons]
        if False in states:
            return 0
        base = sel(fm.root.name)
        if base == 0 or all(s is True for s in states):
            return base
        v = cvars[i]
        n = 0
        for b in (False, True):
            fixed[v] = b
            n += dfs(i + 1)
            del fixed[v]
        return n

    return dfs(0)


@pytest.mark.parametrize("spec", FAMILIES, ids=IDS)
def test_configuration_count_matches_source(spec: FamilySpec) -> None:
    source = count_configurations(read_feature_model(_source_fm(spec)))
    uvl = family_dir(spec) / "family.uvl"
    assert count_uvl_configurations(uvl) == source
    expected = INVENTORY_COUNTS.get((spec.source, spec.label))
    if expected is not None:
        assert source == expected
    if source <= ENUMERATION_LIMIT:
        _, configs = enumerate_uvl_configurations(uvl)
        assert len(configs) == source


# ---------------------------------------------------------------------------------------------
# Dataset decisions D2 (container opposites), D7 (simulator runtime state), D10 (pull-ups)
# ---------------------------------------------------------------------------------------------

ECORE_NS = "{http://www.eclipse.org/emf/2002/Ecore}"
XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"


def _ported_features(spec: FamilySpec) -> tuple[set[str], dict[str, ET.Element]]:
    """Classes declared in the family's Ecore files, and its features by qualified name (carrier classes
    ``<Class>Ext_<k>`` of module extensions count as their target class)."""
    classes: set[str] = set()
    feats: dict[str, ET.Element] = {}
    for f in sorted(family_dir(spec).glob("*.ecore")):
        for c in ET.parse(f).getroot().findall("eClassifiers"):
            name = c.get("name") or ""
            owner = name.split("Ext_")[0] if "Ext_" in name else name
            if "Ext_" not in name:
                classes.add(name)
            for sf in c.findall("eStructuralFeatures"):
                feats[f"{owner}.{sf.get('name')}"] = sf
    return classes, feats


def _source_container_opposites(spec: FamilySpec) -> set[str]:
    """Non-containment references of the upstream metamodels whose eOpposite is a containment."""
    out: set[str] = set()
    for f in (upstream_dir(spec.source) / spec.rel).rglob("*.ecore"):
        if any(p in ("products", "bin") for p in f.parts) or f.name.endswith("_effective.ecore"):
            continue
        refs: dict[str, ET.Element] = {}
        for c in ET.parse(f).getroot().findall("eClassifiers"):
            for sf in c.findall("eStructuralFeatures"):
                refs[f"{c.get('name')}/{sf.get('name')}"] = sf
        for key, sf in refs.items():
            opp = sf.get("eOpposite")
            if opp and sf.get("containment") != "true":
                other = refs.get(opp.split("#//")[-1])
                if other is not None and other.get("containment") == "true":
                    out.add(key.replace("/", "."))
    return out


@pytest.mark.parametrize("spec", FAMILIES, ids=IDS)
def test_container_opposites_dropped(spec: FamilySpec) -> None:
    """D2: the container side of every containment opposite is absent and disclosed."""
    dropped = _source_container_opposites(spec)
    _, feats = _ported_features(spec)
    assert not dropped & set(feats), dropped & set(feats)
    for sf in feats.values():
        assert sf.get("eOpposite") is None
    prov = (family_dir(spec) / "PROVENANCE.md").read_text(encoding="utf-8")
    for q in dropped:
        assert f"`{q} :" in prov and "container side of the containment" in prov, q


def test_container_opposites_expected() -> None:
    expected = {
        ("merlin-examples", "PetriNets"): {"Place.net", "Transition.net"},
        ("merlin-examples", "PetriNetsSimple"): {"Place.net", "Transition.net", "Token.place"},
        ("merlin-tse", "RunningExample"): {"Place.net", "Transition.net", "Token.place"},
        ("merlin-tse", "RoleBasedModelling"): {"Operation.owner", "Attribute.owner", "AbstractRole.model", "AbstractRole.whole"},
        ("merlin-a", "Metamodelling"): {"Clabject.model"},
    }
    found = {(s.source, s.label): _source_container_opposites(s) for s in FAMILIES}
    assert {k: v for k, v in found.items() if v} == expected


RUNTIME_REMOVED: dict[tuple[str, str], tuple[set[str], set[str]]] = {
    # (removed features, removed classes)
    ("capone-pl", "Automata"): ({"Automaton.current", "Automaton.stack"}, {"Stack", "StackElement"}),
    ("capone-pl", "PetriNets"): (
        {f"PetriNet.{r}" for r in ("enabled", "marking_remove", "removing", "marking_add", "adding",
                                   "marked_to_remove", "marked_to_add")},
        {"TokenChanger"},
    ),
    ("capone-pl", "GPL"): ({"Graph.visited", "Graph.visitedWeight"}, {"Visited"}),
    ("capone-pl", "StateMachines"): ({"StateMachine.currents", "StateMachine.currentTime"}, set()),
    ("capone-cs", "StateMachines"): ({"StateMachine.currentTime"}, set()),
}


@pytest.mark.parametrize("spec", FAMILIES, ids=IDS)
def test_runtime_state_removed(spec: FamilySpec) -> None:
    """D7: simulator runtime state is absent from the port and disclosed."""
    feats_removed, classes_removed = RUNTIME_REMOVED.get((spec.source, spec.label), (set(), set()))
    classes, feats = _ported_features(spec)
    assert not feats_removed & set(feats)
    assert not classes_removed & classes
    prov = (family_dir(spec) / "PROVENANCE.md").read_text(encoding="utf-8")
    n = len(feats_removed) + len(classes_removed)
    if n:
        assert f"### Simulator runtime state removed ({n})" in prov
        for q in feats_removed:
            assert f"`{q} :" in prov, q
        for c in classes_removed:
            assert f"class `{c}`" in prov, c
    else:
        assert "Simulator runtime state removed" not in prov


PULL_UPS = {
    ("merlin-a", "Metamodelling"): "ClassifiedElement",
    ("merlin-a", "ProcessModelling"): "Node",
    ("merlin-tse", "ProcessModelling"): "Node",
}


@pytest.mark.parametrize("spec", FAMILIES, ids=IDS)
def test_pulled_up_names_optional(spec: FamilySpec) -> None:
    """D10: the three pulled-up names keep the source's optional multiplicity [0..1], are disclosed, and
    no other family pulls a name up."""
    prov = (family_dir(spec) / "PROVENANCE.md").read_text(encoding="utf-8")
    owner = PULL_UPS.get((spec.source, spec.label))
    if owner is None:
        assert "pulled up" not in prov
        return
    _, feats = _ported_features(spec)
    name = feats[f"{owner}.name"]
    assert name.get("lowerBound", "0") == "0" and name.get("upperBound", "1") == "1"
    assert f"`{owner}.name : EString [0..1]` pulled up" in prov
    assert "stays optional [0..1]" in prov
    base = ET.parse(family_dir(spec) / "base.ecore").getroot()
    cls = next(c for c in base.findall("eClassifiers") if c.get("name") == owner)
    sub_names = [
        c.get("name") for c in base.findall("eClassifiers")
        if f"#//{owner}" in (c.get("eSuperTypes") or "").split() and any(sf.get("name") == "name" for sf in c.findall("eStructuralFeatures"))
    ]  # fmt: skip
    assert not sub_names, sub_names
    assert cls.findall("eStructuralFeatures")[0].get("name") == "name"
