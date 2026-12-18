"""Corpus port, phase 2: generated default notations of the 28 published language product lines.

Every published family (``datasets/<dataset>/<family>/family/``) is in sync with its generator (``scripts/generate_notations.py``),
loads (``load_hlpl_family``), lifts (``lift_family``), carries the global notation features, derives
products, and the product and symbolic analyses agree on its configurations: all of them when there are at
most 200, otherwise a fixed seeded sample of 200.
"""

from __future__ import annotations

import os
from functools import cache
from pathlib import Path

import pytest

from authoring.hlpl_parser import load_hlpl_family
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from models.ecore_registry import families_released
from scripts.generate_notations import (
    NOTATION_FEATURES,
    DATASETS,
    SAMPLE_SIZE,
    analyze_sample,
    generate_all,
    out_dir,
    sample_configurations,
)
from scripts.port_corpus import FAMILIES, FamilySpec

IDS = [f"{s.source}/{s.label}" for s in FAMILIES]

# Product and symbolic analyses agree on every family. The phase-1 domain inconsistencies of MERLIN GPL (a
# supertype absent from some products) and Merlin-A ClassDiagrams (a reference target absent from some products)
# are reported by both analyzers: the symbolic analysis mirrors the derivation's structural failures for inactive
# supertypes and reference targets (analysis/ecore_symbolic_analyzer.py), so no family is excluded here.
AGREEMENT_PARAMS = [pytest.param(s, id=i) for s, i in zip(FAMILIES, IDS, strict=True)]


@cache
def _generated() -> dict[tuple[str, str], dict[str, str]]:
    return generate_all(write=False)


def test_all_28_families_generated() -> None:
    assert len(FAMILIES) == 28
    for spec in FAMILIES:
        for name in ("family.hlpl", "family.uvl", "base.ecore", "PROVENANCE.md", "NOTATIONS.md"):
            assert (out_dir(spec) / name).is_file(), (spec, name)
    assert (DATASETS / "NOTATIONS.md").read_text(encoding="utf-8") == _generated()[("", "README")]["README.md"]


@pytest.mark.parametrize("spec", FAMILIES, ids=IDS)
def test_generated_files_in_sync(spec: FamilySpec) -> None:
    """The committed directory is exactly what the generator produces from the phase-1 family."""
    files = _generated()[(spec.source, spec.label)]
    assert {p.name for p in out_dir(spec).iterdir()} == set(files)
    for name, text in files.items():
        assert (out_dir(spec) / name).read_text(encoding="utf-8") == text, name


# About 20 s per family on a laptop (9 minutes for the 28); the evaluation loads, lifts, and derives every family
# (results/corpus). Run with HLPL_SLOW_TESTS=1.
@pytest.mark.skipif(not os.environ.get("HLPL_SLOW_TESTS"), reason="slow: set HLPL_SLOW_TESTS=1")
@pytest.mark.parametrize("spec", FAMILIES, ids=IDS)
def test_family_loads_lifts_and_derives(spec: FamilySpec) -> None:
    with families_released():
        _loads_lifts_and_derives(spec)


def _loads_lifts_and_derives(spec: FamilySpec) -> None:
    reg, lfam, meta = load_hlpl_family(out_dir(spec) / "family.hlpl")
    assert set(NOTATION_FEATURES) <= set(meta["feature_map"])
    val = lift_family(reg, lfam)
    assert len(val.declarations) > 0
    cfgs, _ = sample_configurations(out_dir(spec), meta["fm_z3"], sorted(meta["feature_map"]), n=3)
    assert cfgs
    for i, cfg in reg.released(enumerate(cfgs[:3])):
        assert cfg["Notation"] and (cfg["GraphicalCore"] or cfg["TextualCore"])
        assert not cfg["QuotedReferences"] or cfg["TextualCore"]
        dlang, _ = derive_product_direct(reg, lfam, make_feature_configuration(reg, lfam.featureModel, cfg, cfg_id=f"d{i}"))
        assert dlang.productPackage is not None


def test_sample_is_seeded_and_distinct() -> None:
    path = out_dir(FAMILIES[0])
    _, _, meta = load_hlpl_family(path / "family.hlpl")
    feats = sorted(meta["feature_map"])
    a, exhaustive = sample_configurations(path, meta["fm_z3"], feats)
    b, _ = sample_configurations(path, meta["fm_z3"], feats)
    assert not exhaustive and a == b and len(a) == SAMPLE_SIZE
    assert len({tuple(sorted(c.items())) for c in a}) == SAMPLE_SIZE


# Hours on a laptop (both analyzers on up to 200 configurations of each of the 28 families); the evaluation
# compares them on every configuration (results/corpus). Run with HLPL_SLOW_TESTS=1.
@pytest.mark.skipif(not os.environ.get("HLPL_SLOW_TESTS"), reason="slow: set HLPL_SLOW_TESTS=1")
@pytest.mark.parametrize("spec", AGREEMENT_PARAMS)
def test_analyzers_agree(spec: FamilySpec) -> None:
    res = analyze_sample(Path(out_dir(spec)))
    assert res["configurations"] > 0
    assert res["configurations"] <= SAMPLE_SIZE if res["exhaustive"] else res["configurations"] == SAMPLE_SIZE
    assert res["disagreements"] == [], res["disagreements"][:3]


LIMIT_KINDS = {"mandatory_reference", "no_input_domain", "too_many_extensions", "no_graphical_mapping",
               "unlabeled_attribute", "top_level_object", "adaptation"}  # fmt: skip


@pytest.mark.parametrize("spec", FAMILIES, ids=IDS)
def test_limits_are_well_formed(spec: FamilySpec) -> None:
    """limits.json lists what the generated notations cannot do, by class, feature, and kind (hand-adapted
    notations add a note)."""
    import json

    entries = json.loads((out_dir(spec) / "limits.json").read_text(encoding="utf-8"))
    for e in entries:
        assert {"class", "feature", "kind"} <= set(e) <= {"class", "feature", "kind", "note"}, e  # note: adapted only
        assert e["kind"] in LIMIT_KINDS, e


def test_top_level_object_limit() -> None:
    """MERLIN Graph: `Graph` is mapped only inside `CompositeNode.subGraph`, yet it is a top-level object in some
    products; node mappings need a containment, so its graphical coverage there is a limit of the notation."""
    import json

    spec = next(s for s in FAMILIES if (s.source, s.label) == ("merlin-examples", "Graph"))
    entries = json.loads((out_dir(spec) / "limits.json").read_text(encoding="utf-8"))
    assert {"class": "Graph", "feature": None, "kind": "top_level_object"} in entries
