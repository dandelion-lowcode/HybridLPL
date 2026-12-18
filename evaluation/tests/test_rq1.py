"""RQ1 counting implementation: anchored to a hand count and to the source text, and internally consistent."""

from __future__ import annotations

import csv
import json
import re

import pytest
from fixtures.paths import family_dir
from fixtures.running_example_twin import flat_twin

from evaluation.rq1_specification_reuse import CATEGORIES, OUT, measure, reduction


@pytest.fixture(scope="module")
def statemachine():
    return measure("statemachine")


def test_modular_count_matches_hand_count_of_the_state_machine_family(statemachine) -> None:
    # Hand count from examples/statemachine following counting_policy.md.
    expected = dict(
        AS1=3, AS2=1, AS3=4, AS4=2,  # classes; State.name; 2 containments + source/target; unique + lexical
        GR1=1, GR2=1, GR3=1, GR4=5, GR5=3,  # node, edge, label; create/edit/delete node + create/delete edge; 1 + 2 inits
        TX1=2, TX2=1, TX3=2, TX5=4, TX6=2, TX4=0,  # State, Transition; name; two sites; 4 keywords; ID and STRING
        IN1=2, IN2=2, IN3=0,
    )  # fmt: skip
    got = {c: b["modular_full"] for c, b in statemachine["breakdown"].items()}
    assert got == {c: expected.get(c, 0) for c in CATEGORIES}
    assert statemachine["modular_full_keys"] == 36
    # Authored occurrences: terminals referenced in several modules count once per module (the states
    # grammar uses ID and STRING, the transitions grammar ID, the quoted-references module STRING). Step 3
    # removed `restrict node` / `restrict assignment`, whose ID occurrence in the identifier-names module
    # counted before (36 + 3).
    assert statemachine["modular_full"] == 36 + 2


def test_overhead_matches_the_source_text(statemachine) -> None:
    hlpl = (family_dir("statemachine") / "family.hlpl").read_text(encoding="utf-8")
    uvl = (family_dir("statemachine") / "family.uvl").read_text(encoding="utf-8")
    oh = statemachine["overhead_breakdown"]
    assert oh["VO3"] == len(re.findall(r"^activate ", hlpl, re.M))
    assert oh["VO5"] == len(re.findall(r"^\s+(restrict|replace) ", hlpl, re.M))
    assert oh["VO4"] == oh["VO6"] == 0
    assert oh["VO1"] == 6 and oh["VO2"] == len(re.findall(r"=>", uvl)) == 2


def test_hierarchical_running_example_has_the_same_definitions_but_a_larger_feature_model(tmp_path) -> None:
    """Same products and language definitions as its flat twin; only the variability overhead differs."""
    hier, flat = measure("statemachine_hier"), measure("statemachine", flat_twin(tmp_path))
    assert (hier["valid"], hier["compatible"], hier["distinct"]) == (flat["valid"], flat["compatible"], flat["distinct"])
    assert (hier["modular_relevant"], hier["separate"]) == (flat["modular_relevant"], flat["separate"])
    oh = hier["overhead_breakdown"]
    assert oh["VO1"] == 11  # 12 features without the root (Domain, Notation, and ten below them)
    assert oh["VO2"] == 0  # the hierarchy replaces both cross-tree constraints
    assert oh["VO3"] == 6  # authored activations are unchanged
    assert hier["overhead"] == flat["overhead"] + 5 - 2


def test_population_counts_are_ordered_and_reconcile(statemachine) -> None:
    s = statemachine
    assert s["distinct"] <= s["compatible"] <= s["composed"] <= s["valid"] == 36
    assert s["separate"] == sum(b["separate_distinct"] for b in s["breakdown"].values())
    assert sum(p["ld_units"] for p in s["products"]) == s["separate"]
    assert sum(len(p["configurations"]) for p in s["products"]) == s["compatible"]
    assert s["cross_check_mismatches"] == []  # counting rules symmetric between modules and products


def test_reduction_formula_and_undefined_denominator() -> None:
    assert reduction(25, 100) == 0.75
    assert reduction(100, 100) == 0.0
    assert reduction(150, 100) == -0.5  # unfavorable results are kept
    assert reduction(10, 0) is None


def test_extension_adds_the_guard_attribute_to_the_extended_class() -> None:
    guarded = measure("statemachine_guarded")
    assert guarded["modular_full_keys"] == 39  # the extension carrier is not a domain class
    assert guarded["modular_full"] >= guarded["modular_full_keys"]  # authored occurrences are never fewer
    assert guarded["overhead_breakdown"]["VO6"] == 1  # one ExtendClass
    assert guarded["cross_check_mismatches"] == []


@pytest.mark.skipif(not (OUT / "specification_reuse.csv").exists(), reason="run evaluation.rq1_specification_reuse")
def test_artifacts_are_consistent() -> None:
    eq = json.loads((OUT / "product_equivalence.json").read_text(encoding="utf-8"))
    assert all(f["cross_check_mismatches"] == [] for f in eq["families"].values())
    rows = list(csv.DictReader((OUT / "specification_reuse.csv").open(encoding="utf-8")))
    families = {r["family"] for r in rows}
    # the running example is sm_example since step 3 (statemachine_hier in artifacts produced before)
    assert "guarded_workflows_modular" in families and families & {"sm_example", "statemachine_hier"}
    for r in rows:
        assert int(r["distinct"]) <= int(r["compatible"])
        assert float(r["reduction_direct"]) == pytest.approx(1 - int(r["modular_relevant"]) / int(r["separate"]), abs=1e-4)
