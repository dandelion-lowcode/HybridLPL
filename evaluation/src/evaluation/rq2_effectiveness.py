"""RQ2 evidence: per-configuration records and the tables derived from them.

Runs after ``evaluation.audit_semantic_fragment`` (semantic reference outcomes and witnesses), both steps
of ``uv run rq2``. Every count in the tables is computed from the per-configuration records written to
``per_configuration.json``.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from itertools import product as cartesian
from pathlib import Path
from typing import Any

from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import (
    derive_compatibility_model,
    evaluate_compat_outcome,
)
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.direct_derive import (
    composition_errors,
    derive_product_direct,
    make_feature_configuration,
)
from models.ecore_registry import families_released
from models.paths import RESULTS, family_dir

from evaluation import cli

EVIDENCE = RESULTS / "rq2"
AUDIT = RESULTS / "rq2" / "semantic_fragment" / "products.json"
PROJECTION = EVIDENCE / "semantic_projection.json"

# family -> (modeling domain, role in the corpus); the running example replaced statemachine_hier in step 3
CORPUS = {
    "sm_example": ("state machines", "running example"),
    "statemachine_extended": ("state machines", "extension"),
    "statemachine_no_unique": ("state machines", "mutation"),
    "statemachine_nested": ("state machines", "extension (nested variability)"),
    "statemachine_guarded": ("state machines", "extension (domain variability)"),
    "project_workloads": ("project workloads", "original"),
    "guarded_workflows": ("guarded workflows", "original"),
    "guarded_workflows_modular": ("guarded workflows", "extension (modular guards)"),
}
PROPS = ("coverage", "initialization", "addressability")
# names printed in tables instead of family ids
DISPLAY = {"sm_example": "Running example"}


def main(argv: list[str] | None = None) -> None:
    cli.parser(__doc__).parse_args(argv)
    if not AUDIT.exists() or not PROJECTION.exists():
        raise SystemExit("run evaluation.audit_semantic_fragment first")
    records = [r for family in cli.bar(CORPUS, "rq2 records", unit="families") for r in records_for(family)]
    attach_reference(records)
    tables = summarize(records)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "per_configuration.json").write_text(json.dumps(records, indent=1), encoding="utf-8")
    write_csv(EVIDENCE / "family_summary.csv", tables["family"])
    write_csv(EVIDENCE / "property_breakdown.csv", tables["properties"])
    write_csv(EVIDENCE / "property_overlaps.csv", tables["overlaps"])
    write_csv(EVIDENCE / "exact_fragment_summary.csv", tables["exact"])
    (EVIDENCE / "analysis_disagreements.json").write_text(
        json.dumps(dict(count=len(tables["disagreements"]), items=tables["disagreements"]), indent=2), encoding="utf-8")
    for row in tables["family"]:
        print(json.dumps(row))


def records_for(family: str) -> list[dict[str, Any]]:
    """One record per configuration: composition, structural and property findings, both analyses' outcomes."""
    with families_released():
        return _records_for(family)


def _records_for(family: str) -> list[dict[str, Any]]:
    reg, fam, _ = load_hlpl_family(family_dir(family) / "family.hlpl")
    model = derive_compatibility_model(reg, fam)
    _, configs = enumerate_uvl_configurations(Path(fam.featureModel.uvlPath))
    records = []
    for cfg in reg.released(cli.bar(sorted(configs, key=lambda x: json.dumps(x, sort_keys=True)), family,
                                    unit="configurations", leave=False)):  # fmt: skip
        fcfg = make_feature_configuration(reg, fam.featureModel, cfg)  # same ids as the semantic audit
        product, context = derive_product_direct(reg, fam, fcfg)
        conflicts = composition_errors(product)
        report = analyze_product_ecore(reg, fam, product, context)
        structural = [m for m in report["structural"] if m not in conflicts]
        records.append(dict(
            family=family, configuration_id=fcfg.id, selected_features=sorted(k for k, v in cfg.items() if v),
            composition_success=not conflicts, composition_conflicts=conflicts,
            structural_well_formedness=not conflicts and not structural,
            structural_failures=structural,
            coverage_failures=report["coverage"], initialization_failures=report["initialization"],
            addressability_proved_failures=report["addressability"], addressability_undetermined=report["undetermined"],
            unsupported_constructs=report["unsupported"],
            direct_analysis_outcome=report["outcome"], symbolic_analysis_outcome=evaluate_compat_outcome(model, cfg),
            semantic_reference_outcome=None, exact_fragment_membership=report["exact_fragment"],
            exact_fragment_failure_reasons=report["exact_fragment_failure_reasons"], witness_ids=[],
        ))  # fmt: skip
    return records


def attach_reference(records: list[dict[str, Any]]) -> None:
    """Join the semantic reference outcome and witness identifiers from the semantic audit."""
    audit = {(r["family"], r["configuration_id"]): r for r in json.loads(AUDIT.read_text(encoding="utf-8"))}
    witnesses = {
        (p["family"], p["configuration_id"]): p["witness_ids"]
        for p in json.loads(PROJECTION.read_text(encoding="utf-8"))["products"]
    }
    for record in records:
        key = (record["family"], record["configuration_id"])
        core = audit[key].get("core")
        if core is None:
            raise SystemExit(f"{key} was not projected: {audit[key].get('translation_error')}")
        record["semantic_reference_outcome"] = core["outcome"].upper() if core["wellFormed"] else "ILL_FORMED"
        record["exact_fragment_membership"] = bool(core["exact"])
        record["witness_ids"] = witnesses.get(key, [])


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    """The RQ2 tables: one row per family and one for the total."""
    tables: dict[str, list[dict[str, Any]]] = dict(family=[], properties=[], overlaps=[], exact=[], disagreements=[])
    for family in CORPUS:
        tables["disagreements"] += disagreements(family, [r for r in records if r["family"] == family])
    for family, recs in [(f, [r for r in records if r["family"] == f]) for f in CORPUS] + [("TOTAL", records)]:
        tables["family"].append(family_row(family, recs))
        well_formed = [failing(r) for r in recs if r["structural_well_formedness"]]
        tables["properties"].append(property_row(family, recs, well_formed))
        tables["overlaps"] += overlap_rows(family, well_formed)
        tables["exact"].append(exact_row(family, recs))
    return tables


def failing(record: dict[str, Any]) -> tuple[str, ...]:
    flags = {"coverage": record["coverage_failures"], "initialization": record["initialization_failures"],
             "addressability": record["addressability_proved_failures"]}  # fmt: skip
    return tuple(p for p in PROPS if flags[p])


def disagrees_with_symbolic(record: dict[str, Any]) -> bool:
    return record["direct_analysis_outcome"] != record["symbolic_analysis_outcome"]


def disagrees_with_reference(record: dict[str, Any]) -> bool:
    return record["structural_well_formedness"] and record["direct_analysis_outcome"] != record["semantic_reference_outcome"]


def disagreements(family: str, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    def item(r: dict[str, Any], kind: str, other: str) -> dict[str, Any]:
        return dict(family=family, configuration_id=r["configuration_id"], kind=kind,
                    direct=r["direct_analysis_outcome"], other=r[other])  # fmt: skip

    return ([item(r, "direct-vs-symbolic", "symbolic_analysis_outcome") for r in records if disagrees_with_symbolic(r)]
            + [item(r, "prototype-vs-semantic-reference", "semantic_reference_outcome")
               for r in records if disagrees_with_reference(r)])  # fmt: skip


def family_row(family: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    outcomes = Counter(r["direct_analysis_outcome"] for r in records)
    domain, role = CORPUS.get(family, ("", ""))
    return dict(
        family=family, display=DISPLAY.get(family, family), domain=domain, role=role,
        valid=len(records), composition_failures=sum(not r["composition_success"] for r in records),
        structural_failures=sum(1 for r in records if r["composition_success"] and not r["structural_well_formedness"]),
        well_formed=sum(1 for r in records if r["structural_well_formedness"]),
        exact_fragment=sum(r["exact_fragment_membership"] for r in records),
        compatible=outcomes["COMPATIBLE"], incompatible=outcomes["INCOMPATIBLE"],
        undetermined=outcomes["UNDETERMINED"], unsupported=outcomes["UNSUPPORTED"],
        direct_vs_symbolic_disagreements=sum(map(disagrees_with_symbolic, records)),
        prototype_vs_reference_disagreements=sum(map(disagrees_with_reference, records)),
        witness_bearing_configurations=sum(1 for r in records if r["witness_ids"]),
        validated_witnesses=sum(len(r["witness_ids"]) for r in records),
    )  # fmt: skip


def property_row(family: str, records: list[dict[str, Any]], failures: list[tuple[str, ...]]) -> dict[str, Any]:
    """Property-specific effectiveness over the structurally well-formed population (``failures``)."""

    def only(p: str) -> int:
        return sum(1 for f in failures if f == (p,))

    return dict(
        family=family, population_well_formed=len(failures),
        coverage_fail=sum("coverage" in f for f in failures),
        initialization_fail=sum("initialization" in f for f in failures),
        addressability_established_fail=sum("addressability" in f for f in failures),
        addressability_undetermined=sum(1 for r in records if r["structural_well_formedness"]
                                        and r["addressability_undetermined"] and not r["addressability_proved_failures"]),
        multiple_properties=sum(len(f) > 1 for f in failures), only_coverage=only("coverage"),
        only_initialization=only("initialization"), only_addressability=only("addressability"),
        no_property_failure=sum(1 for f in failures if not f),
    )  # fmt: skip


def overlap_rows(family: str, failures: list[tuple[str, ...]]) -> list[dict[str, Any]]:
    rows = []
    for combination in cartesian((False, True), repeat=3):
        if any(combination):
            key = tuple(p for p, on in zip(PROPS, combination, strict=True) if on)
            rows.append(dict(family=family, failing_properties="+".join(key),
                             configurations=sum(1 for f in failures if f == key)))  # fmt: skip
    return rows


def exact_row(family: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    reasons = Counter(
        "structural failure" if not r["structural_well_formedness"] else r["exact_fragment_failure_reasons"][0]
        for r in records if not r["exact_fragment_membership"]
    )  # fmt: skip
    exact = sum(r["exact_fragment_membership"] for r in records)
    return dict(family=family, valid=len(records), exact=exact, outside=len(records) - exact,
                outside_reasons=json.dumps(dict(reasons), sort_keys=True))


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
