"""Every RQ2 table must reconcile with the per-configuration records it is derived from."""

from __future__ import annotations

import csv
import json

import pytest
from fixtures.paths import RESULTS

EVIDENCE = RESULTS / "rq2"
pytestmark = pytest.mark.skipif(not (EVIDENCE / "per_configuration.json").exists(), reason="run evaluation.rq2_effectiveness")


@pytest.fixture(scope="module")
def data():
    records = json.loads((EVIDENCE / "per_configuration.json").read_text(encoding="utf-8"))
    rows = lambda n: list(csv.DictReader((EVIDENCE / n).open(encoding="utf-8")))  # noqa: E731
    return records, rows("family_summary.csv"), rows("property_breakdown.csv"), rows("property_overlaps.csv"), rows("exact_fragment_summary.csv")


def test_records_are_unique_and_complete(data) -> None:
    records, fam_rows, *_ = data
    keys = {(r["family"], r["configuration_id"]) for r in records}
    total = next(int(r["valid"]) for r in fam_rows if r["family"] == "TOTAL")
    assert len(keys) == len(records) == total > 0  # one record per valid configuration of the constructed families
    required = {"family", "configuration_id", "selected_features", "composition_success", "composition_conflicts",
                "structural_well_formedness", "structural_failures", "coverage_failures", "initialization_failures",
                "addressability_proved_failures", "addressability_undetermined", "unsupported_constructs",
                "direct_analysis_outcome", "symbolic_analysis_outcome", "semantic_reference_outcome",
                "exact_fragment_membership", "exact_fragment_failure_reasons", "witness_ids"}  # fmt: skip
    assert all(required <= r.keys() for r in records)


def test_family_summary_reconciles_with_records(data) -> None:
    records, fam_rows, *_ = data
    for row in fam_rows:
        recs = [r for r in records if row["family"] in ("TOTAL", r["family"])]
        n = lambda pred: sum(1 for r in recs if pred(r))  # noqa: E731
        assert int(row["valid"]) == len(recs)
        outcome = lambda o: n(lambda r: r["direct_analysis_outcome"] == o)  # noqa: E731
        assert sum(int(row[k]) for k in ("compatible", "incompatible", "undetermined", "unsupported")) == len(recs)
        assert int(row["compatible"]) == outcome("COMPATIBLE") and int(row["incompatible"]) == outcome("INCOMPATIBLE")
        assert int(row["well_formed"]) + int(row["composition_failures"]) + int(row["structural_failures"]) == len(recs)
        assert int(row["exact_fragment"]) == n(lambda r: r["exact_fragment_membership"])
        assert int(row["validated_witnesses"]) == sum(len(r["witness_ids"]) for r in recs)
        assert int(row["witness_bearing_configurations"]) == n(lambda r: r["witness_ids"])
        assert int(row["direct_vs_symbolic_disagreements"]) == n(lambda r: r["direct_analysis_outcome"] != r["symbolic_analysis_outcome"])
    total = next(r for r in fam_rows if r["family"] == "TOTAL")
    assert sum(int(r["valid"]) for r in fam_rows if r["family"] != "TOTAL") == int(total["valid"])


def test_ill_formed_products_have_no_invented_compatibility_findings(data) -> None:
    """A product that cannot be composed or is structurally ill-formed is always INCOMPATIBLE."""
    records, *_ = data
    for r in records:
        if not r["structural_well_formedness"]:
            assert r["direct_analysis_outcome"] in ("INCOMPATIBLE", "UNSUPPORTED"), r["configuration_id"]
            assert r["semantic_reference_outcome"] in ("ILL_FORMED", None) or r["direct_analysis_outcome"] != "COMPATIBLE"


def test_property_counts_and_overlaps_reconcile(data) -> None:
    records, _, props, overlaps, _ = data
    for row in props:
        wf = [r for r in records if r["structural_well_formedness"] and row["family"] in ("TOTAL", r["family"])]
        assert int(row["population_well_formed"]) == len(wf)
        o = [x for x in overlaps if x["family"] == row["family"]]
        assert sum(int(x["configurations"]) for x in o) + int(row["no_property_failure"]) == len(wf)
        cov = sum(int(x["configurations"]) for x in o if "coverage" in x["failing_properties"])
        assert cov == int(row["coverage_fail"]) == sum(1 for r in wf if r["coverage_failures"])
        single = {k: next(int(x["configurations"]) for x in o if x["failing_properties"] == k) for k in ("coverage", "initialization", "addressability")}
        assert single["coverage"] == int(row["only_coverage"])
        assert single["initialization"] == int(row["only_initialization"])
        assert single["addressability"] == int(row["only_addressability"])
        assert int(row["multiple_properties"]) == sum(int(x["configurations"]) for x in o if "+" in x["failing_properties"])


def test_agreement_claims_are_explained_not_assumed(data) -> None:
    records, *_ = data
    disagreements = json.loads((EVIDENCE / "analysis_disagreements.json").read_text(encoding="utf-8"))
    ref = [r for r in records if r["structural_well_formedness"] and r["direct_analysis_outcome"] != r["semantic_reference_outcome"]]
    sym = [r for r in records if r["direct_analysis_outcome"] != r["symbolic_analysis_outcome"]]
    assert disagreements["count"] == len(ref) + len(sym)
    # a semantic exact-fragment product never carries an undetermined outcome
    assert not [r for r in records if r["exact_fragment_membership"] and r["direct_analysis_outcome"] == "UNDETERMINED"]


def test_witnesses_exist_only_where_an_addressability_failure_is_established(data) -> None:
    records, *_ = data
    for r in records:
        if r["witness_ids"]:
            # a witness refutes addressability in a realizable schema; it does not need a well-formed notation
            assert r["addressability_proved_failures"]
            assert not any("realizable" in x for x in r["exact_fragment_failure_reasons"])
            # outside the exact fragment, the only reason is a structural failure (redundant evidence)
            assert r["exact_fragment_membership"] or not r["structural_well_formedness"], r["configuration_id"]
    manifest = {w["id"] for w in json.loads((EVIDENCE / "witness_manifest.json").read_text(encoding="utf-8"))}
    assert manifest == {w for r in records for w in r["witness_ids"]}
