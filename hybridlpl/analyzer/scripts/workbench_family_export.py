"""Export a family to the workbench: manifest, derived constraints, and editor bundles.

The workbench reads ``results/<family>_manifest.json``, ``results/<family>_derived_constraints.json``,
and the product bundles under ``generated-products/<family>/<configuration>/``. This script
writes them with the current analysis (``analyze_product_ecore`` per configuration, the symbolic
derivation for the augmented constraints) and checks that both agree on every configuration.

Usage:
    uv run python -m scripts.workbench_family_export sm_example --generate cfg_a [cfg_b ...]
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import (
    derive_obligations,
    evaluate_compat_outcome,
    export_uvl_constraints,
    solve_compatibility,
    verify_export_equivalence,
)
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from generators.ecore_product_generator import generate_editor_from_derived
from models.paths import ANALYZER, GENERATED, REPO, family_dir

# Kind of definition each field of a core LanguageModule holds (the six tabs of the paper's
# figures; keys and presence invariants count as abstract syntax, Section 4.1)
MODULE_FIELD_KINDS = [
    ("abstractContributions", "abstract_syntax"), ("constraints", "abstract_syntax"),
    ("graphicalFragments", "graphical_syntax"), ("textualFragments", "textual_syntax"),
    ("integrationFragments", "integration"), ("intentions", "design_intention"), ("refinements", "refinement"),
]
KIND_ORDER = ["abstract_syntax", "graphical_syntax", "textual_syntax", "integration", "design_intention", "refinement"]


def positive_features(expr: Any, negated: bool = False) -> set[str]:
    """Features occurring un-negated in a core presence condition (negations pushed inward:
    ``A => B`` negates A; both sides of ``A <=> B`` occur in both polarities)."""
    cn = expr.eClass.name
    if cn == "FeatureRef":
        return set() if negated else {expr.feature.name}
    if cn == "Not":
        return positive_features(expr.operand, not negated)
    if cn in ("And", "Or"):
        return set().union(*(positive_features(o, negated) for o in expr.operands))
    if cn == "Implies":
        return positive_features(expr.left, not negated) | positive_features(expr.right, negated)
    if cn == "Iff":
        return set().union(*(positive_features(e, n) for e in (expr.left, expr.right) for n in (negated, not negated)))
    return set()  # Constant


def condition_text(expr: Any) -> str:
    cn = expr.eClass.name
    if cn == "Constant":
        return "true" if expr.value else "false"
    if cn == "FeatureRef":
        return expr.feature.name
    if cn == "Not":
        return f"!{condition_text(expr.operand)}"
    if cn in ("And", "Or"):
        return f" {'&' if cn == 'And' else '|'} ".join(condition_text(o) for o in expr.operands)
    return f"({condition_text(expr.left)} {'=>' if cn == 'Implies' else '<=>'} {condition_text(expr.right)})"


def feature_definition_kinds(lfam: Any, root_feature: str) -> dict[str, list[dict[str, Any]]]:
    """For each feature, the kinds of the core modules whose presence condition names it positively,
    with those modules and conditions; the base module (condition ``true``) goes to the root feature,
    which every valid configuration selects."""
    modules = [(lfam.baseModule, None)] + [(a.module, a.condition) for a in lfam.activations]
    found: dict[str, dict[str, list[dict[str, str]]]] = {}
    for module, condition in modules:
        if module is None:
            continue
        kinds = {kind for field, kind in MODULE_FIELD_KINDS if len(getattr(module, field))}
        features = {root_feature} if condition is None or condition.eClass.name == "Constant" else positive_features(condition)
        text = "always active" if condition is None or condition.eClass.name == "Constant" else condition_text(condition)
        for feature in features:
            for kind in kinds:
                found.setdefault(feature, {}).setdefault(kind, []).append({"module": module.name, "condition": text})
    return {f: [{"kind": k, "modules": by_kind[k]} for k in KIND_ORDER if k in by_kind] for f, by_kind in found.items()}


def export(family: str, generate: list[str]) -> dict:
    hlpl = family_dir(family) / "family.hlpl"
    uvl = family_dir(family) / "family.uvl"
    reg, lfam, meta = load_hlpl_family(hlpl)
    val = lift_family(reg, lfam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    sinfo = solve_compatibility(cmod, meta["fm_z3"])
    clauses = export_uvl_constraints(reg, cmod, meta["fm_z3"], sinfo, Path(lfam.featureModel.uvlPath))

    results = GENERATED
    products = GENERATED / family
    _, cfgs = enumerate_uvl_configurations(uvl)
    records = []
    counts = {"COMPATIBLE": 0, "INCOMPATIBLE": 0, "UNSUPPORTED": 0, "UNDETERMINED": 0}
    coverage_fail = addressability_only = 0
    for cfg in cfgs:
        fcfg = make_feature_configuration(reg, lfam.featureModel, cfg)
        dlang, ctx = derive_product_direct(reg, lfam, fcfg)
        res = analyze_product_ecore(reg, lfam, dlang, ctx)
        symbolic = evaluate_compat_outcome(cmod, cfg)
        assert res["outcome"] == symbolic, f"{fcfg.id}: product {res['outcome']} != symbolic {symbolic}"
        counts[res["outcome"]] += 1
        coverage_fail += bool(res["coverage"])
        addressability_only += bool(res["addressability"]) and not (
            res["structural"] or res["coverage"] or res["initialization"])
        status = "SKIPPED_INCOMPATIBLE"
        if res["outcome"] == "COMPATIBLE":
            status = "COMPATIBLE_NOT_GENERATED"
            if fcfg.id in generate:
                out = products / fcfg.id
                if out.exists():
                    shutil.rmtree(out)
                generate_editor_from_derived(dlang, out)
                (out / "configuration.json").write_text(json.dumps({
                    "id": fcfg.id, "family_id": family, "outcome": res["outcome"], "features": cfg,
                }, indent=2), encoding="utf-8")
                (out / "product_analysis.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
                status = "GENERATED"
        records.append({
            "config_id": fcfg.id,
            "config": cfg,
            "active_modules": sorted(m.id for m in getattr(dlang, "activeModules", [])),
            "outcome": res["outcome"],
            "structural_issues": res["structural"],
            "coverage_issues": res["coverage"],
            "initialization_issues": res["initialization"],
            "addressability_issues": res["addressability"],
            "undetermined_issues": res["undetermined"],
            "unsupported_issues": res["unsupported"],
            "reasons": res["structural"] + res["coverage"] + res["initialization"] + res["addressability"]
            + res["undetermined"] + res["unsupported"],
            "generation_status": status,
        })
    missing = sorted(set(generate) - {r["config_id"] for r in records if r["generation_status"] == "GENERATED"})
    assert not missing, f"not generated (unknown or incompatible): {missing}"

    manifest = {
        "family_id": family,
        "uvl_path": str(uvl.relative_to(ANALYZER if uvl.is_relative_to(ANALYZER) else REPO)).replace("\\", "/"),
        "flamapy_count": len(cfgs),
        "independent_count": len(cfgs),
        "compatible_count": counts["COMPATIBLE"],
        "coverage_fail_count": coverage_fail,
        "addressability_only_fail_count": addressability_only,
        "incompatible_count": counts["INCOMPATIBLE"],
        "no_product_count": sum(bool(r["structural_issues"]) for r in records),  # composition fails: no product
        "undetermined_count": counts["UNDETERMINED"],
        "unsupported_count": counts["UNSUPPORTED"],
        "feature_kinds": feature_definition_kinds(lfam, next(f.name for f in lfam.featureModel.features if f.isRoot)),
        "records": records,
    }
    try:  # recorded, never blocks the export
        equivalence = json.loads(json.dumps(verify_export_equivalence(meta["fm_z3"], sinfo, clauses), default=str))
    except Exception as exc:  # noqa: BLE001
        equivalence = {"error": repr(exc)}
    derived = {
        "family_id": family,
        "derivation_method": "direct_symbolic_z3",
        "active_obligations_count": len(cmod.obligations),
        "derived_constraints": [{"uvl_constraint": c, "kind": "symbolic_prime_implicant"} for c in clauses],
        "export_equivalence": equivalence,
    }
    (results / f"{family}_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (results / f"{family}_derived_constraints.json").write_text(json.dumps(derived, indent=2), encoding="utf-8")
    return {k: v for k, v in manifest.items() if k != "records"} | {"derived_constraints": clauses}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("family")
    ap.add_argument("--generate", nargs="*", default=[])
    args = ap.parse_args()
    print(json.dumps(export(args.family, args.generate), indent=2))


if __name__ == "__main__":
    main()
