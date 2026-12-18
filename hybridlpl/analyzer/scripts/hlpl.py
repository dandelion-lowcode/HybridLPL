"""V7 HLPL user-facing CLI (check, analyze, derive, evaluate).

Usage:
    uv run python -m scripts.hlpl check examples/statemachine/family.hlpl
    uv run python -m scripts.hlpl analyze examples/statemachine/family.hlpl --out out/statemachine/analysis/
    uv run python -m scripts.hlpl derive examples/statemachine/family.hlpl --config cfg.json --out out/product/
    uv run python -m scripts.hlpl evaluate --all --out results/v7/
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import z3
import z3.z3util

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
from authoring.uvl_importer import enumerate_uvl_configurations, import_uvl_to_ecore
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from generators.ecore_product_generator import generate_editor_from_derived
from models.ecore_registry import MetamodelRegistry
from models.ecore_utils import require_epackage
from models.paths import ANALYZER, local_families
from models.typed import DerivedLanguage


def cmd_check(hlpl_path: Path) -> int:
    reg, lfam, _ = load_hlpl_family(hlpl_path)
    print(
        f"CHECK_OK: family={lfam.name} modules={len(lfam.modules)} activations={len(lfam.activations)}"
    )
    return 0


def cmd_analyze(hlpl_path: Path, out_dir: Path) -> int:
    reg, lfam, meta = load_hlpl_family(hlpl_path)
    val = lift_family(reg, lfam)
    cap, cap_meta = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    sinfo = solve_compatibility(cmod, meta["fm_z3"])
    uvl_clauses = export_uvl_constraints(
        reg, cmod, meta["fm_z3"], sinfo, Path(lfam.featureModel.uvlPath)
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    reg.save_analysis_bundle(out_dir, lfam, val=val, cap=cap, cmod=cmod)

    orig_uvl = Path(lfam.featureModel.uvlPath).read_text(encoding="utf-8").rstrip()
    aug_lines = [orig_uvl, ""]
    if "\nconstraints" not in orig_uvl and not orig_uvl.startswith("constraints"):
        aug_lines.append("constraints")
    aug_lines.append("// --- V7 Symbolic Derived Compatibility Constraints ---")
    for cl in uvl_clauses:
        aug_lines.append(f"    {cl}")
    (out_dir / "augmented.uvl").write_text(
        "\n".join(aug_lines) + "\n", encoding="utf-8"
    )

    summary = {
        "family": lfam.name,
        "obligations": len(cmod.obligations),
        "outcome_sat": sinfo["sat"],
        "derived_uvl_clauses": uvl_clauses,
        "export_equivalence": verify_export_equivalence(meta["fm_z3"], sinfo, uvl_clauses),
        "emitted_uvl_equivalence": verify_emitted_uvl(meta["fm_z3"], sinfo, out_dir / "augmented.uvl"),
    }
    (out_dir / "analysis_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    return 0


def verify_emitted_uvl(fm_z3: z3.BoolRef, sinfo: dict, uvl_path: Path) -> dict:
    """Re-import the emitted augmented UVL with the normal importer and prove that it denotes
    exactly F and not the exclusion target. An ``unknown`` solver answer is not a proof."""
    reg = MetamodelRegistry()
    pool = reg.create("variability", "ExpressionPool", id="pool_emitted")
    _, _, aug_z3 = import_uvl_to_ecore(reg, uvl_path, pool)

    def over_features(expr: z3.BoolRef) -> z3.BoolRef:  # project auxiliary encoding variables away
        aux = sorted({str(v): v for v in z3.z3util.get_vars(expr) if str(v).startswith("__aux_")}.items())
        return z3.Exists([v for _, v in aux], expr) if aux else expr

    target = z3.And(over_features(fm_z3), z3.Not(sinfo["z3_by_out"]["EXCLUDED"]))
    solver = z3.Solver()
    solver.add(z3.Xor(over_features(aug_z3), target))
    status = str(solver.check())
    return {"xor_check": status, "equivalent": status == "unsat"}


def configuration_violations(fm_z3: z3.BoolRef, feature_names: list[str], cfg_map: dict) -> list[str]:
    """Why a feature assignment is not a valid configuration of the feature model (empty if valid)."""
    missing = sorted(set(feature_names) - set(cfg_map))
    if missing:
        return [f"configuration does not assign {missing}"]
    solver = z3.Solver()
    solver.add(fm_z3, *[z3.Bool(n) == z3.BoolVal(bool(cfg_map[n])) for n in feature_names])
    status = solver.check()
    if status == z3.sat:
        return []
    return ["configuration violates the feature model" if status == z3.unsat else f"solver returned {status}"]


def cmd_derive(
    hlpl_path: Path, cfg_path: Path, out_dir: Path, generate: bool = False
) -> int:
    reg, lfam, meta = load_hlpl_family(hlpl_path)
    cfg_map = json.loads(cfg_path.read_text(encoding="utf-8"))
    problems = configuration_violations(meta["fm_z3"], [f.name for f in lfam.featureModel.features], cfg_map)
    if problems:
        print(f"INVALID_CONFIGURATION: {'; '.join(problems)}", file=sys.stderr)
        return 2
    fcfg = make_feature_configuration(reg, lfam.featureModel, cfg_map)
    dlang, ctx = derive_product_direct(reg, lfam, fcfg)
    res = analyze_product_ecore(reg, lfam, dlang, ctx)

    out_dir.mkdir(parents=True, exist_ok=True)
    reg.save_analysis_bundle(out_dir, lfam)
    reg.save_xmi(fcfg, out_dir / "configuration.xmi")
    if dlang.productPackage is not None:
        reg.save_xmi(dlang.productPackage, out_dir / "product.ecore")
    reg.save_xmi(dlang, out_dir / "derived.xmi")
    (out_dir / "product_analysis.json").write_text(
        json.dumps(res, indent=2), encoding="utf-8"
    )
    if generate:
        gen_res = generate_editor_from_derived(dlang, out_dir)
        print(f"GENERATED: {json.dumps(gen_res)}")
    print(f"DERIVED: outcome={res['outcome']} out={out_dir}")
    return 0


def cmd_generate(derived_xmi: Path, out_dir: Path, allow_invalid: bool = False) -> int:
    reg = MetamodelRegistry()
    src_dir = derived_xmi.parent
    for ep in sorted(src_dir.glob("*.ecore")):
        pkg = require_epackage(reg.load_xmi(ep))
        reg.register_package(pkg)
    dlang = reg.load_xmi_as(derived_xmi, DerivedLanguage)
    gen_res = generate_editor_from_derived(dlang, out_dir, allow_invalid=allow_invalid)
    print(json.dumps(gen_res, indent=2))
    return 0


def cmd_evaluate_all(out_dir: Path) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    report = []
    for hlpl_p in [d / "family.hlpl" for d in local_families()]:
        fam = hlpl_p.parent.name
        reg, lfam, meta = load_hlpl_family(hlpl_p)
        val = lift_family(reg, lfam)
        cap, cap_meta = derive_guarded_capabilities(reg, val)
        cmod = derive_obligations(reg, val, cap)
        sinfo = solve_compatibility(cmod, meta["fm_z3"])
        _, cfgs = enumerate_uvl_configurations(hlpl_p.parent / "family.uvl")
        dis = 0
        counts = {
            "COMPATIBLE": 0,
            "INCOMPATIBLE": 0,
            "UNSUPPORTED": 0,
            "UNDETERMINED": 0,
        }
        for c in cfgs:
            fcfg = make_feature_configuration(reg, lfam.featureModel, c)
            dlang, ctx = derive_product_direct(reg, lfam, fcfg)
            p_res = analyze_product_ecore(reg, None, dlang)
            s_out = evaluate_compat_outcome(cmod, c)
            counts[p_res["outcome"]] += 1
            if p_res["outcome"] != s_out:
                dis += 1
        assert dis == 0, f"Disagreement in {fam}: {dis}"
        row = {
            "family": fam,
            "total": len(cfgs),
            "counts": counts,
            "obligations": len(cmod.obligations),
            "disagreements": dis,
        }
        report.append(row)
        print(json.dumps(row))
    (out_dir / "evaluation_summary.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="hlpl")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_chk = sub.add_parser("check")
    p_chk.add_argument("family_hlpl", type=Path)

    p_ana = sub.add_parser("analyze")
    p_ana.add_argument("family_hlpl", type=Path)
    p_ana.add_argument("--out", type=Path, required=True)

    p_drv = sub.add_parser("derive")
    p_drv.add_argument("family_hlpl", type=Path)
    p_drv.add_argument("--config", type=Path, required=True)
    p_drv.add_argument("--out", type=Path, required=True)
    p_drv.add_argument("--generate", action="store_true")

    p_gen = sub.add_parser("generate")
    p_gen.add_argument("derived_xmi", type=Path)
    p_gen.add_argument("--out", type=Path, required=True)
    p_gen.add_argument("--allow-invalid", action="store_true")

    p_ev = sub.add_parser("evaluate")
    p_ev.add_argument("--all", action="store_true")
    p_ev.add_argument("--out", type=Path, required=True)

    args = ap.parse_args()
    if args.cmd == "check":
        return cmd_check(
            args.family_hlpl
            if args.family_hlpl.is_absolute()
            else ANALYZER / args.family_hlpl
        )
    if args.cmd == "analyze":
        return cmd_analyze(
            args.family_hlpl
            if args.family_hlpl.is_absolute()
            else ANALYZER / args.family_hlpl,
            args.out,
        )
    if args.cmd == "derive":
        return cmd_derive(
            args.family_hlpl
            if args.family_hlpl.is_absolute()
            else ANALYZER / args.family_hlpl,
            args.config,
            args.out,
            generate=args.generate,
        )
    if args.cmd == "generate":
        return cmd_generate(
            args.derived_xmi, args.out, allow_invalid=args.allow_invalid
        )
    if args.cmd == "evaluate":
        return cmd_evaluate_all(args.out)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
