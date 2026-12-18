"""V9 Ecore scalability benchmarks: ParametricHybrid (O(k)) & SharedCoupledHybrid (O(k^2))."""

from __future__ import annotations

import json
import statistics
import tempfile
import time
import tracemalloc
from pathlib import Path
from typing import Any, cast

import z3
from pyecore.ecore import EAttribute, EClass, EPackage, EReference, EString
from pyecore.resources import URI

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import (
    derive_obligations,
    export_uvl_constraints,
    solve_compatibility,
)
from authoring.langium_importer import PREDEFINED_TERMINALS
from authoring.uvl_importer import (
    ExpressionBuilder,
    enumerate_uvl_configurations,
    eval_bexpr,
    import_uvl_to_ecore,
)
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from models.ecore_registry import MetamodelRegistry
from models.paths import ANALYZER


def _add_base_mod(
    reg: MetamodelRegistry,
    lfam: Any,
    root_c: EClass,
    classes: list[EClass],
    eb: ExpressionBuilder,
) -> Any:
    mod_base = reg.create("family", "LanguageModule", id="m_base", name="m_base")
    cc = reg.create("family", "ClassifierContribution", id="cc_base")
    cc.classifiers.extend(classes)
    mod_base.abstractContributions.append(cc)
    lfam.baseModule = mod_base
    lfam.modules.append(mod_base)
    lfam.activations.append(
        reg.create(
            "family",
            "ModuleActivation",
            id="act_base",
            module=mod_base,
            condition=eb.const(True),
        )
    )
    return mod_base


def build_ecore_parametric_family(
    k: int, tmp_dir: Path
) -> tuple[MetamodelRegistry, Any, Any, Path]:
    reg = MetamodelRegistry()
    pairs = k // 2
    uvl_lines = ["features", "    ParamRoot", "        optional"]
    for j in range(1, pairs + 1):
        uvl_lines.extend([f"            D_{j}", f"            R_{j}"])
    uvl_path = tmp_dir / f"param_v9_{k}.uvl"
    uvl_path.write_text("\n".join(uvl_lines) + "\n", encoding="utf-8")

    pkg = EPackage(
        f"param_v9_{k}", nsURI=f"https://hlpl.org/bench/param/{k}", nsPrefix=f"pm{k}"
    )
    root_c = EClass("ParamRoot")
    pkg.eClassifiers.append(root_c)
    all_classes: list[EClass] = [root_c]
    pair_objs: list[tuple[EClass, EAttribute, EReference]] = []
    for j in range(1, pairs + 1):
        cls = EClass(f"C_{j}")
        attr = EAttribute("name", EString, lower=1, upper=1)
        cls.eStructuralFeatures.append(attr)
        cref = EReference(f"c_{j}s", cls, containment=True, lower=0, upper=-1)
        root_c.eStructuralFeatures.append(cref)
        pkg.eClassifiers.append(cls)
        all_classes.append(cls)
        pair_objs.append((cls, attr, cref))

    reg.register_package(pkg)
    res = reg.rs.create_resource(URI(str(tmp_dir / f"param_v9_{k}.ecore")))
    res.append(pkg)
    res.save()

    pool = reg.create("variability", "ExpressionPool", id=f"pool_p_{k}")
    fm, feat_map, fm_z3 = import_uvl_to_ecore(reg, uvl_path, pool)
    eb = ExpressionBuilder(reg, pool, feat_map)
    lfam = reg.create(
        "family",
        "LanguageFamily",
        id=f"fam_param_{k}",
        name=f"ParametricHybrid_{k}",
        featureModel=fm,
        expressionPool=pool,
    )
    _add_base_mod(reg, lfam, root_c, all_classes, eb)
    LexDom = reg.cls("constraints", "LexicalDomain")

    for j, (cls, attr, cref) in enumerate(pair_objs, start=1):
        md = reg.create("family", "LanguageModule", id=f"m_d_{j}", name=f"m_d_{j}")
        md.intentions.append(
            reg.create(
                "constraints",
                "ConstructionRequirement",
                id=f"creq_{j}",
                domainClass=cls,
            )
        )
        md.constraints.append(
            reg.create(
                "constraints",
                "LexicalDomainConstraint",
                id=f"lex_{j}",
                attribute=attr,
                domain=LexDom.ID,
            )
        )
        lfam.modules.append(md)
        lfam.activations.append(
            reg.create(
                "family",
                "ModuleActivation",
                id=f"act_d_{j}",
                module=md,
                condition=eb.feat(f"D_{j}"),
            )
        )

        mr = reg.create("family", "LanguageModule", id=f"m_r_{j}", name=f"m_r_{j}")
        gf = reg.create("graphical", "GraphicalFragment", id=f"gf_{j}", name=f"gf_{j}")
        nm = reg.create(
            "graphical",
            "NodeMapping",
            id=f"node_{j}",
            domainClass=cls,
            containment=cref,
        )
        nm.labels.append(
            reg.create("graphical", "LabelMapping", id=f"lbl_{j}", attribute=attr)
        )
        gf.mappings.append(nm)
        cn = reg.create("graphical", "CreateNode", id=f"create_node_{j}", mapping=nm)
        InSrc = reg.cls("graphical", "InputSourceKind")
        ib = reg.create("graphical", "InputBinding", id=f"ib_{j}", domain=LexDom.STRING)
        cn.initializations.append(
            reg.create(
                "graphical",
                "InitializationBinding",
                id=f"ini_{j}",
                feature=attr,
                sourceKind=InSrc.INPUT,
                inputBinding=ib,
            )
        )
        gf.tools.append(cn)
        mr.graphicalFragments.append(gf)
        lfam.modules.append(mr)
        lfam.activations.append(
            reg.create(
                "family",
                "ModuleActivation",
                id=f"act_r_{j}",
                module=mr,
                condition=eb.feat(f"R_{j}"),
            )
        )

    return reg, lfam, fm_z3, uvl_path


def build_ecore_shared_coupled_family(
    k: int, tmp_dir: Path
) -> tuple[MetamodelRegistry, Any, Any, Path]:
    """O(k^2) coupled benchmark: shared naming/quoting + k-2 item reference modules."""
    n_items = max(2, k - 2)
    uvl_lines = [
        "features",
        "    CoupledRoot",
        "        optional",
        "            IdentifierNames",
        "            QuotedRefs",
    ]
    for j in range(1, n_items + 1):
        uvl_lines.append(f"            Item_{j}")
    uvl_path = tmp_dir / f"coupled_v9_{k}.uvl"
    uvl_path.write_text("\n".join(uvl_lines) + "\n", encoding="utf-8")

    pkg = EPackage(
        f"coupled_v9_{k}",
        nsURI=f"https://hlpl.org/bench/coupled/{k}",
        nsPrefix=f"cp{k}",
    )
    root_c = EClass("CoupledRoot")
    target_c = EClass("Target")
    t_name = EAttribute("name", EString, lower=1, upper=1)
    target_c.eStructuralFeatures.append(t_name)
    t_cref = EReference("targets", target_c, containment=True, lower=0, upper=-1)
    root_c.eStructuralFeatures.append(t_cref)
    pkg.eClassifiers.extend([root_c, target_c])

    all_classes: list[EClass] = [root_c, target_c]
    items: list[tuple[EClass, EReference, EReference]] = []
    for j in range(1, n_items + 1):
        ic = EClass(f"Item_{j}")
        iref = EReference("refTarget", target_c, containment=False, lower=1, upper=1)
        ic.eStructuralFeatures.append(iref)
        icref = EReference(f"item_{j}s", ic, containment=True, lower=0, upper=-1)
        root_c.eStructuralFeatures.append(icref)
        pkg.eClassifiers.append(ic)
        all_classes.append(ic)
        items.append((ic, iref, icref))

    reg = MetamodelRegistry()
    reg.register_package(pkg)
    res = reg.rs.create_resource(URI(str(tmp_dir / f"coupled_v9_{k}.ecore")))
    res.append(pkg)
    res.save()

    pool = reg.create("variability", "ExpressionPool", id=f"pool_c_{k}")
    fm, feat_map, fm_z3 = import_uvl_to_ecore(reg, uvl_path, pool)
    eb = ExpressionBuilder(reg, pool, feat_map)
    lfam = reg.create(
        "family",
        "LanguageFamily",
        id=f"fam_coupled_{k}",
        name=f"SharedCoupledHybrid_{k}",
        featureModel=fm,
        expressionPool=pool,
    )
    mod_base = _add_base_mod(reg, lfam, root_c, all_classes, eb)
    LexDom = reg.cls("constraints", "LexicalDomain")
    AddrMode = reg.cls("constraints", "AddressabilityMode")
    AttKind = reg.cls("integration", "AttachmentKind")

    # Shared Target graphical mapping & uniqueness
    gf_base = reg.create("graphical", "GraphicalFragment", id="gf_base", name="gf_base")
    nm_t = reg.create(
        "graphical",
        "NodeMapping",
        id="node_target",
        domainClass=target_c,
        containment=t_cref,
    )
    nm_t.labels.append(
        reg.create("graphical", "LabelMapping", id="lbl_t", attribute=t_name)
    )
    gf_base.mappings.append(nm_t)
    mod_base.graphicalFragments.append(gf_base)
    InSrc = reg.cls("graphical", "InputSourceKind")
    cn_t = reg.create("graphical", "CreateNode", id="create_target", mapping=nm_t)
    ib_t = reg.create("graphical", "InputBinding", id="ib_t", domain=LexDom.STRING)
    cn_t.initializations.append(
        reg.create(
            "graphical",
            "InitializationBinding",
            id="ini_t",
            feature=t_name,
            sourceKind=InSrc.INPUT,
            inputBinding=ib_t,
        )
    )
    gf_base.tools.append(cn_t)
    mod_base.constraints.append(
        reg.create(
            "constraints",
            "UniqueNameConstraint",
            id="uniq_target_name",
            attribute=t_name,
            context=reg.create("constraints", "GlobalSelector"),
        )
    )

    mod_id = reg.create("family", "LanguageModule", id="m_id", name="m_id")
    mod_id.constraints.append(
        reg.create(
            "constraints",
            "LexicalDomainConstraint",
            id="lex_target_id",
            attribute=t_name,
            domain=LexDom.ID,
        )
    )
    lfam.modules.append(mod_id)
    lfam.activations.append(
        reg.create(
            "family",
            "ModuleActivation",
            id="act_id",
            module=mod_id,
            condition=eb.feat("IdentifierNames"),
        )
    )

    mod_qr = reg.create("family", "LanguageModule", id="m_qr", name="m_qr")
    lfam.modules.append(mod_qr)
    lfam.activations.append(
        reg.create(
            "family",
            "ModuleActivation",
            id="act_qr",
            module=mod_qr,
            condition=eb.feat("QuotedRefs"),
        )
    )

    for j, (ic, iref, icref) in enumerate(items, start=1):
        mi = reg.create(
            "family", "LanguageModule", id=f"m_item_{j}", name=f"m_item_{j}"
        )
        mi.intentions.append(
            reg.create(
                "constraints",
                "AddressabilityRequirement",
                id=f"addr_{j}",
                reference=iref,
                intendedScope=reg.create("constraints", "GlobalSelector"),
                mode=AddrMode.EVERY_ACTIVE_SITE,
                requireSite=True,
            )
        )
        id_term_j = reg.create(
            "textual",
            "TerminalDefinition",
            id=f"term_id_{j}",
            name="ID",
            pattern=PREDEFINED_TERMINALS["ID"]["pattern"],
            hidden=False,
            isPredefined=True,
        )
        str_term_j = reg.create(
            "textual",
            "TerminalDefinition",
            id=f"term_str_{j}",
            name="STRING",
            pattern=PREDEFINED_TERMINALS["STRING"]["pattern"],
            hidden=False,
            isPredefined=True,
        )
        tfrag = reg.create("textual", "GrammarFragment", id=f"tf_{j}", name=f"tf_{j}")
        tfrag.terminals.extend([id_term_j, str_term_j])
        pr = reg.create(
            "textual",
            "Production",
            id=f"pr_{j}",
            name=f"Item_{j}",
            semanticType=ic,
            isEntryCandidate=True,
        )
        rs = reg.create(
            "textual",
            "ReferenceSite",
            id=f"site_{j}",
            feature=iref,
            targetType=target_c,
            terminal=id_term_j,
        )
        pr.body = rs
        tfrag.productions.append(pr)
        mi.textualFragments.append(tfrag)

        itg = reg.create("integration", "IntegrationFragment", id=f"itg_{j}")
        itg.attachments.append(
            reg.create(
                "integration",
                "Attachment",
                id=f"att_{j}",
                kind=AttKind.OWNER,
                entryProduction=pr,
                ownerType=root_c,
                containment=icref,
            )
        )
        itg.scopes.append(
            reg.create(
                "integration",
                "ScopeBinding",
                id=f"sb_{j}",
                site=rs,
                scopeExpr=reg.create("constraints", "GlobalSelector"),
                namingAttribute=t_name,
            )
        )
        mi.integrationFragments.append(itg)
        lfam.modules.append(mi)
        lfam.activations.append(
            reg.create(
                "family",
                "ModuleActivation",
                id=f"act_item_{j}",
                module=mi,
                condition=eb.feat(f"Item_{j}"),
            )
        )
        mod_qr.refinements.append(
            reg.create(
                "family",
                "SetReferenceTerminal",
                id=f"rf_site_{j}",
                target=rs,
                terminal=str_term_j,
            )
        )

    return reg, lfam, fm_z3, uvl_path


def _expected_oracle_ok(name: str, k: int, c: dict[str, bool]) -> bool:
    if name == "ParametricHybrid":
        return all((not c[f"D_{j}"]) or c[f"R_{j}"] for j in range(1, k // 2 + 1))
    # SharedCoupledHybrid
    return (
        all(not c[f"Item_{j}"] for j in range(1, k - 1))
        or c["IdentifierNames"]
        or c["QuotedRefs"]
    )


def _expected_oracle_z3(
    name: str, k: int, sym_map: dict[str, z3.BoolRef]
) -> z3.BoolRef:
    if name == "ParametricHybrid":
        return cast(z3.BoolRef, z3.And(
            *[
                z3.Implies(sym_map[f"D_{j}"], sym_map[f"R_{j}"])
                for j in range(1, k // 2 + 1)
            ]
        ))
    no_items = z3.And(*[z3.Not(sym_map[f"Item_{j}"]) for j in range(1, k - 1)])
    return cast(z3.BoolRef, z3.Or(no_items, sym_map["IdentifierNames"], sym_map["QuotedRefs"]))


def _bench_family(
    name: str, builder: Any, ks: list[int], exh_max_k: int, export_max_k: int
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as td:
        tmp_dir = Path(td)
        for k in ks:
            reg, lfam, fm_z3, uvl_path = builder(k, tmp_dir)

            # 1. Separate correctness + independent oracle verification (untimed)
            val_chk = lift_family(reg, lfam)
            cap_chk, _ = derive_guarded_capabilities(reg, val_chk)
            cmod_chk = derive_obligations(reg, val_chk, cap_chk)
            sinfo_chk = solve_compatibility(cmod_chk, fm_z3)
            n_obs = len(cmod_chk.obligations)

            sym_map = sinfo_chk["sym_map"]
            phi_c = sinfo_chk["z3_by_out"]["COMPATIBLE"]
            exp_z3 = _expected_oracle_z3(name, k, sym_map)
            eq_solver = z3.Solver()
            eq_solver.add(fm_z3, phi_c != exp_z3)
            assert eq_solver.check() == z3.unsat, f"{name} k={k} SAT oracle mismatch!"

            compat_count: int | None = None
            incompat_count: int | None = None
            cfgs_cached: list[dict[str, bool]] = []
            if k <= exh_max_k:
                _, cfgs_cached = enumerate_uvl_configurations(uvl_path)
                reg_map = {r.outcome.name: r.condition for r in cmod_chk.outcomeRegions}
                c_cnt = 0
                i_cnt = 0
                for c in cfgs_cached:
                    fcfg = make_feature_configuration(reg, lfam.featureModel, c)
                    dlang, _ = derive_product_direct(reg, lfam, fcfg)
                    analyze_product_ecore(reg, None, dlang)
                    prod_out = dlang.outcome.name
                    exp_out = (
                        "COMPATIBLE"
                        if _expected_oracle_ok(name, k, c)
                        else "INCOMPATIBLE"
                    )
                    assert prod_out == exp_out, (
                        f"{name} k={k} cfg={c}: {prod_out} != {exp_out}"
                    )
                    sym_outs = [o for o, cond in reg_map.items() if eval_bexpr(cond, c)]
                    assert sym_outs == [prod_out], (
                        f"{name} k={k}: sym={sym_outs} != prod={prod_out}"
                    )
                    if prod_out == "COMPATIBLE":
                        c_cnt += 1
                    elif prod_out == "INCOMPATIBLE":
                        i_cnt += 1
                expected_cnt = (
                    3 ** (k // 2)
                    if name == "ParametricHybrid"
                    else (3 * (2 ** (k - 2)) + 1)
                )
                assert c_cnt == expected_cnt, (
                    f"{name} k={k}: compat={c_cnt} != {expected_cnt}"
                )
                assert c_cnt > 0 and i_cnt > 0
                compat_count = c_cnt
                incompat_count = i_cnt

            # 2. Dedicated heap measurement pass (untimed)
            tracemalloc.start()
            val_m = lift_family(reg, lfam)
            cap_m, _ = derive_guarded_capabilities(reg, val_m)
            cmod_m = derive_obligations(reg, val_m, cap_m)
            sinfo_m = solve_compatibility(cmod_m, fm_z3)
            if k <= export_max_k:
                export_uvl_constraints(reg, cmod_m, fm_z3, sinfo_m, uvl_path)
            _, peak_bytes = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            # 3. Symbolic timing: 1 warmup + 5 timed runs (no tracemalloc)
            lift_t, cap_t, ob_t, sol_t, anal_t, exp_t, wf_t = [], [], [], [], [], [], []
            for run in range(6):
                t0 = time.perf_counter()
                val = lift_family(reg, lfam)
                t1 = time.perf_counter()
                cap, _ = derive_guarded_capabilities(reg, val)
                t2 = time.perf_counter()
                cmod = derive_obligations(reg, val, cap)
                t3 = time.perf_counter()
                sinfo = solve_compatibility(cmod, fm_z3)
                t4 = time.perf_counter()
                if k <= export_max_k:
                    export_uvl_constraints(reg, cmod, fm_z3, sinfo, uvl_path)
                    t5 = time.perf_counter()
                else:
                    t5 = t4
                if run > 0:
                    lift_t.append(t1 - t0)
                    cap_t.append(t2 - t1)
                    ob_t.append(t3 - t2)
                    sol_t.append(t4 - t3)
                    anal_t.append(t4 - t0)
                    if k <= export_max_k:
                        exp_t.append(t5 - t4)
                    wf_t.append(t5 - t0)

            # 4. Exhaustive timing: 1 warmup + 5 timed runs (no tracemalloc, no symbolic check inside loop)
            exh_med: float | str = "skipped"
            exh_iqr: float | str = "skipped"
            if k <= exh_max_k:
                exh_runs: list[float] = []
                for run in range(6):
                    te0 = time.perf_counter()
                    for c in cfgs_cached:
                        fcfg = make_feature_configuration(reg, lfam.featureModel, c)
                        dlang, _ = derive_product_direct(reg, lfam, fcfg)
                        analyze_product_ecore(reg, None, dlang)
                    te1 = time.perf_counter()
                    if run > 0:
                        exh_runs.append(te1 - te0)
                exh_med = round(statistics.median(exh_runs), 4)
                eqs = statistics.quantiles(exh_runs, n=4)
                exh_iqr = round(eqs[2] - eqs[0], 4)

            aqs = statistics.quantiles(anal_t, n=4)
            wqs = statistics.quantiles(wf_t, n=4)
            row = {
                "benchmark": name,
                "k_features": k,
                "possible_configs": 2**k,
                "obligations": n_obs,
                "compatible_configs": compat_count,
                "incompatible_configs": incompat_count,
                "lift_med_sec": round(statistics.median(lift_t), 4),
                "cap_med_sec": round(statistics.median(cap_t), 4),
                "ob_med_sec": round(statistics.median(ob_t), 4),
                "solve_med_sec": round(statistics.median(sol_t), 4),
                "analysis_only_med_sec": round(statistics.median(anal_t), 4),
                "analysis_only_iqr_sec": round(aqs[2] - aqs[0], 4),
                "export_med_sec": (
                    round(statistics.median(exp_t), 4) if exp_t else None
                ),
                "workflow_med_sec": round(statistics.median(wf_t), 4),
                "workflow_iqr_sec": round(wqs[2] - wqs[0], 4),
                "python_heap_peak_kb": round(peak_bytes / 1024, 1),
                "exhaustive_med_sec": exh_med,
                "exhaustive_iqr_sec": exh_iqr,
            }
            rows.append(row)
            print(json.dumps(row))
    return rows


def main() -> int:
    rows = []
    rows.extend(
        _bench_family(
            "ParametricHybrid",
            build_ecore_parametric_family,
            [2, 4, 6, 8, 10, 12, 16],
            exh_max_k=8,
            export_max_k=12,
        )
    )
    rows.extend(
        _bench_family(
            "SharedCoupledHybrid",
            build_ecore_shared_coupled_family,
            [4, 6, 8, 10, 12, 16],
            exh_max_k=8,
            export_max_k=12,
        )
    )
    out_p = ANALYZER / "out" / "scalability_ecore.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(f"SAVED: {out_p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
