"""Typed CapabilityModel derivation for products and lifted 150% families (V7 Phase D)."""

from __future__ import annotations

from typing import Any

from authoring.uvl_importer import ExpressionBuilder
from composition.identity import family_identity_index, same_identity
from models.ecore_registry import MetamodelRegistry


def _collect_prod_semantics(
    expr: Any, assigns: list[Any], sites: list[Any], calls: list[Any]
) -> None:
    if expr is None:
        return
    cn = expr.eClass.name
    if cn == "AttributeAssignment":
        assigns.append(expr)
    elif cn == "ReferenceSite":
        sites.append(expr)
    elif cn == "RuleCall":
        calls.append(expr)
    elif cn == "Sequence":
        for el in expr.elements:
            _collect_prod_semantics(el, assigns, sites, calls)
    elif cn == "Alternative":
        for op in expr.options:
            _collect_prod_semantics(op, assigns, sites, calls)


def _definite_init_features(expr: Any) -> set[Any]:
    """Exact definite-assignment semantics: sequence=union, alternative=intersection, ?/*=empty."""
    if expr is None:
        return set()
    mult = getattr(expr, "multiplicity", "1")
    if mult in ("?", "*"):
        return set()
    cn = expr.eClass.name
    if cn in ("AttributeAssignment", "ReferenceSite"):
        return {expr.feature} if expr.feature is not None else set()
    if cn == "Sequence":
        out: set[Any] = set()
        for el in expr.elements:
            out |= _definite_init_features(el)
        return out
    if cn == "Alternative":
        opts = list(expr.options)
        if not opts:
            return set()
        acc = _definite_init_features(opts[0])
        for op in opts[1:]:
            acc &= _definite_init_features(op)
        return acc
    return set()


def _collect_unsupported_nodes(expr: Any, out: list[Any]) -> None:
    if expr is None:
        return
    cn = expr.eClass.name
    if cn == "UnsupportedGrammarNode":
        out.append(expr)
    elif cn == "Sequence":
        for el in expr.elements:
            _collect_unsupported_nodes(el, out)
    elif cn == "Alternative":
        for op in expr.options:
            _collect_unsupported_nodes(op, out)


def derive_guarded_capabilities(
    reg: MetamodelRegistry, val_lang: Any
) -> tuple[Any, dict[str, Any]]:
    """
    Derive a variability-aware capabilities.CapabilityModel EObject directly from
    lifted.VariabilityAwareLanguage (no per-configuration enumeration).
    """
    lfam = val_lang.family
    pool = val_lang.expressionPool
    feat_map = {f.name: f for f in lfam.featureModel.features}
    eb = ExpressionBuilder(reg, pool, feat_map)

    cap_model = reg.create("capabilities", "CapabilityModel", id=f"cap_{lfam.name}")
    LexDom = reg.cls("constraints", "LexicalDomain")

    # Index activation/availability by sourceElement
    act_by_src: dict[Any, Any] = {}
    avail_by_src: dict[Any, Any] = {}
    for cd in val_lang.declarations:
        act_by_src[cd.sourceElement] = cd.activation
        avail_by_src[cd.sourceElement] = cd.availability

    # References by name resolve per configuration to the active declaration with that identity
    # (composition.identity): a reference to a production, site, or mapping stands for every same-identity
    # declaration of the family, each under its own availability.
    ident = family_identity_index(lfam)

    def _ident_avail(obj: Any, default: Any) -> Any:
        return eb.or_([avail_by_src.get(x, default) for x in same_identity(obj, ident)])

    # Index refinements by target
    site_term_refs: dict[Any, list[tuple[Any, Any]]] = {}
    lex_cst_by_attr: dict[Any, list[tuple[Any, Any]]] = {}

    for m in lfam.modules:
        mpc = act_by_src.get(m.constraints[0] if m.constraints else None)
        # Find module activation
        m_act = eb.or_([a.condition for a in lfam.activations if a.module == m])
        for cst in m.constraints:
            if cst.eClass.name == "LexicalDomainConstraint":
                lex_cst_by_attr.setdefault(cst.attribute, []).append(
                    (m_act, cst.domain)
                )
        for rf in m.refinements:
            rk = rf.eClass.name
            if rk == "RestrictLexicalDomain":
                lex_cst_by_attr.setdefault(rf.target, []).append((m_act, rf.domain))
            elif rk == "SetReferenceTerminal":
                for st in same_identity(rf.target, ident):
                    site_term_refs.setdefault(st, []).append((m_act, rf.terminal))

    # Attachment-seeded production reachability (finite monotone fixed point)
    attached_prod_pcs: dict[Any, list[Any]] = {}
    for m in lfam.modules:
        m_act = eb.or_([a.condition for a in lfam.activations if a.module == m])
        for itg in m.integrationFragments:
            for att in itg.attachments:
                # a top-level attachment has no containment (its entries are top-level objects)
                cont_pc = eb.const(True) if att.containment is None else avail_by_src.get(att.containment, eb.const(False))
                for pr in same_identity(att.entryProduction, ident):
                    prod_pc = avail_by_src.get(pr, eb.const(False))
                    attached_prod_pcs.setdefault(pr, []).append(
                        eb.and_([m_act, cont_pc, prod_pc])
                    )

    # Bounded finite-step reachability over RuleCalls (cycle-safe, max N steps)
    prod_calls: dict[Any, list[Any]] = {}
    for m in lfam.modules:
        for tf in m.textualFragments:
            for pr in tf.productions:
                assigns, sites, calls = [], [], []
                _collect_prod_semantics(pr.body, assigns, sites, calls)
                prod_calls[pr] = [
                    c.target for c in calls if getattr(c, "target", None) is not None
                ]

    # Bounded Boolean transitive closure R(n+1)(v) = R(n)(v) OR OR_{u->v}(R(n)(u) AND avail(v))
    # Preserves all path conditions (e.g. F | G) across at most N-1 steps.
    reach_by_pr: dict[Any, Any] = {
        pr: eb.or_(pcs) for pr, pcs in attached_prod_pcs.items()
    }
    n_prods = len(prod_calls)
    for _step in range(max(0, n_prods - 1)):
        next_updates: dict[Any, list[Any]] = {}
        for pr, callees in prod_calls.items():
            if pr not in reach_by_pr:
                continue
            cur = reach_by_pr[pr]
            for callee in callees:
                if callee is pr:
                    continue
                c_pc = avail_by_src.get(callee, eb.const(False))
                next_updates.setdefault(callee, []).append(eb.and_([cur, c_pc]))
        if not next_updates:
            break
        for callee, new_pcs in next_updates.items():
            if callee in reach_by_pr:
                reach_by_pr[callee] = eb.or_([reach_by_pr[callee], *new_pcs])
            else:
                reach_by_pr[callee] = eb.or_(new_pcs)

    prod_reach_pc: dict[Any, Any] = reach_by_pr

    fact_idx = 0
    op_idx = 0
    site_idx = 0

    def _next_fact() -> str:
        nonlocal fact_idx
        fact_idx += 1
        return f"cf_{fact_idx}"

    # Derive graphical capabilities (preserving ALL mappings per class!)
    endpoint_pcs_by_cls: dict[Any, list[Any]] = {}
    for m in lfam.modules:
        m_act = eb.or_([a.condition for a in lfam.activations if a.module == m])
        for gf in m.graphicalFragments:
            for mp in gf.mappings:
                if mp.eClass.name == "ReferenceEdgeMapping":
                    # a reference edge neither represents a class or feature nor makes an endpoint
                    # available (RefDrawn is unchanged); it only has well-formedness obligations
                    continue
                mp_pc = avail_by_src.get(mp, m_act)
                cap_model.facts.append(
                    reg.create(
                        "capabilities",
                        "ClassRepresentation",
                        id=_next_fact(),
                        condition=mp_pc,
                        subject=mp.domainClass,
                        provenance=mp,
                        domainClass=mp.domainClass,
                        sourceElement=mp,
                    )
                )
                for lbl in mp.labels:
                    cap_model.facts.append(
                        reg.create(
                            "capabilities",
                            "FeatureRepresentation",
                            id=_next_fact(),
                            condition=mp_pc,
                            subject=lbl.attribute,
                            provenance=lbl,
                            feature=lbl.attribute,
                            sourceElement=lbl,
                        )
                    )
                if mp.eClass.name == "NodeMapping" and mp.isEndpointEligible:
                    endpoint_pcs_by_cls.setdefault(mp.domainClass.name, []).append(
                        mp_pc
                    )
                    cap_model.facts.append(
                        reg.create(
                            "capabilities",
                            "EndpointAvailability",
                            id=_next_fact(),
                            condition=mp_pc,
                            subject=mp.domainClass,
                            provenance=mp,
                            domainClass=mp.domainClass,
                            mapping=mp,
                        )
                    )
                if mp.eClass.name == "EdgeMapping":
                    cap_model.facts.append(
                        reg.create(
                            "capabilities",
                            "FeatureRepresentation",
                            id=_next_fact(),
                            condition=mp_pc,
                            subject=mp.sourceFeature,
                            provenance=mp,
                            feature=mp.sourceFeature,
                            sourceElement=mp,
                        )
                    )
                    cap_model.facts.append(
                        reg.create(
                            "capabilities",
                            "FeatureRepresentation",
                            id=_next_fact(),
                            condition=mp_pc,
                            subject=mp.targetFeature,
                            provenance=mp,
                            feature=mp.targetFeature,
                            sourceElement=mp,
                        )
                    )

            for tl in gf.tools:
                tk = tl.eClass.name
                tl_pc = eb.and_(
                    [
                        avail_by_src.get(tl, m_act),
                        _ident_avail(tl.mapping, m_act)
                        if getattr(tl, "mapping", None) is not None
                        else m_act,
                    ]
                )
                if tk in ("CreateNode", "CreateEdge"):
                    op_idx += 1
                    cop = reg.create(
                        "capabilities",
                        "ConstructionOperation",
                        id=f"cop_gr_{op_idx}",
                        constructedClass=tl.mapping.domainClass,
                        condition=tl_pc,
                        modality="graphical",
                        sourceElement=tl,
                        requiredContext=f"{tl.mapping.containment.eContainingClass.name}.{tl.mapping.containment.name}",
                    )
                    for ini in tl.initializations:
                        cop.initializations.append(
                            reg.create(
                                "capabilities",
                                "InitializationFact",
                                id=f"if_{op_idx}_{ini.feature.name}",
                                feature=ini.feature,
                                condition=tl_pc,
                                isDefault=False,
                                guaranteesAllBranches=True,
                            )
                        )
                    cap_model.operations.append(cop)
                elif tk == "EditAttribute":
                    cap_model.facts.append(
                        reg.create(
                            "capabilities",
                            "FeatureModification",
                            id=_next_fact(),
                            condition=tl_pc,
                            subject=tl.attribute,
                            provenance=tl,
                            feature=tl.attribute,
                            tool=tl,
                        )
                    )

    # Derive textual capabilities & per-site capabilities
    scope_by_site: dict[Any, list[tuple[Any, Any]]] = {}
    for m in lfam.modules:
        m_act = eb.or_([a.condition for a in lfam.activations if a.module == m])
        for itg in m.integrationFragments:
            for sc in itg.scopes:
                for st in same_identity(sc.site, ident):
                    scope_by_site.setdefault(st, []).append((m_act, sc))

    for m in lfam.modules:
        for tf in m.textualFragments:
            for pr in tf.productions:
                pr_pc = prod_reach_pc.get(pr, eb.const(False))
                cap_model.facts.append(
                    reg.create(
                        "capabilities",
                        "ClassRepresentation",
                        id=_next_fact(),
                        condition=pr_pc,
                        subject=pr.semanticType,
                        provenance=pr,
                        domainClass=pr.semanticType,
                        sourceElement=pr,
                    )
                )
                assigns, sites, _ = [], [], []
                _collect_prod_semantics(pr.body, assigns, sites, [])
                def_feats = _definite_init_features(pr.body)

                op_idx += 1
                cop = reg.create(
                    "capabilities",
                    "ConstructionOperation",
                    id=f"cop_txt_{op_idx}",
                    constructedClass=pr.semanticType,
                    condition=pr_pc,
                    modality="textual",
                    sourceElement=pr,
                    requiredContext=pr.name,
                )
                for aa in assigns:
                    cap_model.facts.append(
                        reg.create(
                            "capabilities",
                            "FeatureRepresentation",
                            id=_next_fact(),
                            condition=pr_pc,
                            subject=aa.feature,
                            provenance=aa,
                            feature=aa.feature,
                            sourceElement=aa,
                        )
                    )
                    cop.initializations.append(
                        reg.create(
                            "capabilities",
                            "InitializationFact",
                            id=f"if_{op_idx}_{aa.feature.name}",
                            feature=aa.feature,
                            condition=pr_pc,
                            isDefault=False,
                            guaranteesAllBranches=(aa.feature in def_feats),
                        )
                    )
                for st in sites:
                    cap_model.facts.append(
                        reg.create(
                            "capabilities",
                            "FeatureRepresentation",
                            id=_next_fact(),
                            condition=pr_pc,
                            subject=st.feature,
                            provenance=st,
                            feature=st.feature,
                            sourceElement=st,
                        )
                    )
                    cop.initializations.append(
                        reg.create(
                            "capabilities",
                            "InitializationFact",
                            id=f"if_{op_idx}_{st.feature.name}",
                            feature=st.feature,
                            condition=pr_pc,
                            isDefault=False,
                            guaranteesAllBranches=(st.feature in def_feats),
                        )
                    )

                    # Build ReferenceSiteCapability for each terminal variant (base vs refined)
                    reps = site_term_refs.get(st, [])
                    base_term_pc = eb.and_([pr_pc] + [eb.not_(rpc) for rpc, _ in reps])
                    sc_list = scope_by_site.get(st, [])
                    sc_obj = sc_list[0][1] if sc_list else None

                    site_idx += 1
                    cap_model.sites.append(
                        reg.create(
                            "capabilities",
                            "ReferenceSiteCapability",
                            id=f"rsc_{site_idx}",
                            site=st,
                            condition=base_term_pc,
                            scopeExpr=sc_obj.scopeExpr if sc_obj else None,
                            namingAttribute=sc_obj.namingAttribute if sc_obj else None,
                            acceptedTerminal=st.terminal,
                        )
                    )
                    for rpc, rterm in reps:
                        site_idx += 1
                        cap_model.sites.append(
                            reg.create(
                                "capabilities",
                                "ReferenceSiteCapability",
                                id=f"rsc_{site_idx}",
                                site=st,
                                condition=eb.and_([pr_pc, rpc]),
                                scopeExpr=sc_obj.scopeExpr if sc_obj else None,
                                namingAttribute=sc_obj.namingAttribute
                                if sc_obj
                                else None,
                                acceptedTerminal=rterm,
                            )
                        )
                cap_model.operations.append(cop)

    # NamingDomainFacts from semantic constraints (independent of concrete syntax!)
    for attr, entries in lex_cst_by_attr.items():
        for apc, dom in entries:
            cap_model.facts.append(
                reg.create(
                    "capabilities",
                    "NamingDomainFact",
                    id=_next_fact(),
                    condition=apc,
                    subject=attr,
                    provenance=attr,
                    attribute=attr,
                    domain=dom,
                    isSemanticRestriction=True,
                )
            )

    meta = {
        "act_by_src": act_by_src,
        "avail_by_src": avail_by_src,
        "endpoint_pcs_by_cls": endpoint_pcs_by_cls,
        "prod_reach_pc": prod_reach_pc,
        "scope_by_site": scope_by_site,
        "lex_cst_by_attr": lex_cst_by_attr,
    }
    return cap_model, meta
