"""Independent Ecore direct product derivation (V7 Phase C)."""

from __future__ import annotations

import hashlib
from typing import Any

from pyecore.ecore import EAttribute, EClass, EPackage, EReference

from authoring.uvl_importer import eval_bexpr
from composition.identity import active_identity_index, resolve_active
from composition.product_materializer import materialize_derived_language
from models.ecore_registry import MetamodelRegistry
from models.ecore_utils import resolve_ecore


def config_hash(cfg_map: dict[str, bool]) -> str:
    canon = ",".join(f"{k}={int(v)}" for k, v in sorted(cfg_map.items()))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()[:8]


def make_feature_configuration(
    reg: MetamodelRegistry,
    fmodel: Any,
    cfg_map: dict[str, bool],
    cfg_id: str | None = None,
) -> Any:
    """Build and validate a typed variability.FeatureConfiguration EObject."""
    fm_names = {f.name: f for f in fmodel.features}
    missing = set(fm_names.keys()) - set(cfg_map.keys())
    extra = set(cfg_map.keys()) - set(fm_names.keys())
    if missing or extra:
        raise ValueError(
            f"Invalid FeatureConfiguration: missing={sorted(missing)}, extra={sorted(extra)}"
        )
    for fname, val in cfg_map.items():
        if not isinstance(val, bool):
            raise TypeError(
                f"Feature '{fname}' must have bool value, got {type(val).__name__}"
            )
    cid = cfg_id or f"cfg_{config_hash(cfg_map)}"
    fcfg = reg.create(
        "variability", "FeatureConfiguration", id=cid, featureModel=fmodel
    )
    for fname, feat in sorted(fm_names.items()):
        fcfg.selections.append(
            reg.create(
                "variability",
                "FeatureSelection",
                feature=feat,
                selected=bool(cfg_map[fname]),
            )
        )
    return fcfg


def active_modules(lfam: Any, cfg_map: dict[str, bool]) -> list[Any]:
    """Modules whose activation condition holds under ``cfg_map``, each once, in activation order. A derived
    product depends on the configuration only through these modules (``derive_product_direct``)."""
    active: list[Any] = []
    for act in lfam.activations:
        if eval_bexpr(act.condition, cfg_map) and act.module not in active:
            active.append(act.module)
    return active


def group_by_active_modules(
    lfam: Any, configurations: list[dict[str, bool]]
) -> dict[frozenset[str], list[dict[str, bool]]]:
    """Configurations grouped by the names of their active modules, groups and members in input order.
    All configurations of a group derive the same product."""
    groups: dict[frozenset[str], list[dict[str, bool]]] = {}
    for cfg in configurations:
        groups.setdefault(frozenset(m.name for m in active_modules(lfam, cfg)), []).append(cfg)
    return groups


def composition_errors(dlang: Any) -> list[str]:
    """Messages of the ERROR diagnostics of a derived product (failed composition)."""
    return [d.message for d in dlang.diagnostics if d.severity == "ERROR"]


def derive_product_direct(
    reg: MetamodelRegistry,
    lfam: Any,
    fcfg: Any,
) -> tuple[Any, dict[str, Any]]:
    """
    Independent product-level Ecore composition (never invokes lifted_ir or symbolic analyzer).
    Returns (DerivedLanguage, runtime_context_dict).
    """
    cfg_map = {sel.feature.name: bool(sel.selected) for sel in fcfg.selections}
    cid = fcfg.id
    OutKind = reg.cls("analysis", "OutcomeKind")
    AppPol = reg.cls("family", "ApplicabilityPolicy")

    dlang = reg.create(
        "product",
        "DerivedLanguage",
        id=f"drv_{lfam.name}_{cid}",
        configuration=fcfg,
        outcome=OutKind.COMPATIBLE,
    )

    diagnostics: list[Any] = []

    def _diag(sev: str, cat: str, msg: str, el: Any = None) -> None:
        d = reg.create(
            "analysis",
            "Diagnostic",
            id=f"diag_{len(diagnostics) + 1}",
            severity=sev,
            category=cat,
            message=msg,
            element=el,
        )
        diagnostics.append(d)
        dlang.diagnostics.append(d)

    active_mods = active_modules(lfam, cfg_map)
    active_mod_ids = {m.id for m in active_mods}

    for m in active_mods:
        for req in m.requires:
            if req.id not in active_mod_ids:
                _diag(
                    "ERROR",
                    "structural",
                    f"Module '{m.name}' requires inactive module '{req.name}'",
                    m,
                )

    # Phase 1: Collect classifiers into fresh isolated product EPackage
    prod_pkg = EPackage(
        f"{lfam.name}_{cid}",
        nsURI=f"https://hlpl.org/products/{lfam.name}/{cid}",
        nsPrefix=f"p_{cid[:6]}",
    )
    reg.register_package(prod_pkg)
    dlang.productPackage = prod_pkg

    src_to_prod_cls: dict[Any, EClass] = {}
    prod_cls_by_name: dict[str, EClass] = {}
    src_to_prod_feat: dict[Any, Any] = {}

    for m in active_mods:
        for ac in m.abstractContributions:
            if ac.eClass.name == "ClassifierContribution":
                for sc in ac.classifiers:
                    if sc.name in prod_cls_by_name:
                        _diag(
                            "ERROR",
                            "structural",
                            f"Conflicting abstract EClass '{sc.name}' contributed by '{m.name}'",
                            sc,
                        )
                    else:
                        pc = EClass(sc.name, abstract=sc.abstract)
                        prod_pkg.eClassifiers.append(pc)
                        src_to_prod_cls[sc] = pc
                        prod_cls_by_name[sc.name] = pc
                        dlang.traces.append(
                            reg.create(
                                "lifted",
                                "TraceLink",
                                id=f"tr_{len(dlang.traces) + 1}",
                                category="classifier",
                                sourceElement=sc,
                                targetElement=pc,
                            )
                        )

    # Copy base features of selected classifiers
    pending_refs: list[tuple[EClass, EReference, Any]] = []
    dropped_refs: list[tuple[str, EReference]] = []  # (owner class name, source reference): target class inactive
    for sc, pc in src_to_prod_cls.items():
        for sf in sc.eStructuralFeatures:
            if isinstance(sf, EAttribute):
                pa = EAttribute(sf.name, sf.eType, lower=sf.lower, upper=sf.upper, iD=bool(getattr(sf, "iD", False)))
                if sf.default_value is not None:
                    pa.default_value = sf.default_value
                pa.defaultValueLiteral = sf.defaultValueLiteral
                pc.eStructuralFeatures.append(pa)
                src_to_prod_feat[sf] = pa
            elif isinstance(sf, EReference):
                pending_refs.append((pc, sf, sf))

    # Phase 2: Apply ExtendClass contributions
    for m in active_mods:
        for ac in m.abstractContributions:
            if ac.eClass.name == "ExtendClass":
                tgt_pc = src_to_prod_cls.get(resolve_ecore(ac.target))
                if tgt_pc is None:
                    _diag(
                        "ERROR",
                        "structural",
                        f"ExtendClass in '{m.name}' targets inactive EClass '{ac.target.name}'",
                        ac,
                    )
                    continue
                existing_names = {f.name for f in tgt_pc.eStructuralFeatures}
                for sf in ac.features:
                    if sf.name in existing_names:
                        _diag(
                            "ERROR",
                            "structural",
                            f"Duplicate extended feature '{tgt_pc.name}.{sf.name}' in '{m.name}'",
                            sf,
                        )
                        continue
                    existing_names.add(sf.name)
                    if isinstance(sf, EAttribute):
                        pa = EAttribute(
                            sf.name, sf.eType, lower=sf.lower, upper=sf.upper, iD=bool(getattr(sf, "iD", False))
                        )
                        if sf.default_value is not None:
                            pa.default_value = sf.default_value
                        pa.defaultValueLiteral = sf.defaultValueLiteral
                        tgt_pc.eStructuralFeatures.append(pa)
                        src_to_prod_feat[sf] = pa
                    elif isinstance(sf, EReference):
                        pending_refs.append((tgt_pc, sf, sf))

    # Phase 3: Rebind all EReference eTypes to product EClasses
    for owner_pc, orig_ref, src_ref_key in pending_refs:
        tgt_pc = src_to_prod_cls.get(resolve_ecore(orig_ref.eType))
        if tgt_pc is None:
            tgt_name = orig_ref.eType.name if orig_ref.eType is not None else "<None>"
            _diag(
                "ERROR",
                "structural",
                f"Reference '{owner_pc.name}.{orig_ref.name}' targets inactive EClass '{tgt_name}'",
                orig_ref,
            )
            dropped_refs.append((owner_pc.name, orig_ref))
            continue
        pr = EReference(
            orig_ref.name,
            tgt_pc,
            containment=orig_ref.containment,
            lower=orig_ref.lower,
            upper=orig_ref.upper,
        )
        owner_pc.eStructuralFeatures.append(pr)
        src_to_prod_feat[src_ref_key] = pr

    # Phase 4: Collect graphical, textual, integration, constraints, intentions
    active_classes: list[EClass] = []
    seen_cls_names: set[str] = set()
    active_extensions: list[Any] = []
    for m in active_mods:
        for ac in m.abstractContributions:
            if ac.eClass.name == "ClassifierContribution":
                for sc in ac.classifiers:
                    if sc.name not in seen_cls_names:
                        seen_cls_names.add(sc.name)
                        active_classes.append(sc)
            elif ac.eClass.name == "ExtendClass":
                active_extensions.append(ac)

    active_mappings: list[Any] = []
    active_tools: list[Any] = []
    active_prods: list[Any] = []
    active_terminals: dict[str, Any] = {}
    active_attachments: list[Any] = []
    active_scopes: list[Any] = []
    active_constraints: list[Any] = []
    active_intentions: list[Any] = []

    seen_mapping_ids: set[str] = set()
    seen_prod_names: set[str] = set()

    for m in active_mods:
        for gf in m.graphicalFragments:
            for mp in gf.mappings:
                if mp.id in seen_mapping_ids:
                    _diag(
                        "ERROR",
                        "structural",
                        f"Duplicate graphical mapping '{mp.id}'",
                        mp,
                    )
                else:
                    seen_mapping_ids.add(mp.id)
                    active_mappings.append(mp)
            for tl in gf.tools:
                active_tools.append(tl)
        for tf in m.textualFragments:
            for td in tf.terminals:
                active_terminals[td.name] = td
            for pr in tf.productions:
                if pr.name in seen_prod_names:
                    _diag(
                        "ERROR",
                        "structural",
                        f"Duplicate grammar production '{pr.name}'",
                        pr,
                    )
                else:
                    seen_prod_names.add(pr.name)
                    active_prods.append(pr)
        for itg in m.integrationFragments:
            active_attachments.extend(itg.attachments)
            active_scopes.extend(itg.scopes)
        active_constraints.extend(m.constraints)
        active_intentions.extend(m.intentions)

    # Identity groups checked per product (Lean `declarationGroups`): besides classes, features, mappings,
    # and productions (above), tool, reference-site, attachment, and scope-binding ids are distinct.
    def _dup_ids(kind: str, elems: list[Any], key: Any) -> None:
        seen: set[str] = set()
        for el in elems:
            k = key(el)
            if k in seen:
                _diag("ERROR", "structural", f"Duplicate {kind} '{k}'", el)
            seen.add(k)

    _dup_ids("tool", active_tools, lambda t: t.id)
    _dup_ids("reference site", [s for pr in active_prods for s in _sites_of(pr.body)], lambda s: s.id)
    _dup_ids("attachment", active_attachments, lambda a: a.id)
    _dup_ids("scope binding", active_scopes, lambda b: b.id)

    # Phase 5: Refinements (explicit conflict & applicability policy)
    refined_site_term: dict[Any, tuple[str, Any, str]] = {}
    refined_lex_dom: dict[Any, tuple[Any, str]] = {}

    # Refinement targets are names (Lean: site refinements keyed by SiteId): each resolves to the active
    # declaration with that identity, which may belong to another module than the parsed representative.
    active_index = active_identity_index(active_mappings, active_tools, active_prods)

    for m in active_mods:
        for rf in m.refinements:
            rk = rf.eClass.name
            req_tgt = rf.policy == AppPol.REQUIRE_TARGET
            if rk == "RestrictLexicalDomain":
                tgt_active = rf.target in src_to_prod_feat
                if not tgt_active:
                    if req_tgt:
                        _diag(
                            "ERROR",
                            "structural",
                            f"Refinement targets inactive attribute '{rf.target.name}'",
                            rf,
                        )
                    continue
                if (
                    rf.target in refined_lex_dom
                    and refined_lex_dom[rf.target][0] != rf.domain
                ):
                    _diag(
                        "ERROR",
                        "structural",
                        f"Conflicting RestrictLexicalDomain on '{rf.target.name}'",
                        rf,
                    )
                else:
                    refined_lex_dom[rf.target] = (rf.domain, m.name)
            elif rk == "SetReferenceTerminal":
                tgt = resolve_active(rf.target, active_index)
                if tgt is None:
                    if req_tgt:
                        _diag(
                            "ERROR",
                            "structural",
                            f"SetReferenceTerminal targets inactive site '{rf.target.id}'",
                            rf,
                        )
                    continue
                if (
                    tgt in refined_site_term
                    and refined_site_term[tgt][0] != rf.terminal.name
                ):
                    _diag(
                        "ERROR",
                        "structural",
                        f"Conflicting SetReferenceTerminal on '{rf.target.id}'",
                        rf,
                    )
                else:
                    refined_site_term[tgt] = (
                        rf.terminal.name,
                        rf.terminal,
                        m.name,
                    )

    pre_diags = [(d.severity, d.category, d.message, d.element) for d in diagnostics]
    mat_dlang, mat_ctx = materialize_derived_language(
        reg=reg,
        family_name=lfam.name,
        fcfg=fcfg,
        active_classes=active_classes,
        active_extensions=active_extensions,
        active_mappings=active_mappings,
        active_tools=active_tools,
        active_prods=active_prods,
        active_terminals=list(active_terminals.values()),
        active_attachments=active_attachments,
        active_scopes=active_scopes,
        active_constraints=active_constraints,
        active_intentions=active_intentions,
        refined_site_term={k: v[1] for k, v in refined_site_term.items()},
        refined_lex_dom={k: v[0] for k, v in refined_lex_dom.items()},
        pre_diagnostics=pre_diags,
    )

    ctx = {
        "cfg_map": cfg_map,
        "active_mods": active_mods,
        "src_to_prod_cls": mat_ctx["src_to_prod_cls"],
        "prod_cls_by_name": mat_ctx["prod_cls_by_name"],
        "src_to_prod_feat": mat_ctx["src_to_prod_feat"],
        "dropped_refs": dropped_refs,
        "dropped_supers": mat_ctx["dropped_supers"],  # (class name, supertype name): supertype inactive
        "mappings": list(mat_dlang.graphicalFragments[0].mappings),
        "tools": list(mat_dlang.graphicalFragments[0].tools),
        "productions": list(mat_dlang.grammarFragments[0].productions),
        "terminals": {t.name: t for t in mat_dlang.grammarFragments[0].terminals},
        "attachments": list(mat_dlang.integrationFragments[0].attachments),
        "scopes": list(mat_dlang.integrationFragments[0].scopes),
        "constraints": list(mat_dlang.semanticConstraints),
        "intentions": list(mat_dlang.intentions),
        "refined_site_term": {k: v[1] for k, v in refined_site_term.items()},
        "refined_lex_dom": {k: v[0] for k, v in refined_lex_dom.items()},
    }
    return mat_dlang, ctx


def _sites_of(expr: Any) -> list[Any]:
    """Reference sites of a production body."""
    out: list[Any] = []
    if expr is None:
        return out
    cn = expr.eClass.name
    if cn == "ReferenceSite":
        out.append(expr)
    elif cn == "Sequence":
        for el in expr.elements:
            out += _sites_of(el)
    elif cn == "Alternative":
        for op in expr.options:
            out += _sites_of(op)
    return out
