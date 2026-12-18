"""Lifted family-level CompatibilityModel derivation & Z3 solver backend (V7 Phase D)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import z3
from pyecore.ecore import EAttribute, EClass, EReference

from analysis.ecore_capabilities import (
    _collect_prod_semantics,
    _collect_unsupported_nodes,
    derive_guarded_capabilities,
)
from analysis.supported_fragment import (
    domain_covered,
    feature_outside_abstraction,
    key_unsupported,
    is_opaque_attribute,
    naming_attribute_unsupported,
    terminal_kind,
    assignment_terminal_status,
    tool_input_ok,
    visibility_unsupported,
)
from authoring.uvl_importer import ExpressionBuilder, bexpr_to_z3, eval_bexpr
from composition.identity import family_identity_index, same_identity
from composition.lifted_ir import lift_family
from models.ecore_registry import MetamodelRegistry
from models.ecore_utils import has_declared_default, resolve_ecore


def derive_compatibility_model(reg: MetamodelRegistry, lfam: Any) -> Any:
    """The family's analysis.CompatibilityModel: lift the family, derive its guarded capabilities, and
    construct the obligations (the stages of ``derive_obligations``)."""
    val_lang = lift_family(reg, lfam)
    cap_model, _ = derive_guarded_capabilities(reg, val_lang)
    return derive_obligations(reg, val_lang, cap_model)


def derive_obligations(
    reg: MetamodelRegistry,
    val_lang: Any,
    cap_model: Any,
    cap_meta: dict[str, Any] | None = None,
) -> Any:
    """
    Construct a typed analysis.CompatibilityModel EObject from VariabilityAwareLanguage
    and CapabilityModel using BooleanExpression DAGs (no per-product enumeration).
    Reconstructs all indexing locally from the Ecore models (no hidden side channels required).
    """
    lfam = val_lang.family
    pool = val_lang.expressionPool
    feat_map = {f.name: f for f in lfam.featureModel.features}
    eb = ExpressionBuilder(reg, pool, feat_map)
    # references by name resolve per configuration to the active same-identity declaration
    ident = family_identity_index(lfam)

    cmod = reg.create(
        "analysis",
        "CompatibilityModel",
        id=f"compat_{lfam.name}",
        family=lfam,
        expressionPool=pool,
    )
    OutKind = reg.cls("analysis", "OutcomeKind")
    ScopeKind = reg.cls("constraints", "ScopeKind")
    VisKind = reg.cls("constraints", "VisibilityKind")
    LexDom = reg.cls("constraints", "LexicalDomain")
    AddrMode = reg.cls("constraints", "AddressabilityMode")
    AppPol = reg.cls("family", "ApplicabilityPolicy")

    if cap_meta is not None:
        act_by_src = cap_meta["act_by_src"]
        avail_by_src = cap_meta["avail_by_src"]
        endpoint_pcs_by_cls = cap_meta["endpoint_pcs_by_cls"]
        prod_reach_pc = cap_meta["prod_reach_pc"]
        scope_by_site = cap_meta["scope_by_site"]
        lex_cst_by_attr = cap_meta["lex_cst_by_attr"]
    else:
        act_by_src = {
            resolve_ecore(cd.sourceElement): cd.activation
            for cd in val_lang.declarations
        }
        avail_by_src = {
            resolve_ecore(cd.sourceElement): cd.availability
            for cd in val_lang.declarations
        }
        endpoint_pcs_by_cls = {}
        lex_cst_by_attr = {}
        for f in cap_model.facts:
            fk = f.eClass.name
            if fk == "EndpointAvailability" and f.domainClass is not None:
                endpoint_pcs_by_cls.setdefault(f.domainClass.name, []).append(
                    f.condition
                )
            elif fk == "NamingDomainFact" and f.isSemanticRestriction:
                lex_cst_by_attr.setdefault(resolve_ecore(f.attribute), []).append(
                    (f.condition, f.domain)
                )
        prod_reach_pc = {
            resolve_ecore(cop.sourceElement): cop.condition
            for cop in cap_model.operations
            if cop.modality == "textual" and cop.sourceElement is not None
        }
        scope_by_site = {}
        for m in lfam.modules:
            m_act = eb.or_([a.condition for a in lfam.activations if a.module == m])
            for itg in m.integrationFragments:
                for sc in itg.scopes:
                    for st in same_identity(sc.site, ident):
                        scope_by_site.setdefault(resolve_ecore(st), []).append((m_act, sc))

    # Ensure lazy EProxy keys in dict lookups resolve transparently
    class _ResolvedLookup(dict):
        def get(self, key: Any, default: Any = None) -> Any:
            return super().get(resolve_ecore(key), default)

        def __contains__(self, key: Any) -> bool:
            return super().__contains__(resolve_ecore(key))

    # always (cap_meta included): keys such as cross-resource reference types may be unresolved proxies
    act_by_src = _ResolvedLookup(act_by_src)
    avail_by_src = _ResolvedLookup(avail_by_src)
    prod_reach_pc = _ResolvedLookup(prod_reach_pc)
    scope_by_site = _ResolvedLookup(scope_by_site)
    lex_cst_by_attr = _ResolvedLookup(lex_cst_by_attr)

    def _ident_avail(obj: Any) -> Any:
        """Availability of some declaration with the identity of `obj` (Lean: `∃ x active, x.id = id`)."""
        return eb.or_([avail_by_src.get(x, eb.const(False)) for x in same_identity(obj, ident)])

    ob_idx = 0

    def _add_ob(
        cat: str,
        app: Any,
        pass_cond: Any,
        fail_cond: Any,
        unsup_cond: Any,
        expl: str,
        origins: list[Any] | None = None,
        unknown_cond: Any | None = None,
    ) -> None:
        nonlocal ob_idx
        ob_idx += 1
        ob = reg.create(
            "analysis",
            "Obligation",
            id=f"ob_{ob_idx}",
            category=cat,
            applicability=app,
            passCondition=pass_cond,
            failCondition=fail_cond,
            unknownCondition=unknown_cond if unknown_cond is not None else eb.const(False),
            unsupportedCondition=unsup_cond,
            explanation=expl,
        )
        if origins:
            ob.origins.extend(origins)
        cmod.obligations.append(ob)

    def _add_struct(
        cat: str, must_hold: Any, expl: str, origins: list[Any] | None = None
    ) -> None:
        _add_ob(
            cat,
            eb.const(True),
            must_hold,
            eb.not_(must_hold),
            eb.const(False),
            expl,
            origins,
        )

    def _add_unsup(
        cond: Any, expl: str, origins: list[Any] | None = None, category: str = "unsupported"
    ) -> None:
        # category "unsupported": outside the formal abstraction, dominates every finding;
        # "unsupported_scope": non-global binding on an intended site, below incompatibility
        _add_ob(category, cond, eb.const(False), eb.const(False), cond, expl, origins)

    # Module activation lookup
    mod_pc: dict[str, Any] = {}
    for act in lfam.activations:
        mod_pc.setdefault(act.module.id, [])
        mod_pc[act.module.id].append(act.condition)
    mod_act = {mid: eb.or_(cs) for mid, cs in mod_pc.items()}

    # 1. Module dependencies & lifted PotentialConflicts
    for m in lfam.modules:
        mpc = mod_act.get(m.id, eb.const(False))
        for req in m.requires:
            rpc = mod_act.get(req.id, eb.const(False))
            _add_struct(
                "structural",
                eb.implies(mpc, rpc),
                f"Module '{m.name}' requires '{req.name}'",
                [m, req],
            )

    for conf in val_lang.conflicts:
        _add_struct(
            "structural",
            eb.not_(conf.condition),
            conf.explanation,
            list(conf.declarations),
        )

    # Class conformance (inheritance): every instance of `c` is an instance of `d`. Supertypes are
    # static; a product whose class lacks an active supertype is structurally invalid.
    class_pcs: list[tuple[Any, Any]] = []
    for cd in val_lang.declarations:
        if cd.role == "EClass":
            k_src = resolve_ecore(cd.sourceElement)
            class_pcs.append((k_src, avail_by_src.get(k_src, cd.availability)))

    def _conforms(c: Any, d: Any) -> bool:
        c, d = resolve_ecore(c), resolve_ecore(d)
        return isinstance(c, EClass) and (c is d or d in cast(Any, c).eAllSuperTypes())

    # 2. Abstract-syntax fragment & reference checks
    all_conts: list[tuple[Any, Any, Any]] = []  # (owner_cls, ref, avail_pc)

    for cd in val_lang.declarations:
        if cd.role == "EClass":
            sc = cd.sourceElement
            # Derivation fails when an active class has an inactive supertype or an active reference
            # targets an inactive class (product_materializer); mirror both as structural failures.
            c_pc = avail_by_src.get(sc, cd.availability)
            for sup in sc.eSuperTypes:
                _add_struct(
                    "structural",
                    eb.implies(c_pc, avail_by_src.get(resolve_ecore(sup), eb.const(False))),
                    f"Supertype '{sup.name}' of '{sc.name}' requires the supertype to be active",
                    [sc],
                )
            for sf in sc.eStructuralFeatures:
                if isinstance(sf, EReference):
                    sf_pc = avail_by_src.get(sf, cd.availability)
                    _add_struct(
                        "structural",
                        eb.implies(sf_pc, avail_by_src.get(resolve_ecore(sf.eType), eb.const(False))),
                        f"Reference '{sc.name}.{sf.name}' requires target '{sf.eType.name}'",
                        [sf],
                    )
                    if sf.containment:
                        all_conts.append((sc, sf, sf_pc))
                    else:
                        if sf.upper == 0 and sf.lower > 0:
                            _add_struct(
                                "structural",
                                eb.not_(sf_pc),
                                f"Inconsistent bounds on '{sc.name}.{sf.name}'",
                                [sf],
                            )

    for m in lfam.modules:
        for ac in m.abstractContributions:
            if ac.eClass.name == "ExtendClass":
                tgt_pc = avail_by_src.get(ac.target, eb.const(False))
                _add_struct(
                    "structural",
                    eb.implies(mod_act.get(m.id, eb.const(False)), tgt_pc),
                    f"ExtendClass in '{m.name}' requires '{ac.target.name}'",
                    [ac],
                )
                for sf in ac.features:
                    sf_pc = avail_by_src.get(sf, eb.const(False))
                    if isinstance(sf, EReference):
                        t_pc = avail_by_src.get(sf.eType, eb.const(False))
                        _add_struct(
                            "structural",
                            eb.implies(sf_pc, t_pc),
                            f"Extended reference '{sf.name}' requires target '{sf.eType.name}'",
                            [sf],
                        )
                        if sf.containment:
                            all_conts.append((ac.target, sf, sf_pc))

    # Several containments with the same owner and target class are supported (Lean selects a
    # containment by its reference id).

    def _is_owned_by(cls_obj: Any, feat_obj: Any) -> bool:
        c_res = resolve_ecore(cls_obj)
        f_res = resolve_ecore(feat_obj)
        if not isinstance(c_res, EClass) or f_res is None:
            return False
        if f_res in c_res.eAllStructuralFeatures():
            return True
        anc: set[Any] = {c_res}
        stk = [c_res]
        while stk:
            cur_c = stk.pop()
            for sup in cur_c.eSuperTypes:
                if sup not in anc:
                    anc.add(sup)
                    stk.append(sup)
        return any(
            ac.eClass.name == "ExtendClass"
            and resolve_ecore(ac.target) in anc
            and f_res in [resolve_ecore(f) for f in ac.features]
            for m2 in lfam.modules
            for ac in m2.abstractContributions
        )

    def _ref_edge_obligations(mp: Any, mpc: Any) -> None:
        """Well-formedness of a reference edge (symbolic mirror of the product check): wherever its
        module is active, the owner, the reference and its target class, and both node mappings are
        available; statically, the reference is a non-containment reference owned by the owner, both
        ends are node mappings, the source class conforms to the owner, the target class to the
        reference target, and every label is an attribute of the reference target."""
        ref = resolve_ecore(mp.reference)
        ref_tgt = resolve_ecore(ref.eType) if isinstance(ref, EReference) else None
        src, tgt = resolve_ecore(mp.sourceNode), resolve_ecore(mp.targetNode)
        static_ok = (
            isinstance(ref, EReference)
            and not ref.containment
            and _is_owned_by(mp.domainClass, ref)
            and src.eClass.name == "NodeMapping"
            and tgt.eClass.name == "NodeMapping"
            and _conforms(src.domainClass, mp.domainClass)
            and _conforms(tgt.domainClass, ref_tgt)
        )
        needed = [mp.domainClass, mp.reference, ref_tgt]
        avail = [*(avail_by_src.get(x, eb.const(False)) for x in needed), _ident_avail(src), _ident_avail(tgt)]
        _add_struct(
            "structural",
            eb.implies(mpc, eb.and_([*avail, eb.const(static_ok)])),
            f"Reference edge '{mp.id}' requires an active non-containment reference '{mp.domainClass.name}.{mp.reference.name}' "
            "and active node mappings of conforming classes",
            [mp],
        )
        for lbl in mp.labels:
            l_attr = resolve_ecore(lbl.attribute)
            l_own = isinstance(l_attr, EAttribute) and ref_tgt is not None and _is_owned_by(ref_tgt, l_attr)
            _add_struct(
                "structural",
                eb.implies(mpc, eb.and_([avail_by_src.get(lbl.attribute, eb.const(False)), eb.const(l_own)])),
                f"Label '{lbl.attribute.name}' on '{mp.id}' must be an active attribute of the reference target",
                [lbl],
            )

    # 3. Graphical mappings & tools structural checks
    for m in lfam.modules:
        mpc = mod_act.get(m.id, eb.const(False))
        for gf in m.graphicalFragments:
            for mp in gf.mappings:
                if mp.eClass.name == "ReferenceEdgeMapping":
                    _ref_edge_obligations(mp, mpc)
                    continue
                dcls_pc = avail_by_src.get(mp.domainClass, eb.const(False))
                cref_pc = avail_by_src.get(mp.containment, eb.const(False))
                mp_cref = resolve_ecore(mp.containment)
                mp_dcls = resolve_ecore(mp.domainClass)
                mp_cref_ok = (
                    isinstance(mp_cref, EReference)
                    and mp_cref.containment
                    and _conforms(mp_dcls, mp_cref.eType)
                )
                _add_struct(
                    "structural",
                    eb.implies(mpc, eb.and_([dcls_pc, cref_pc, eb.const(mp_cref_ok)])),
                    f"Graphical mapping '{mp.id}' requires '{mp.domainClass.name}' and '{mp.containment.name}'",
                    [mp],
                )
                for lbl in mp.labels:
                    l_pc = avail_by_src.get(lbl.attribute, eb.const(False))
                    l_attr = resolve_ecore(lbl.attribute)
                    l_own = isinstance(l_attr, EAttribute) and _is_owned_by(
                        mp.domainClass, l_attr
                    )
                    _add_struct(
                        "structural",
                        eb.implies(mpc, eb.and_([l_pc, eb.const(l_own)])),
                        f"Label '{lbl.attribute.name}' on '{mp.id}' must be active and owned by '{mp.domainClass.name}'",
                        [lbl],
                    )
                if mp.eClass.name == "EdgeMapping":
                    sf_pc = avail_by_src.get(mp.sourceFeature, eb.const(False))
                    tf_pc = avail_by_src.get(mp.targetFeature, eb.const(False))
                    sf_res = resolve_ecore(mp.sourceFeature)
                    tf_res = resolve_ecore(mp.targetFeature)
                    ep_own = (
                        isinstance(sf_res, EReference)
                        and not sf_res.containment
                        and _is_owned_by(mp.domainClass, sf_res)
                        and isinstance(tf_res, EReference)
                        and not tf_res.containment
                        and _is_owned_by(mp.domainClass, tf_res)
                    )
                    _add_struct(
                        "structural",
                        eb.implies(mpc, eb.and_([sf_pc, tf_pc, eb.const(ep_own)])),
                        f"Edge '{mp.id}' endpoints must be active non-containment EReferences of '{mp.domainClass.name}'",
                        [mp],
                    )
            for tl in gf.tools:
                if tl.eClass.name in ("ConnectReference", "DisconnectReference"):
                    is_ref_edge = tl.mapping.eClass.name == "ReferenceEdgeMapping"
                    _add_struct(
                        "structural",
                        eb.implies(mpc, eb.and_([_ident_avail(tl.mapping), eb.const(is_ref_edge)])),
                        f"Tool '{tl.id}' requires an active reference edge '{tl.mapping.id}'",
                        [tl],
                    )
                elif tl.eClass.name in ("CreateNode", "CreateEdge"):
                    mp_pc = _ident_avail(tl.mapping)
                    tl_ok = tl.mapping.containment.upper != 0
                    # TypedGraph: every initialized feature is declared by an active module (an attribute
                    # added by an extension exists only where the extension is active) and owned by the
                    # tool's class; the product check reports "initialization ... does not belong"
                    ini_pcs = [avail_by_src.get(ini.feature, eb.const(False)) for ini in tl.initializations]
                    for ini in tl.initializations:
                        pf = resolve_ecore(ini.feature)
                        if not _is_owned_by(tl.mapping.domainClass, pf):
                            tl_ok = False
                        elif (
                            ini.sourceKind.name == "INPUT"
                            and ini.inputBinding is not None
                        ):
                            if not isinstance(pf, EAttribute):
                                tl_ok = False
                            else:
                                # TypedGraph after applyToolRefinements: an active lexical restriction of
                                # the attribute narrows the input to the restricted domain (so the two
                                # domains coincide); otherwise the input must read the declared domain.
                                # An input reading the declared domain is well-formed either way (no term).
                                if not tool_input_ok(ini.inputBinding.domain.name, pf, []):
                                    ini_pcs.append(eb.or_([apc for apc, _ in lex_cst_by_attr.get(pf, [])]))
                    _add_struct(
                        "structural",
                        eb.implies(mpc, eb.and_([mp_pc, *ini_pcs, eb.const(tl_ok)])),
                        f"Tool '{tl.id}' mapping and initializations must be valid",
                        [tl],
                    )

    # 4. Textual productions, terminals, attachments, reachability, & scopes
    for m in lfam.modules:
        mpc = mod_act.get(m.id, eb.const(False))
        for tf in m.textualFragments:
            for td in tf.terminals:  # recognized by pattern plus decoding where used (terminal_kind)
                if td.name in ("ID", "STRING", "INT") and bool(td.hidden):
                    _add_struct(
                        "structural",
                        eb.not_(mpc),
                        f"Terminal '{td.name}' hidden flag violates predefined fragment",
                        [td],
                    )

            for pr in tf.productions:
                st_pc = avail_by_src.get(pr.semanticType, eb.const(False))
                _add_struct(
                    "structural",
                    eb.implies(mpc, st_pc),
                    f"Production '{pr.name}' requires '{pr.semanticType.name}'",
                    [pr],
                )
                r_pc = prod_reach_pc.get(pr, eb.const(False))
                _add_struct(
                    "structural",
                    eb.implies(mpc, r_pc),
                    f"Production '{pr.name}' must be reachable from an active Attachment",
                    [pr],
                )
                assigns, sites, _ = [], [], []
                _collect_prod_semantics(pr.body, assigns, sites, [])
                unsup_nodes: list[Any] = []
                _collect_unsupported_nodes(pr.body, unsup_nodes)
                for un in unsup_nodes:
                    _add_unsup(
                        mpc,
                        f"Unsupported grammar construct '{un.kind}' in production '{pr.name}'",
                        [pr, un],
                    )
                for aa in assigns:
                    fa_pc = avail_by_src.get(aa.feature, eb.const(False))
                    fa_res = resolve_ecore(aa.feature)
                    aa_own = isinstance(fa_res, EAttribute) and _is_owned_by(
                        pr.semanticType, fa_res
                    )
                    _add_struct(
                        "structural",
                        eb.implies(mpc, eb.and_([fa_pc, eb.const(aa_own)])),
                        f"Assignment '{aa.feature.name}' in '{pr.name}' must be active and owned by '{pr.semanticType.name}'",
                        [aa],
                    )
                    statuses = [assignment_terminal_status(td, aa.feature.eType) for td in aa.terminals]
                    if "unrecognized" in statuses:
                        _add_unsup(mpc, f"Unrecognized terminal assigning '{pr.name}.{aa.feature.name}'", [aa])
                    if "incompatible" in statuses:
                        _add_struct(
                            "structural",
                            eb.not_(mpc),
                            f"Incompatible terminal in '{pr.name}.{aa.feature.name}'",
                            [aa],
                        )
                for st in sites:
                    fs_pc = avail_by_src.get(st.feature, eb.const(False))
                    tt_pc = avail_by_src.get(st.targetType, eb.const(False))
                    fs_res = resolve_ecore(st.feature)
                    st_own = (
                        isinstance(fs_res, EReference)
                        and not fs_res.containment
                        and _is_owned_by(pr.semanticType, fs_res)
                    )
                    _add_struct(
                        "structural",
                        eb.implies(mpc, eb.and_([fs_pc, tt_pc, eb.const(st_own)])),
                        f"ReferenceSite '{st.id}' requires active owned reference and targetType",
                        [st],
                    )
                    et = st.feature.eType
                    same_type = et is st.targetType or (
                        et is not None
                        and st.targetType is not None
                        and et.name == st.targetType.name
                    )
                    if st.terminal is not None and terminal_kind(st.terminal) is None:
                        _add_unsup(mpc, f"Unrecognized terminal '{st.terminal.name}' at reference site '{st.id}'", [st])
                    term_ok = st.terminal is not None and terminal_kind(st.terminal) in ("ID", "STRING")
                    if not same_type or st.feature.upper == 0 or not term_ok:
                        _add_struct(
                            "structural",
                            eb.not_(mpc),
                            f"ReferenceSite '{st.id}' type mismatch, upper=0, or unsupported terminal",
                            [st],
                        )

        for itg in m.integrationFragments:
            for att in itg.attachments:
                if att.containment is None:  # TypedAttachment, top level: an active entry production
                    pr_ok = eb.or_([avail_by_src.get(pr, eb.const(False))
                                    for pr in same_identity(att.entryProduction, ident)])  # fmt: skip
                    _add_struct("structural", eb.implies(mpc, pr_ok), f"Attachment '{att.id}' validity", [att])
                    continue
                oc_pc = avail_by_src.get(att.ownerType, eb.const(False))
                cf_pc = avail_by_src.get(att.containment, eb.const(False))
                att_own = resolve_ecore(att.ownerType)
                att_cont = resolve_ecore(att.containment)
                att_tgt = resolve_ecore(att.containment.eType)
                ext_owned = any(
                    ac.eClass.name == "ExtendClass"
                    and resolve_ecore(ac.target) is att_own
                    and att_cont in [resolve_ecore(f) for f in ac.features]
                    for m2 in lfam.modules
                    for ac in m2.abstractContributions
                )
                owner_ok = (
                    isinstance(att_own, EClass)
                    and att_cont is not None
                    and (att_cont in att_own.eAllStructuralFeatures() or ext_owned)
                )
                att_ok = (att.containment.upper != 0) and owner_ok
                # TypedAttachment: some active production with the entry name has a conforming type
                pr_ok = eb.or_([
                    eb.and_([avail_by_src.get(pr, eb.const(False)),
                             eb.const(_conforms(resolve_ecore(pr.semanticType), att_tgt))])
                    for pr in same_identity(att.entryProduction, ident)
                ])  # fmt: skip
                _add_struct(
                    "structural",
                    eb.implies(mpc, eb.and_([oc_pc, cf_pc, pr_ok, eb.const(att_ok)])),
                    f"Attachment '{att.id}' validity",
                    [att],
                )
            for sc in itg.scopes:
                na_pc = avail_by_src.get(sc.namingAttribute, eb.const(False))
                na_res = resolve_ecore(sc.namingAttribute)
                # TypedBinding: an attribute of the target class (its domain is an analysis matter:
                # integer and opaque names are unsupported obligations, not ill-formedness)
                na_valid = isinstance(na_res, EAttribute) and (
                    sc.site is None or _is_owned_by(sc.site.targetType, na_res)
                )
                _add_struct(
                    "structural",
                    eb.implies(mpc, eb.and_([na_pc, eb.const(na_valid)])),
                    f"Scope '{sc.id}' namingAttribute '{sc.namingAttribute.name}' must be an active attribute owned by target",
                    [sc],
                )
                # TypedBinding: the bound site is a site of some production of the product
                _add_struct(
                    "structural",
                    eb.implies(mpc, _ident_avail(sc.site) if sc.site is not None else eb.const(False)),
                    f"Scope '{sc.id}' binds a site that no active production declares",
                    [sc],
                )

    # Conflicting active scopes on same site
    for site, sc_list in scope_by_site.items():
        if len(sc_list) > 1:
            for i in range(len(sc_list)):
                for j in range(i + 1, len(sc_list)):
                    pi, si = sc_list[i]
                    pj, sj = sc_list[j]
                    if (
                        si.namingAttribute is not sj.namingAttribute
                        or si.scopeExpr.kind != sj.scopeExpr.kind
                    ):
                        _add_struct(
                            "structural",
                            eb.not_(eb.and_([pi, pj])),
                            f"Conflicting ScopeBindings on site '{site.id}'",
                            [si, sj],
                        )

    # 5. Refinements with REQUIRE_TARGET policy
    for m in lfam.modules:
        mpc = mod_act.get(m.id, eb.const(False))
        for rf in m.refinements:
            if rf.policy == AppPol.REQUIRE_TARGET:
                tgt_pc = _ident_avail(rf.target)
                _add_struct(
                    "structural",
                    eb.implies(mpc, tgt_pc),
                    f"Refinement '{rf.id}' requires target to be active",
                    [rf],
                )

    # 5b. Effective refined values must pass the same structural checks as base values: a refinement
    # that applies (module active, target available) replaces the checked terminal.
    for m in lfam.modules:
        mpc = mod_act.get(m.id, eb.const(False))
        for rf in m.refinements:
            kind = rf.eClass.name
            tgt = resolve_ecore(rf.target)
            applies = eb.and_([mpc, _ident_avail(tgt) if tgt in avail_by_src else mpc])
            if kind == "SetReferenceTerminal":
                ok = rf.terminal is not None and terminal_kind(rf.terminal) in ("ID", "STRING")
                what = f"ReferenceSite '{tgt.id}' refined to unsupported terminal '{getattr(rf.terminal, 'name', None)}'"
            else:
                continue
            if not ok:
                _add_struct("structural", eb.not_(applies), what, [rf])

    # 6. Coverage + ConstructorCoverage + EveryEnabledConstructor (Q50!)
    internal_pcs_by_el: dict[Any, list[Any]] = {}
    rep_cls_pcs: dict[Any, list[Any]] = {}
    rep_feat_pcs: dict[Any, list[Any]] = {}
    req_cls_pcs: dict[Any, list[Any]] = {}
    every_cls_pcs: dict[Any, list[Any]] = {}
    addr_reqs: list[tuple[Any, Any]] = []

    for m in lfam.modules:
        mpc = mod_act.get(m.id, eb.const(False))
        for intent in m.intentions:
            ik = intent.eClass.name
            if ik == "VisibilityOverride" and intent.visibility != VisKind.PUBLIC:
                why_unsup = visibility_unsupported(intent)
                if why_unsup:
                    _add_unsup(mpc, f"Unsupported {why_unsup}", [intent])
                    continue
                internal_pcs_by_el.setdefault(resolve_ecore(intent.element), []).append(
                    mpc
                )
            elif ik == "ConstructionRequirement":
                req_cls_pcs.setdefault(resolve_ecore(intent.domainClass), []).append(
                    mpc
                )
                if intent.mode is None or intent.mode.name == "EVERY_ENABLED":
                    every_cls_pcs.setdefault(
                        resolve_ecore(intent.domainClass), []
                    ).append(mpc)
                c_pc = avail_by_src.get(intent.domainClass, eb.const(False))
                _add_struct(
                    "structural",
                    eb.implies(mpc, c_pc),
                    f"Required class '{intent.domainClass.name}' must be active",
                    [intent],
                )
            elif ik == "RepresentationRequirement" and not intent.required:
                continue  # a disabled representation intention imposes nothing
            elif ik == "RepresentationRequirement":
                rel = resolve_ecore(intent.element)
                if isinstance(rel, EClass):
                    rep_cls_pcs.setdefault(rel, []).append(mpc)
                elif rel is not None:
                    rep_feat_pcs.setdefault(rel, []).append(mpc)
                c_pc = avail_by_src.get(intent.element, eb.const(False))
                _add_struct(
                    "structural",
                    eb.implies(mpc, c_pc),
                    f"Required element '{intent.element.name}' must be active",
                    [intent],
                )
            elif ik == "AddressabilityRequirement":
                r_pc = avail_by_src.get(intent.reference, eb.const(False))
                _add_struct(
                    "structural",
                    eb.implies(mpc, r_pc),
                    f"Addressability reference '{intent.reference.name}' must be active",
                    [intent],
                )
                addr_reqs.append((mpc, intent))

    class_rep_pcs: dict[Any, list[Any]] = {}
    feat_rep_pcs: dict[Any, list[Any]] = {}
    for fact in cap_model.facts:
        fn = fact.eClass.name
        if fn == "ClassRepresentation":
            class_rep_pcs.setdefault(resolve_ecore(fact.domainClass), []).append(
                fact.condition
            )
        elif fn == "FeatureRepresentation":
            feat_rep_pcs.setdefault(resolve_ecore(fact.feature), []).append(
                fact.condition
            )

    ops_by_cls: dict[Any, list[Any]] = {}
    for cop in cap_model.operations:
        ops_by_cls.setdefault(resolve_ecore(cop.constructedClass), []).append(cop)

    for src_cls in sorted(
        {
            c
            for c in (set(req_cls_pcs.keys()) | set(rep_cls_pcs.keys()))
            if c is not None
        },
        key=lambda c: c.name,
    ):
        req_pcs = req_cls_pcs.get(src_cls, []) + rep_cls_pcs.get(src_cls, [])
        req_pc = eb.and_([eb.or_(req_pcs), avail_by_src.get(src_cls, eb.const(False))])
        # Display coverage
        disp_pc = eb.or_(class_rep_pcs.get(src_cls, []))
        _add_ob(
            "coverage",
            req_pc,
            eb.implies(req_pc, disp_pc),
            eb.and_([req_pc, eb.not_(disp_pc)]),
            eb.const(False),
            f"Display coverage for '{src_cls.name}'",
            [src_cls],
        )

        # Gather all structural features of src_cls (own + inherited + extended)
        all_sfs = list(src_cls.eAllStructuralFeatures())
        ancestor_names = {src_cls.name} | {st.name for st in src_cls.eAllSuperTypes()}
        for cd in val_lang.declarations:
            if (
                cd.role == "EStructuralFeature"
                and any(
                    cd.logicalKey.startswith(f"feat:{aname}.")
                    for aname in ancestor_names
                )
                and cd.sourceElement not in all_sfs
            ):
                all_sfs.append(cd.sourceElement)

        # Public feature default representation coverage (including optional!)
        mand_sfs: list[tuple[Any, Any]] = []
        for sf in all_sfs:
            sf_pc = avail_by_src.get(sf, eb.const(False))
            is_cont = isinstance(sf, EReference) and sf.containment
            if is_cont:
                continue
            int_pc = eb.or_(internal_pcs_by_el.get(sf, []))
            pub_pc = eb.and_([req_pc, sf_pc, eb.not_(int_pc)])
            rep_pc = eb.or_(feat_rep_pcs.get(sf, []))
            if isinstance(sf, EAttribute):  # E_c holds classes and attributes, not references
                # Where an explicit intention also requires sf (obligation below), that obligation alone
                # reports the missing representation: the union of failure conditions is unchanged.
                # (Formulas without explicit attribute intentions are left unchanged.)
                pub_only_pc = pub_pc
                if rep_feat_pcs.get(sf):
                    explicit_pc = eb.and_([eb.or_(rep_feat_pcs[sf]), sf_pc])
                    pub_only_pc = eb.and_([pub_pc, eb.not_(explicit_pc)])
                _add_ob(
                    "coverage",
                    pub_only_pc,
                    eb.implies(pub_only_pc, rep_pc),
                    eb.and_([pub_only_pc, eb.not_(rep_pc)]),
                    eb.const(False),
                    f"Public feature '{src_cls.name}.{sf.name}' representation",
                    [sf],
                )

            is_mand = (
                isinstance(sf, EAttribute)
                and sf.lower >= 1
                and not has_declared_default(sf)
            ) or (isinstance(sf, EReference) and not sf.containment and sf.lower >= 1)
            if is_mand:
                mand_sfs.append((sf, sf_pc))

        # ConstructorCoverage(C) & EveryEnabledConstructor(o)
        ops = ops_by_cls.get(src_cls, [])
        valid_op_pcs: list[Any] = []
        for cop in ops:
            init_map = {
                resolve_ecore(inf.feature): inf.condition
                for inf in cop.initializations
                if inf.guaranteesAllBranches
            }
            missing_conds = []
            for sf, sf_pc in mand_sfs:
                if sf not in init_map:
                    missing_conds.append(eb.not_(sf_pc))
                elif cop.modality == "graphical" and isinstance(sf, EReference):
                    # Graphical edge endpoint availability: an endpoint node mapping of the
                    # target class or of a subclass (RefDrawn)
                    ep_names = {k.name for k, _ in class_pcs if _conforms(k, sf.eType)}
                    ep_names.add(resolve_ecore(sf.eType).name)
                    ep_pc = eb.or_([pc for n in sorted(ep_names) for pc in endpoint_pcs_by_cls.get(n, [])])
                    missing_conds.append(eb.implies(sf_pc, ep_pc))
            adequate_o = eb.and_(missing_conds) if missing_conds else eb.const(True)
            valid_o = eb.and_([cop.condition, adequate_o])
            valid_op_pcs.append(valid_o)

            # EveryEnabledConstructor(o): if cop is enabled when C is required, it must be adequate!
            en_req = eb.and_(
                [
                    eb.or_(every_cls_pcs.get(src_cls, [])),
                    avail_by_src.get(src_cls, eb.const(False)),
                    cop.condition,
                ]
            )
            _add_ob(
                "construction_adequacy",
                en_req,
                eb.implies(en_req, adequate_o),
                eb.and_([en_req, eb.not_(adequate_o)]),
                eb.const(False),
                f"EveryEnabledConstructor '{cop.id}' for '{src_cls.name}'",
                [cop],
            )

        # ConstructorCoverage(C)
        if src_cls in req_cls_pcs:
            creq_pc = eb.and_(
                [
                    eb.or_(req_cls_pcs[src_cls]),
                    avail_by_src.get(src_cls, eb.const(False)),
                ]
            )
            cov_c = eb.or_(valid_op_pcs)
            _add_ob(
                "construction_adequacy",
                creq_pc,
                eb.implies(creq_pc, cov_c),
                eb.and_([creq_pc, eb.not_(cov_c)]),
                eb.const(False),
                f"ConstructorCoverage for '{src_cls.name}'",
                [src_cls],
            )

    # Explicit attribute representation intentions (independent of class-wide intentions and of
    # visibility, which only exempts attributes from the requirements implied by `initialize C`).
    for rel, intent_pcs in rep_feat_pcs.items():
        app = eb.and_([eb.or_(intent_pcs), avail_by_src.get(rel, eb.const(False))])
        rep_pc = eb.or_(feat_rep_pcs.get(rel, []))
        owner = getattr(getattr(rel, "eContainingClass", None), "name", "?")
        _add_ob(
            "coverage",
            app,
            eb.implies(app, rep_pc),
            eb.and_([app, eb.not_(rep_pc)]),
            eb.const(False),
            f"Required feature '{owner}.{rel.name}' representation",
            [rel],
        )

    # Realizable schema fragment (symbolic mirror of `symRealizable`, i.e. of `checkRealizable` in every
    # configuration): `real_pc` holds exactly in the configurations whose schema is realizable. Models are
    # forests: no root, no reachability, any class may be contained; required containment is acyclic.
    #
    # Fuel. The product check uses fuel N = the number of product classes, which varies by
    # configuration; Lean's `symRealizable` case-splits on it (`symWithLength`). Here the fuel is M = the
    # number of lifted class declarations, an upper bound of N in every configuration, and the result
    # equals the product check at fuel N in every configuration without structural failures (the only
    # ones where realizability affects the outcome: a structural failure makes the product INCOMPATIBLE in
    # both analyzers). In such a configuration every active reference has active owner and target
    # classes, so every class visited by the recursion is one of the N distinct active classes, and
    # mandWalk k c is antitone in k; a walk of N required roles visits N + 1 classes, hence repeats one
    # and extends to walks of every length, so mandWalk M c = mandWalk N c.
    # Subformulas are shared per (fuel, class) through the memo table below.
    n_fuel = len(class_pcs)
    real_terms: list[Any] = []  # each term holds in the configurations violating one condition
    ref_decls: list[tuple[Any, Any, Any]] = []  # (owner class, reference, availability), every reference
    attr_decls: list[tuple[Any, Any, Any]] = []  # (owner class, attribute, availability)
    for cd in val_lang.declarations:
        if cd.role != "EClass":
            continue
        sc_cls = resolve_ecore(cd.sourceElement)
        for sf in sc_cls.eStructuralFeatures:
            sf_pc = avail_by_src.get(sf, cd.availability)
            (ref_decls if isinstance(sf, EReference) else attr_decls).append((sc_cls, sf, sf_pc))
    for m_ in lfam.modules:
        for ac_ in m_.abstractContributions:
            if ac_.eClass.name == "ExtendClass":
                for sf in ac_.features:
                    sf_pc = avail_by_src.get(sf, eb.const(False))
                    (ref_decls if isinstance(sf, EReference) else attr_decls).append(
                        (resolve_ecore(ac_.target), sf, sf_pc))
    cls_avail: dict[Any, list[Any]] = {}
    for k_src, k_pc in class_pcs:
        cls_avail.setdefault(k_src, []).append(k_pc)

    def _cls_pc(c: Any) -> Any:
        return eb.or_(cls_avail.get(resolve_ecore(c), []))

    def _distinct(keyed: list[tuple[Any, Any]]) -> None:  # symDistinctIds
        by_key: dict[Any, list[Any]] = {}
        for key, pc in keyed:
            by_key.setdefault(key, []).append(pc)
        for pcs in by_key.values():
            real_terms.extend(eb.and_([a, b]) for i, a in enumerate(pcs) for b in pcs[i + 1:])

    _distinct([(k.name, pc) for k, pc in class_pcs])
    _distinct([((o.name, sf.name), pc) for o, sf, pc in attr_decls])
    _distinct([((o.name, sf.name), pc) for o, sf, pc in ref_decls])
    for k_src, k_pc in class_pcs:
        if k_src.abstract or k_src.interface or k_src.eSuperTypes:  # concrete, no inheritance
            real_terms.append(k_pc)
    for o, sf, pc in attr_decls + ref_decls:
        if feature_outside_abstraction(sf):  # constructs outside the abstraction
            real_terms.append(pc)
        real_terms.append(eb.and_([pc, eb.not_(_cls_pc(o))]))  # owner declared
        if isinstance(sf, EReference):
            real_terms.append(eb.and_([pc, eb.not_(_cls_pc(sf.eType))]))  # target declared
    conts = [(resolve_ecore(o), sf, resolve_ecore(sf.eType), pc) for o, sf, pc in ref_decls if sf.containment]
    mand_memo: dict[tuple[int, Any], Any] = {}

    def _mand(k: int, c: Any) -> Any:  # symMandWalk
        if k == 0:
            return eb.const(True)
        if (k, c) not in mand_memo:
            mand_memo[(k, c)] = eb.or_(
                [eb.and_([pc, _mand(k - 1, t)]) for o, sf, t, pc in conts if o is c and sf.lower >= 1])
        return mand_memo[(k, c)]

    for k_src, k_pc in class_pcs:
        real_terms.append(eb.and_([k_pc, _mand(n_fuel, k_src)]))

    # 7. Reference-site addressability (semantic admissibility independent of concrete syntax!)
    unique_pcs_by_attr: dict[Any, list[Any]] = {}
    # presence invariants of the owner listing only one attribute force it present (isAttrForcedPresent)
    forcing_pcs_by_attr: dict[Any, list[Any]] = {}
    presence_cs: list[tuple[Any, Any, list[Any]]] = []  # (module condition, owner, attributes)
    for m in lfam.modules:
        mpc = mod_act.get(m.id, eb.const(False))
        for cst in m.constraints:
            if cst.eClass.name == "PresenceConstraint":
                attrs = [resolve_ecore(a) for a in cst.attributes]
                presence_cs.append((mpc, resolve_ecore(cst.owner), attrs))
                if attrs and all(a is attrs[0] for a in attrs) and resolve_ecore(cst.owner) is attrs[0].eContainingClass:
                    forcing_pcs_by_attr.setdefault(attrs[0], []).append(mpc)
                continue
            if cst.eClass.name == "UniqueNameConstraint":
                why_unsup = key_unsupported(cst)
                if why_unsup:
                    _add_unsup(mpc, f"Unsupported {why_unsup}", [cst])
                    continue
                unique_pcs_by_attr.setdefault(resolve_ecore(cst.attribute), []).append(
                    mpc
                )
    # Presence invariants list attributes, all declared on their class
    attr_owner = {sf: o for o, sf, _ in attr_decls}
    for inv_pc, owner, attrs in presence_cs:
        if not attrs or any(attr_owner.get(a) is not owner for a in attrs):
            real_terms.append(inv_pc)
        else:
            real_terms.append(eb.and_([inv_pc, eb.not_(eb.and_([avail_by_src.get(a, eb.const(False)) for a in attrs]))]))
    # OpaqueKeysOk: a key over an opaque datatype leaves the realizable fragment
    real_terms.extend(pc for attr, pcs in unique_pcs_by_attr.items() if is_opaque_attribute(attr) for pc in pcs)
    real_pc = eb.not_(eb.or_(real_terms))

    for areq_pc, areq in addr_reqs:
        src_ref = resolve_ecore(areq.reference)
        if not isinstance(src_ref, EReference):
            continue
        ref_pc = avail_by_src.get(src_ref, eb.const(False))
        tgt_cls = resolve_ecore(src_ref.eType)
        sites_for_ref = [
            rsc for rsc in cap_model.sites if resolve_ecore(rsc.site.feature) is src_ref
        ]

        # Group ReferenceSiteCapabilities by ReferenceSite
        rsc_by_site: dict[Any, list[Any]] = {}
        for rsc in sites_for_ref:
            rsc_by_site.setdefault(resolve_ecore(rsc.site), []).append(rsc)

        site_active_pcs: list[Any] = []
        site_active_and_good_pcs: list[Any] = []
        site_inactive_or_proved_pcs: list[Any] = []
        tw_eligible_pcs: dict[Any, list[Any]] = {}  # symTwEligible per naming attribute
        tw_bad_bindings: list[Any] = []  # active non-global or unsupported-domain bindings

        for site_obj, rsc_list in rsc_by_site.items():
            s_act = eb.or_([rsc.condition for rsc in rsc_list])
            site_active_pcs.append(s_act)

            # Per-site classification (mirrors productSiteDesignOk / productSiteIncompat):
            #   good_site    : some active global binding satisfies the sufficient design contract
            #   proved_site  : no binding at all, or realizable schema and every binding is global yet failing
            sc_list = scope_by_site.get(site_obj, [])
            good_for_site_variants: list[Any] = []
            unprovable_pcs: list[Any] = []  # non-global bindings: outside the exact fragment
            any_binding = eb.or_([sc_pc for sc_pc, _ in sc_list]) if sc_list else eb.const(False)
            for sc_pc, sc_obj in sc_list:
                if sc_obj.scopeExpr.kind != ScopeKind.GLOBAL:
                    _add_unsup(eb.and_([areq_pc, ref_pc, sc_pc, eb.or_([rsc.condition for rsc in rsc_list])]),
                               f"Unsupported scope kind '{sc_obj.scopeExpr.kind.name}' in '{sc_obj.id}'",
                               [sc_obj], category="unsupported_scope")  # fmt: skip
                    unprovable_pcs.append(sc_pc)
                    tw_bad_bindings.append(eb.and_([s_act, sc_pc]))
                    continue
                nattr = resolve_ecore(sc_obj.namingAttribute)
                why_unsup = naming_attribute_unsupported(nattr)
                if why_unsup:  # local unsupported obligation: never a proved failure
                    _add_unsup(eb.and_([areq_pc, ref_pc, sc_pc, eb.or_([rsc.condition for rsc in rsc_list])]),
                               f"Unsupported {why_unsup}", [sc_obj], category="unsupported_scope")  # fmt: skip
                    unprovable_pcs.append(sc_pc)
                    tw_bad_bindings.append(eb.and_([s_act, sc_pc]))
                    continue
                # stored-value semantics: a defaulted attribute may be absent, so it is not forced present
                forced_pc = eb.or_([eb.const(
                    isinstance(nattr, EAttribute) and nattr.lower >= 1 and not has_declared_default(nattr)
                ), *forcing_pcs_by_attr.get(nattr, [])])
                # uniqueness is a key (forest models: no single-instance class, `no_single_instance_class`)
                is_uniq = eb.or_(unique_pcs_by_attr.get(nattr, []))

                # Semantic admissibility = attribute + constraints ONLY (independent of concrete syntax!)
                id_restr_pc = eb.or_(
                    [
                        apc
                        for apc, dom in lex_cst_by_attr.get(nattr, [])
                        if dom == LexDom.ID
                    ]
                )

                # Terminal covers the admissible domain (domainLeq): ID under an identifier
                # restriction and STRING without one (integer names are unsupported above)
                acc_pcs = []
                for rsc in rsc_list:
                    tname = terminal_kind(rsc.acceptedTerminal) or ""
                    if domain_covered("STRING", tname):
                        acc_pcs.append(rsc.condition)
                    elif domain_covered("ID", tname):
                        acc_pcs.append(eb.and_([rsc.condition, id_restr_pc]))
                site_lex_ok = eb.or_(acc_pcs)
                good_for_site_variants.append(
                    eb.and_([sc_pc, forced_pc, is_uniq, site_lex_ok])
                )
                tw_eligible_pcs.setdefault(nattr, []).append(eb.and_([s_act, sc_pc, is_uniq, site_lex_ok]))

            good_site = eb.or_(good_for_site_variants)
            unprovable_active = eb.or_(unprovable_pcs)
            proved_site = eb.or_(
                [
                    eb.not_(any_binding),
                    eb.and_(
                        [real_pc, eb.not_(unprovable_active), eb.not_(good_site)]
                    ),
                ]
            )
            site_active_and_good_pcs.append(eb.and_([s_act, good_site]))
            site_inactive_or_proved_pcs.append(
                eb.or_([eb.not_(s_act), proved_site])
            )

            if areq.mode == AddrMode.EVERY_ACTIVE_SITE:
                app = eb.and_([areq_pc, s_act])
                _add_ob(
                    "addressability",
                    app,
                    eb.implies(app, good_site),
                    eb.and_([app, proved_site]),
                    eb.const(False),
                    f"Addressability at site '{site_obj.id}'",
                    [site_obj],
                    unknown_cond=eb.and_(
                        [app, eb.not_(good_site), eb.not_(proved_site)]
                    ),
                )

        if areq.requireSite:
            req_site_app = eb.and_([areq_pc, ref_pc])
            any_site_act = eb.or_(site_active_pcs)
            _add_ob(
                "addressability",
                req_site_app,
                eb.implies(req_site_app, any_site_act),
                eb.and_([req_site_app, eb.not_(any_site_act)]),
                eb.const(False),
                f"AddressabilityRequirement '{areq.id}' requires an active ReferenceSite for '{src_ref.name}'",
                [areq],
            )

        if areq.mode == AddrMode.EVERY_ACTIVE_SITE:
            pass  # per-site obligations added in the site loop above
        elif areq.mode == AddrMode.SOME_ACTIVE_SITE_ALL_TARGETS:
            if site_active_pcs:
                any_act = eb.and_([areq_pc, eb.or_(site_active_pcs)])
                some_good = eb.or_(site_active_and_good_pcs)
                all_proved = eb.and_(site_inactive_or_proved_pcs)
                _add_ob(
                    "addressability",
                    any_act,
                    eb.implies(any_act, some_good),
                    eb.and_([any_act, all_proved]),
                    eb.const(False),
                    f"SomeSite addressability for '{src_ref.name}'",
                    [areq],
                    unknown_cond=eb.and_(
                        [any_act, eb.not_(some_good), eb.not_(all_proved)]
                    ),
                )
        elif areq.mode == AddrMode.EVERY_TARGET_SOME_SITE:
            # Exact target-wise analysis (symTwGuaranteed / symTwIncompat): an eligible attribute is
            # required without default, or a presence invariant applying to the target class lists only
            # eligible attributes; a failure is proved on a realizable schema whose active bindings are all
            # global with supported naming domains.
            if site_active_pcs:
                any_act = eb.and_([areq_pc, eb.or_(site_active_pcs)])

                def _elig(a: Any) -> Any:
                    return eb.or_(tw_eligible_pcs.get(a, []))

                def _inherits(c: Any, owner: Any) -> bool:
                    return c is owner or owner in c.eAllSuperTypes()

                guaranteed = eb.or_(
                    [
                        _elig(a)
                        for a in tw_eligible_pcs
                        if isinstance(a, EAttribute) and a.lower >= 1 and not has_declared_default(a)
                    ]
                    + [
                        eb.and_([inv_pc, *[_elig(a) for a in attrs]])
                        for inv_pc, owner, attrs in presence_cs
                        if tgt_cls is not None and owner is not None and _inherits(tgt_cls, owner)
                    ]
                )
                proved = eb.and_([any_act, real_pc, eb.not_(eb.or_(tw_bad_bindings)), eb.not_(guaranteed)])
                _add_ob(
                    "addressability",
                    any_act,
                    eb.implies(any_act, guaranteed),
                    proved,
                    eb.const(False),
                    f"Target-wise addressability for '{src_ref.name}'",
                    [areq],
                    unknown_cond=eb.and_([any_act, eb.not_(guaranteed), eb.not_(proved)]),
                )
        else:
            raise ValueError(f"Unknown addressability mode {areq.mode!r} of '{areq.id}'")

    # 8. Build 4-way OutcomeRegions. Precedence: outside the abstraction > INCOMPATIBLE >
    # UNSUPPORTED (non-global bindings on intended sites) > UNDETERMINED > COMPATIBLE
    u_outside = eb.or_([ob.unsupportedCondition for ob in cmod.obligations
                        if ob.category != "unsupported_scope"])  # fmt: skip
    u_scope = eb.or_([ob.unsupportedCondition for ob in cmod.obligations
                      if ob.category == "unsupported_scope"])  # fmt: skip
    b_raw = eb.or_([ob.failCondition for ob in cmod.obligations])
    d_raw = eb.or_([ob.unknownCondition for ob in cmod.obligations])

    phi_i = eb.and_([eb.not_(u_outside), b_raw])
    phi_u = eb.and_([eb.not_(phi_i), eb.or_([u_outside, u_scope])])
    phi_d = eb.and_([eb.not_(phi_u), eb.not_(phi_i), d_raw])
    phi_c = eb.and_([eb.not_(phi_u), eb.not_(phi_i), eb.not_(phi_d)])

    for okind, cond in [
        (OutKind.UNSUPPORTED, phi_u),
        (OutKind.INCOMPATIBLE, phi_i),
        (OutKind.UNDETERMINED, phi_d),
        (OutKind.COMPATIBLE, phi_c),
    ]:
        cmod.outcomeRegions.append(
            reg.create("analysis", "OutcomeRegion", outcome=okind, condition=cond)
        )

    return cmod


def _sites_of(pr: Any) -> list[Any]:
    sites: list[Any] = []
    _collect_prod_semantics(pr.body, [], sites, [])
    return sites


def solve_compatibility(
    cmod: Any,
    fm_z3: z3.BoolRef,
) -> dict[str, Any]:
    """Solve all 4 OutcomeRegions against fm_z3 and verify exact 4-way partition."""
    sym_map: dict[str, z3.BoolRef] = {
        f.name: z3.Bool(f.name) for f in cmod.family.featureModel.features
    }
    memo: dict[str, z3.BoolRef] = {}
    z3_by_out: dict[str, z3.BoolRef] = {}

    for oreg in cmod.outcomeRegions:
        z3_expr = bexpr_to_z3(oreg.condition, sym_map, memo)
        z3_by_out[oreg.outcome.name] = z3_expr
        s = z3.Solver()
        s.add(fm_z3, z3_expr)
        chk = s.check()
        oreg.solverStatus = str(chk).upper()
        oreg.isSatisfiable = chk == z3.sat

    # Conservative exclusion target: checked composition or structural failure (B) together with
    # established incompatibility. B is excluded even where an unsupported construct makes the
    # outcome UNSUPPORTED: unsupported precedence must not let a failed composition through.
    b_fail = [bexpr_to_z3(ob.failCondition, sym_map, memo) for ob in cmod.obligations
              if str(ob.category).endswith("structural")]  # fmt: skip
    z3_by_out["EXCLUDED"] = z3.Or(z3_by_out["INCOMPATIBLE"], *b_fail) if b_fail else z3_by_out["INCOMPATIBLE"]

    return {
        "sym_map": sym_map,
        "z3_by_out": z3_by_out,
        "sat": {o.outcome.name: o.isSatisfiable for o in cmod.outcomeRegions},
    }


def export_uvl_constraints(
    reg: MetamodelRegistry,
    cmod: Any,
    fm_z3: z3.BoolRef,
    solve_info: dict[str, Any],
    orig_uvl_path: Path,
) -> list[str]:
    """
    Export locally literal-minimal UVL exclusion clauses from fm_z3 and the exclusion target
    (established incompatibility or a checked composition/structural failure).
    Handles all-incompatible (emits Root & !Root) and no-incompatible (emits nothing).
    """
    sym_map: dict[str, z3.BoolRef] = solve_info["sym_map"]
    phi_bad = solve_info["z3_by_out"]["EXCLUDED"]
    opt_features = sorted(
        f.name for f in cmod.family.featureModel.features if not f.isRoot
    )
    root_name = next(f.name for f in cmod.family.featureModel.features if f.isRoot)
    pool = cmod.expressionPool
    feat_map = {f.name: f for f in cmod.family.featureModel.features}
    eb = ExpressionBuilder(reg, pool, feat_map)

    cmod.derivedConstraints.clear()
    uvl_clauses: list[str] = []
    blocker = z3.BoolVal(True)
    idx = 0

    while True:
        s = z3.Solver()
        s.add(fm_z3, phi_bad, blocker)
        chk = s.check()
        if chk == z3.unknown:
            raise RuntimeError(
                "Z3 returned unknown while exporting compatibility constraints"
            )
        if chk != z3.sat:
            break
        model = s.model()
        cube_lits = [
            sym_map[f]
            if z3.is_true(model.eval(sym_map[f], model_completion=True))
            else z3.Not(sym_map[f])
            for f in opt_features
        ]
        kept: list[Any] = list(cube_lits)
        for i in range(len(cube_lits)):
            cand = [kept[j] for j in range(len(kept)) if j != i and kept[j] is not None]
            sc = z3.Solver()
            sc.add(fm_z3, z3.Not(phi_bad))
            if cand:
                sc.add(z3.And(*cand))
            chk_c = sc.check()
            if chk_c == z3.unknown:
                raise RuntimeError(
                    "Z3 returned unknown while minimizing compatibility clause"
                )
            if chk_c == z3.unsat:
                kept[i] = None
        minimal = [l for l in kept if l is not None]

        if not minimal:
            # All FM-valid configurations are incompatible!
            uvl_str = f"{root_name} & !{root_name}"
            uvl_clauses.append(uvl_str)
            cmod.derivedConstraints.append(
                reg.create(
                    "analysis",
                    "DerivedConstraint",
                    id="dc_contradiction",
                    formula=eb.const(False),
                    uvlText=uvl_str,
                )
            )
            break

        disj_parts = []
        bexpr_parts = []
        for lit in minimal:
            if z3.is_not(lit):
                fn = str(lit.arg(0))
                disj_parts.append(fn)
                bexpr_parts.append(eb.feat(fn))
            else:
                fn = str(lit)
                disj_parts.append(f"!{fn}")
                bexpr_parts.append(eb.not_(eb.feat(fn)))
        disj_parts.sort()
        uvl_str = " | ".join(disj_parts)
        uvl_clauses.append(uvl_str)
        idx += 1
        cmod.derivedConstraints.append(
            reg.create(
                "analysis",
                "DerivedConstraint",
                id=f"dc_{idx}",
                formula=eb.or_(bexpr_parts),
                uvlText=uvl_str,
            )
        )
        blocker = z3.And(blocker, z3.Not(z3.And(*minimal)))

    return drop_implied_clauses(cmod, fm_z3, sym_map, uvl_clauses)


def drop_implied_clauses(
    cmod: Any, fm_z3: z3.BoolRef, sym_map: dict[str, z3.BoolRef], uvl_clauses: list[str]
) -> list[str]:
    """Deterministic final pass of the export: the greedy cube enumeration is locally minimal per clause, but
    depending on Z3's model choices it can keep a clause implied by the feature model and the other clauses.
    In a fixed order (sorted clause text), drop every clause implied by F and the clauses still kept; the
    conjunction, hence the exported constraint, is unchanged."""
    if len(uvl_clauses) < 2:
        return uvl_clauses
    kept = sorted(set(uvl_clauses))
    for text in list(kept):
        others = [c for c in kept if c != text]
        s = z3.Solver()
        s.add(fm_z3, *[_parse_uvl_clause(c, sym_map) for c in others], z3.Not(_parse_uvl_clause(text, sym_map)))
        chk = s.check()
        if chk == z3.unknown:
            raise RuntimeError("Z3 returned unknown while removing implied clauses")
        if chk == z3.unsat:
            kept.remove(text)
    keep = set(kept)
    for dc in list(cmod.derivedConstraints):
        if dc.uvlText not in keep:
            cmod.derivedConstraints.remove(dc)
    return [c for c in uvl_clauses if c in keep]


def evaluate_compat_outcome(cmod: Any, cfg_map: dict[str, bool]) -> str:
    """Canonically evaluate CompatibilityModel 4-way OutcomeRegions (no Z3)."""
    memo: dict[int, bool] = {}  # the regions share their subexpressions
    hits = [
        oreg.outcome.name
        for oreg in cmod.outcomeRegions
        if eval_bexpr(oreg.condition, cfg_map, memo)
    ]
    if len(hits) != 1:
        raise AssertionError(
            f"OutcomeRegions must partition the configuration space, got {hits} for {cfg_map}"
        )
    return hits[0]


def _parse_uvl_clause(text: str, sym_map: dict[str, z3.BoolRef]) -> z3.BoolRef:
    """Parse an exported clause ('a | !b' or 'Root & !Root') independently of the formula objects."""
    if " & " in text:
        pos, neg = (part.strip() for part in text.split(" & "))
        if neg != f"!{pos}":
            raise ValueError(f"Unsupported conjunctive clause {text!r}")
        return z3.BoolVal(False)
    lits = []
    for part in text.split(" | "):
        part = part.strip()
        lits.append(z3.Not(sym_map[part[1:]]) if part.startswith("!") else sym_map[part])
    return cast(z3.BoolRef, z3.Or(*lits))


def verify_export_equivalence(
    fm_z3: z3.BoolRef, solve_info: dict[str, Any], uvl_clauses: list[str]
) -> dict[str, Any]:
    """Prove that the exported clauses exclude exactly the configurations to exclude.

    Checks, under the feature model F with phi_I the exclusion target (incompatible outcome or failed
    composition/structural obligation, see ``solve_compatibility``):
      soundness:     F and phi_I and AND(clauses) is unsatisfiable (no incompatible product survives);
      completeness:  F and not phi_I and not AND(clauses) is unsatisfiable (no other product is excluded).
    A solver answer of ``unknown`` is reported as such and never counts as a proof.
    """
    sym_map = solve_info["sym_map"]
    phi_bad = solve_info["z3_by_out"]["EXCLUDED"]
    conj = (
        z3.And(*[_parse_uvl_clause(c, sym_map) for c in uvl_clauses])
        if uvl_clauses
        else z3.BoolVal(True)
    )
    result: dict[str, Any] = {}
    for name, extra in (
        ("soundness", [phi_bad, conj]),
        ("completeness", [z3.Not(phi_bad), z3.Not(conj)]),
    ):
        solver = z3.Solver()
        solver.add(fm_z3, *extra)
        result[name] = str(solver.check())  # "unsat" is the proof
    result["equivalent"] = all(result[k] == "unsat" for k in ("soundness", "completeness"))
    return result
