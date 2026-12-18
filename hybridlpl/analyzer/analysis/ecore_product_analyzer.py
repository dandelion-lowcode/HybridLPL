"""Independent product-level Ecore analyzer (V7 Phase D).

Operates strictly on DerivedLanguage + product EPackage (never invokes lifted_ir
or ecore_symbolic_analyzer).
"""

from __future__ import annotations

from typing import Any

from pyecore.ecore import EAttribute, EReference

from analysis.ecore_capabilities import (
    _collect_prod_semantics,
    _collect_unsupported_nodes,
    _definite_init_features,
)
from analysis.supported_fragment import (
    domain_covered,
    feature_outside_abstraction,
    relaxed_multiplicity,
    terminal_kind,
    assignment_terminal_status,
    key_unsupported,
    is_opaque_attribute,
    naming_attribute_unsupported,
    naming_domain,
    tool_input_ok,
    visibility_unsupported,
)
from analysis.nested_fragment import NestedSchema, roles_of
from models.ecore_registry import MetamodelRegistry
from models.ecore_utils import has_declared_default


def _ref_edge_violations(
    mp: Any, pcls: Any, pfeat: Any, conforms: Any, mapping_set: set[Any]
) -> list[str]:
    """Well-formedness violations of an active ``ReferenceEdgeMapping`` in a product."""
    out: list[str] = []
    owner = pcls(mp.domainClass)
    ref = pfeat(mp.reference)
    if owner is None or ref is None:
        return [f"Reference edge '{mp.id}' references inactive '{mp.domainClass.name}.{mp.reference.name}'"]
    if not isinstance(ref, EReference) or ref.containment or ref not in owner.eAllStructuralFeatures():
        out.append(f"Reference edge '{mp.id}' requires a non-containment reference of '{owner.name}'")
    tgt_cls: Any = ref.eType if isinstance(ref, EReference) else None
    for role, nm, expected in (("source", mp.sourceNode, owner), ("target", mp.targetNode, tgt_cls)):
        n_cls = pcls(nm.domainClass) if nm.eClass.name == "NodeMapping" else None
        if nm not in mapping_set or n_cls is None:
            out.append(f"Reference edge '{mp.id}' {role} '{nm.id}' is not an active node mapping")
        elif expected is None or not conforms(n_cls, expected):
            out.append(
                f"Reference edge '{mp.id}' {role} node class '{n_cls.name}' does not conform to "
                f"'{getattr(expected, 'name', None)}'"
            )
    for lbl in mp.labels:
        la = pfeat(lbl.attribute)
        if la is None:
            out.append(f"Reference edge '{mp.id}' references inactive label '{lbl.attribute.name}'")
        elif not isinstance(la, EAttribute) or tgt_cls is None or la not in tgt_cls.eAllStructuralFeatures():
            out.append(f"Reference edge '{mp.id}' label '{la.name}' is not an attribute of the reference target")
    return out


def analyze_product_ecore(
    reg: MetamodelRegistry,
    lfam: Any | None,
    dlang: Any,
    ctx: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Independently analyze a composed DerivedLanguage product Ecore model."""
    OutKind = reg.cls("analysis", "OutcomeKind")
    ScopeKind = reg.cls("constraints", "ScopeKind")
    VisKind = reg.cls("constraints", "VisibilityKind")
    LexDom = reg.cls("constraints", "LexicalDomain")
    AddrMode = reg.cls("constraints", "AddressabilityMode")

    unsupported: list[str] = []  # constructs outside the formal abstraction: dominate every finding
    # non-global bindings on active sites of intended references (productUnsupported): an
    # established incompatibility takes precedence over them
    scope_unsupported: list[str] = []
    relaxed: list[str] = []  # reference multiplicities relaxed to a supported flavor (reported only)
    structural: list[str] = [
        d.message for d in dlang.diagnostics if d.severity == "ERROR"
    ]
    coverage: list[str] = []
    initialization: list[str] = []
    addressability: list[str] = []  # established (justified) addressability failures
    undetermined: list[str] = []  # failed sufficient condition without a justified violation
    exact_failures: list[str] = []  # reasons the product is outside the exact fragment

    prod_pkg = dlang.productPackage
    prod_classes = {c.name: c for c in prod_pkg.eClassifiers} if prod_pkg else {}
    prod_cls_set = set(prod_classes.values())
    prod_feat_set = {sf for pc in prod_cls_set for sf in pc.eStructuralFeatures}

    ctx = ctx or {}
    src_to_prod_cls = ctx.get("src_to_prod_cls", {})
    src_to_prod_feat = ctx.get("src_to_prod_feat", {})

    def _pcls(c: Any) -> Any:
        if c is None:
            return None
        if c in prod_cls_set:
            return c
        return src_to_prod_cls.get(c)

    def _pfeat(f: Any) -> Any:
        if f is None:
            return None
        if f in prod_feat_set:
            return f
        return src_to_prod_feat.get(f)

    def _conforms(c: Any, d: Any) -> bool:
        """Every instance of `c` is an instance of `d` (`c` is `d` or one of its subclasses)."""
        return c is d or d in c.eAllSuperTypes()

    mappings = [m for gf in dlang.graphicalFragments for m in gf.mappings]
    tools = [t for gf in dlang.graphicalFragments for t in gf.tools]
    productions = [p for tf in dlang.grammarFragments for p in tf.productions]
    all_terminals = {t for tf in dlang.grammarFragments for t in tf.terminals}
    terminals = {t.name: t for tf in dlang.grammarFragments for t in tf.terminals}
    attachments = [a for itg in dlang.integrationFragments for a in itg.attachments]
    scopes = [s for itg in dlang.integrationFragments for s in itg.scopes]
    constraints = list(dlang.semanticConstraints)
    intentions = list(dlang.intentions)
    # Lexical restrictions per product attribute (a refinement is a LexicalDomainConstraint of the product)
    lex_restrictions: dict[Any, list[str]] = {}
    for cst in constraints:
        if cst.eClass.name == "LexicalDomainConstraint" and _pfeat(cst.attribute) is not None:
            lex_restrictions.setdefault(_pfeat(cst.attribute), []).append(cst.domain.name)

    # 1. Abstract-syntax fragment checks. Several containments with the same owner and target class are
    # supported (Lean selects a containment by its reference id).
    for cname, pc in prod_classes.items():
        for sf in pc.eStructuralFeatures:
            note = relaxed_multiplicity(sf)
            if note:
                relaxed.append(note)
            if isinstance(sf, EReference) and not sf.containment and sf.upper == 0 and sf.lower > 0:
                structural.append(
                    f"Inconsistent bounds on '{cname}.{sf.name}' (lower={sf.lower} > upper=0)"
                )

    # 2. Graphical mappings & tools (preserving ALL mappings!). Reference edges draw stored targets of
    # a reference (no containment, no representation): they are checked separately below.
    mapping_set = set(mappings)
    ref_edges = [m for m in mappings if m.eClass.name == "ReferenceEdgeMapping"]
    object_mappings = [m for m in mappings if m.eClass.name != "ReferenceEdgeMapping"]
    endpoint_classes: set[Any] = set()
    for mp in object_mappings:
        dcls = _pcls(mp.domainClass)
        cref = _pfeat(mp.containment)
        if dcls is None:
            structural.append(
                f"Graphical mapping '{mp.id}' targets inactive EClass '{mp.domainClass.name}'"
            )
            continue
        if (
            cref is None
            or not isinstance(cref, EReference)
            or not cref.containment
            or not _conforms(dcls, cref.eType)
            or _pcls(cref.eContainingClass) is None
        ):
            structural.append(
                f"Graphical mapping '{mp.id}' uses invalid containment '{mp.containment.name}'"
            )
        dcls_feats = set(dcls.eAllStructuralFeatures())
        for lbl in mp.labels:
            la = _pfeat(lbl.attribute)
            if la is None:
                structural.append(
                    f"Graphical mapping '{mp.id}' references inactive label '{lbl.attribute.name}'"
                )
            elif not isinstance(la, EAttribute) or la not in dcls_feats:
                structural.append(
                    f"Graphical mapping '{mp.id}' label '{la.name}' does not belong to '{dcls.name}'"
                )
        if mp.eClass.name == "NodeMapping" and mp.isEndpointEligible:
            endpoint_classes.add(dcls)
        elif mp.eClass.name == "EdgeMapping":
            sf = _pfeat(mp.sourceFeature)
            tf = _pfeat(mp.targetFeature)
            if sf is None or tf is None:
                structural.append(
                    f"EdgeMapping '{mp.id}' references inactive source/target feature"
                )
            elif (
                not isinstance(sf, EReference)
                or sf.containment
                or sf not in dcls_feats
                or not isinstance(tf, EReference)
                or tf.containment
                or tf not in dcls_feats
            ):
                structural.append(
                    f"EdgeMapping '{mp.id}' source/target must be non-containment EReferences of '{dcls.name}'"
                )

    # Reference edges (well-formedness only): an active non-containment reference of the owner, active
    # source and target node mappings whose classes conform to the owner and to the reference target,
    # and labels that are attributes of the reference target.
    for re_mp in ref_edges:
        structural.extend(_ref_edge_violations(re_mp, _pcls, _pfeat, _conforms, mapping_set))
    for tl in tools:
        if tl.eClass.name in ("ConnectReference", "DisconnectReference") and (
            tl.mapping not in mapping_set or tl.mapping.eClass.name != "ReferenceEdgeMapping"
        ):
            structural.append(f"Tool '{tl.id}' targets inactive reference edge '{tl.mapping.id}'")

    # 3. Textual productions & terminals. Terminals are recognized by pattern plus decoding
    # (`terminal_kind`); an unrecognized terminal matters only where a site or assignment uses it.
    for tname, td in terminals.items():
        if tname in ("ID", "STRING", "INT") and bool(td.hidden):
            structural.append(f"Terminal '{tname}' hidden flag violates predefined fragment")

    # Reachability from active Attachments (TypedAttachment): a top-level attachment needs only its entry
    # production (its entries are top-level objects); an owner attachment also an active containment of
    # the owner whose target the production's class conforms to.
    prod_set = set(productions)
    attached_prods: set[Any] = set()
    queue: list[Any] = []
    for att in attachments:
        if att.containment is None:
            if att.entryProduction not in prod_set:
                structural.append(
                    f"Attachment '{att.id}' references inactive production '{att.entryProduction.name}'"
                )
            else:
                queue.append(att.entryProduction)
            continue
        oc = _pcls(att.ownerType)
        cf = _pfeat(att.containment)
        if oc is None or cf is None or not cf.containment:
            structural.append(
                f"Attachment '{att.id}' references inactive owner/containment"
            )
        elif cf not in oc.eAllStructuralFeatures():
            structural.append(
                f"Attachment '{att.id}' containment '{cf.name}' does not belong to owner '{oc.name}'"
            )
        elif cf.upper == 0:
            structural.append(
                f"Attachment '{att.id}' targets containment '{cf.name}' with upper=0"
            )
        elif att.entryProduction not in prod_set:
            structural.append(
                f"Attachment '{att.id}' references inactive production '{att.entryProduction.name}'"
            )
        else:
            ep_cls = _pcls(att.entryProduction.semanticType)
            if ep_cls is None or not _conforms(ep_cls, cf.eType):
                structural.append(
                    f"Attachment '{att.id}' production type mismatches containment target '{cf.eType.name}'"
                )
            queue.append(att.entryProduction)

    while queue:
        cur = queue.pop(0)
        if cur in attached_prods:
            continue
        attached_prods.add(cur)
        _, _, calls = [], [], []
        _collect_prod_semantics(cur.body, [], [], calls)
        for c in calls:
            if c.target in prod_set:
                queue.append(c.target)

    for pr in productions:
        st = _pcls(pr.semanticType)
        if st is None:
            structural.append(
                f"Production '{pr.name}' targets inactive EClass '{pr.semanticType.name}'"
            )
        if pr not in attached_prods:
            structural.append(
                f"Production '{pr.name}' is unreachable from any active Attachment"
            )

        assigns, sites, _ = [], [], []
        _collect_prod_semantics(pr.body, assigns, sites, [])
        unsup_nodes: list[Any] = []
        _collect_unsupported_nodes(pr.body, unsup_nodes)
        for un in unsup_nodes:
            unsupported.append(
                f"Unsupported grammar construct '{un.kind}' in production '{pr.name}'"
            )
        st_feats = set(st.eAllStructuralFeatures()) if st is not None else set()
        for aa in assigns:
            pa = _pfeat(aa.feature)
            if pa is None:
                structural.append(
                    f"Production '{pr.name}' assigns inactive attribute '{aa.feature.name}'"
                )
            elif not isinstance(pa, EAttribute) or (
                st is not None and pa not in st_feats
            ):
                structural.append(
                    f"Production '{pr.name}' attribute '{pa.name}' does not belong to '{getattr(st, 'name', None)}'"
                )
            else:
                terms = list(aa.terminals)
                for td in terms:
                    status = assignment_terminal_status(td, pa.eType)
                    if status == "unrecognized":
                        unsupported.append(f"Unrecognized terminal '{td.name}' assigning '{pa.name}'")
                    elif status == "incompatible":
                        structural.append(
                            f"Production '{pr.name}' terminal '{td.name}' incompatible with '{pa.name}'"
                        )
        for rs in sites:
            pf = _pfeat(rs.feature)
            pt = _pcls(rs.targetType)
            if pf is None or pt is None:
                structural.append(
                    f"ReferenceSite '{rs.id}' targets inactive feature/class"
                )
            elif (
                not isinstance(pf, EReference)
                or pf.containment
                or (st is not None and pf not in st_feats)
            ):
                structural.append(
                    f"ReferenceSite '{rs.id}' reference '{pf.name}' does not belong to '{getattr(st, 'name', None)}'"
                )
            elif pf.eType is not pt:
                structural.append(
                    f"ReferenceSite '{rs.id}' targetType '{pt.name}' mismatches '{pf.name}' type '{pf.eType.name}'"
                )
            elif pf.upper == 0:
                structural.append(
                    f"ReferenceSite '{rs.id}' populates '{pf.name}' with upper=0"
                )
            elif rs.terminal is not None and rs.terminal.name in terminals and terminal_kind(rs.terminal) is None:
                unsupported.append(f"Unrecognized terminal '{rs.terminal.name}' at reference site '{rs.id}'")
            elif (
                rs.terminal is None
                or rs.terminal.name not in terminals
                or terminal_kind(rs.terminal) not in ("ID", "STRING")
            ):
                structural.append(
                    f"ReferenceSite '{rs.id}' uses unsupported/inactive terminal '{getattr(rs.terminal, 'name', None)}'"
                )

    # 4. Scopes (detect missing, unsupported, or conflicting active scopes!). TypedBinding: the binding's
    # site is a site of some production of the product, and its naming attribute an attribute of the
    # site's target class; a binding whose site is absent makes the product ill-formed.
    present_sites = {st_node for pr in productions for st_node in _sites_of(pr)}
    scopes_by_site: dict[Any, list[Any]] = {}
    for sc in scopes:
        na = _pfeat(sc.namingAttribute)
        if sc.site is None or sc.site not in present_sites:
            structural.append(
                f"Scope '{sc.id}' binds site '{getattr(sc.site, 'id', None)}', which no production of the product declares"
            )
        if na is None:
            structural.append(
                f"Scope '{sc.id}' references inactive namingAttribute '{sc.namingAttribute.name}'"
            )
        elif sc.site is not None and sc.site in present_sites:
            st_tgt = _pcls(sc.site.targetType)
            if not isinstance(na, EAttribute) or (
                st_tgt is not None and na not in st_tgt.eAllStructuralFeatures()
            ):
                structural.append(
                    f"Scope '{sc.id}' namingAttribute '{na.name}' does not belong to target '{sc.site.targetType.name}'"
                )
            # Non-total naming attributes are an addressability matter (forced presence),
            # not a structural defect; see the addressability stage below.
        scopes_by_site.setdefault(sc.site, []).append(sc)

    for site, sc_list in scopes_by_site.items():
        if len(sc_list) > 1:
            nattrs = {s.namingAttribute for s in sc_list}
            skinds = {s.scopeExpr.kind for s in sc_list}
            if len(nattrs) > 1 or len(skinds) > 1:
                structural.append(
                    f"Conflicting active ScopeBindings on site '{site.id}'"
                )

    # 5. VisibilityOverrides & Constraints
    internal_elements: set[Any] = set()
    req_classes: set[Any] = set()
    every_classes: set[Any] = set()  # classes whose construction intention demands every enabled constructor
    rep_req_classes: set[Any] = set()
    rep_req_feats: set[Any] = set()
    addr_reqs: list[Any] = []
    for intent in intentions:
        ik = intent.eClass.name
        if ik == "VisibilityOverride" and intent.visibility != VisKind.PUBLIC:
            why_unsup = visibility_unsupported(intent)
            if why_unsup:
                unsupported.append(f"Unsupported {why_unsup}")
                continue
            pel = _pfeat(intent.element)
            if pel is not None:
                internal_elements.add(pel)
        elif ik == "ConstructionRequirement":
            el = intent.domainClass
            pel = _pcls(el)
            if pel is None:
                structural.append(
                    f"Intention '{intent.id}' references inactive element '{el.name}'"
                )
            else:
                req_classes.add(pel)
                if intent.mode is None or intent.mode.name == "EVERY_ENABLED":
                    every_classes.add(pel)
        elif ik == "RepresentationRequirement" and not intent.required:
            continue  # a disabled representation intention imposes nothing
        elif ik == "RepresentationRequirement":
            el = intent.element
            p_cls = _pcls(el)
            p_feat = _pfeat(el)
            if p_cls is None and p_feat is None:
                structural.append(
                    f"Intention '{intent.id}' references inactive element '{el.name}'"
                )
            elif p_cls is not None:
                rep_req_classes.add(p_cls)
            elif p_feat is not None:
                rep_req_feats.add(p_feat)
        elif ik == "AddressabilityRequirement":
            pref = _pfeat(intent.reference)
            if pref is None:
                structural.append(
                    f"AddressabilityRequirement '{intent.id}' references inactive '{intent.reference.name}'"
                )
            else:
                addr_reqs.append(intent)

    # 6. Coverage + ConstructorCoverage + EveryEnabledConstructor (Q50!)
    # Collect representations & constructors per class
    class_reps: dict[Any, list[Any]] = {}
    feat_reps: dict[Any, list[Any]] = {}
    ops_by_cls: dict[Any, list[tuple[str, Any, set[Any]]]] = {}

    for mp in object_mappings:  # a reference edge represents neither its owner nor its reference
        dc = _pcls(mp.domainClass)
        class_reps.setdefault(dc, []).append(mp)
        for lbl in mp.labels:
            feat_reps.setdefault(_pfeat(lbl.attribute), []).append(lbl)
        if mp.eClass.name == "EdgeMapping":
            feat_reps.setdefault(_pfeat(mp.sourceFeature), []).append(mp)
            feat_reps.setdefault(_pfeat(mp.targetFeature), []).append(mp)

    for tl in tools:
        if tl.eClass.name in ("CreateNode", "CreateEdge"):
            if tl.mapping not in mapping_set:
                structural.append(
                    f"Tool '{tl.id}' targets inactive mapping '{tl.mapping.id}'"
                )
                continue
            mp_dcls = _pcls(tl.mapping.domainClass)
            mp_feats = (
                set(mp_dcls.eAllStructuralFeatures()) if mp_dcls is not None else set()
            )
            init_feats = set()
            cref = _pfeat(tl.mapping.containment)
            if cref is None or cref.upper == 0:
                structural.append(
                    f"Tool '{tl.id}' creates into containment with upper=0 or inactive"
                )
            for ini in tl.initializations:
                pf = _pfeat(ini.feature)
                if pf is None or (mp_dcls is not None and pf not in mp_feats):
                    structural.append(
                        f"Tool '{tl.id}' initialization '{ini.feature.name}' does not belong to '{tl.mapping.domainClass.name}'"
                    )
                    continue
                if ini.sourceKind.name == "INPUT" and ini.inputBinding is not None:
                    # TypedGraph: the input domain equals the attribute's (refined) lexical domain
                    if not isinstance(pf, EAttribute) or not tool_input_ok(
                        ini.inputBinding.domain.name, pf, lex_restrictions.get(pf, [])
                    ):
                        structural.append(
                            f"Tool '{tl.id}' inputBinding '{ini.inputBinding.domain.name}' incompatible with '{pf.name}'"
                        )
                        continue
                if ini.sourceKind.name in ("ENDPOINT_SOURCE", "ENDPOINT_TARGET"):
                    if pf and any(_conforms(k, pf.eType) for k in endpoint_classes):
                        init_feats.add(pf)
                else:
                    init_feats.add(pf)
            ops_by_cls.setdefault(mp_dcls, []).append((tl.id, tl, init_feats))

    for pr in attached_prods:
        st = _pcls(pr.semanticType)
        class_reps.setdefault(st, []).append(pr)
        assigns, sites, _ = [], [], []
        _collect_prod_semantics(pr.body, assigns, sites, [])
        def_feats = {_pfeat(f) for f in _definite_init_features(pr.body)}
        init_feats = set()
        for aa in assigns:
            pf = _pfeat(aa.feature)
            feat_reps.setdefault(pf, []).append(aa)
            if pf in def_feats:
                init_feats.add(pf)
        for st_node in sites:
            pf = _pfeat(st_node.feature)
            feat_reps.setdefault(pf, []).append(st_node)
            if pf in def_feats:
                init_feats.add(pf)
        ops_by_cls.setdefault(st, []).append((pr.name, pr, init_feats))

    # Explicit attribute intentions apply regardless of visibility (visibility only exempts attributes
    # from the requirements implied by `initialize C`).
    for pf in rep_req_feats:
        if not feat_reps.get(pf):
            coverage.append(
                f"Required feature '{pf.eContainingClass.name}.{pf.name}' lacks concrete representation"
            )

    for pc in sorted(req_classes | rep_req_classes, key=lambda c: c.name):
        if pc not in internal_elements and not class_reps.get(pc):
            coverage.append(
                f"No display/textual representation for required class '{pc.name}'"
            )

        # `initialize C` also requires representation of every public attribute of C (including optional
        # ones). References are not representation requirements (E_c holds classes and attributes).
        pub_feats = [sf for sf in pc.eAllStructuralFeatures()
                     if isinstance(sf, EAttribute) and sf not in internal_elements]  # fmt: skip

        # Default coverage of all public attributes; an attribute that is also explicitly required is
        # reported once, by the explicit intention above (same missing representation)
        for pf in pub_feats:
            if not feat_reps.get(pf) and pf not in rep_req_feats:
                coverage.append(
                    f"Public feature '{pc.name}.{pf.name}' lacks concrete representation"
                )

    for pc in sorted(
        {c for c in (req_classes | set(ops_by_cls.keys())) if c is not None},
        key=lambda c: c.name,
    ):
        mand_feats: list[Any] = []
        for sf in pc.eAllStructuralFeatures():
            if isinstance(sf, EAttribute):
                if sf.lower >= 1 and not has_declared_default(sf):
                    mand_feats.append(sf)
            elif isinstance(sf, EReference) and not sf.containment:
                if sf.lower >= 1:
                    mand_feats.append(sf)

        # ConstructorCoverage(C) + EveryEnabledConstructor(o)
        ops = ops_by_cls.get(pc, [])
        mand_set = set(mand_feats)
        valid_ops = []
        for op_id, _, init_set in ops:
            missing = mand_set - init_set
            if missing and pc in every_classes:
                initialization.append(
                    f"Enabled constructor '{op_id}' for '{pc.name}' omits required features {[f.name for f in missing]}"
                )
            elif not missing:
                valid_ops.append(op_id)
        if pc in req_classes and not valid_ops:
            initialization.append(
                f"No valid construction operation initializes all required features of '{pc.name}'"
            )

    # 7. Reference-site addressability (semantic admissibility independent of concrete syntax!)
    unique_attrs: set[Any] = set()
    lex_id_attrs: set[Any] = set()
    # positive presence invariants: (owner class, attributes) with at least one attribute present
    presence: list[tuple[Any, list[Any]]] = []
    for cst in constraints:
        if cst.eClass.name == "PresenceConstraint":
            presence.append((_pcls(cst.owner), [_pfeat(a) for a in cst.attributes]))
            continue
        pa = _pfeat(cst.attribute)
        if pa is None:
            continue
        if cst.eClass.name == "UniqueNameConstraint":
            why_unsup = key_unsupported(cst)
            if why_unsup:
                unsupported.append(f"Unsupported {why_unsup}")
                continue
            unique_attrs.add(pa)
        elif cst.eClass.name == "LexicalDomainConstraint" and cst.domain == LexDom.ID:
            lex_id_attrs.add(pa)

    # Exact-fragment recognition (mirrors checkRealizable / RealizableSchema, the nested-containment
    # fragment of the mathematical development; inheritance and abstract classes are excluded).
    nested = NestedSchema(list(prod_pkg.eClassifiers) if prod_pkg else [], roles_of(list(prod_classes.values())))
    realizable_failures = _realizable_failures(prod_pkg, nested, presence) + [
        f"key on opaque attribute '{pa.eContainingClass.name}.{pa.name}'"
        for pa in unique_attrs if is_opaque_attribute(pa)
    ]
    realizable_ok = not realizable_failures

    def _body_ok(sc_obj: Any, st: Any, tgt_pc: Any) -> tuple[bool, list[str]]:
        """Sufficient design contract for one global binding (SiteDesignOk body)."""
        why: list[str] = []
        nattr = _pfeat(sc_obj.namingAttribute)
        if (
            nattr is None
            or not isinstance(nattr, EAttribute)
            or nattr not in tgt_pc.eAllStructuralFeatures()
        ):
            return False, ["naming attribute undeclared or not owned by target class"]
        # isAttrForcedPresent: required without default, or an invariant of the owner lists only it
        forced = (nattr.lower >= 1 and not has_declared_default(nattr)) or any(
            owner is nattr.eContainingClass and attrs and all(a is nattr for a in attrs)
            for owner, attrs in presence
        )
        if not forced:
            why.append(f"naming presence not forced for '{tgt_pc.name}.{nattr.name}'")
        # Uniqueness: a key (Ecore iD). Models are forests, so every class may have two instances
        # (`every_class_two_instances`): no single-instance class makes a non-key name unique.
        if nattr not in unique_attrs:
            why.append(f"missing global uniqueness on '{tgt_pc.name}.{nattr.name}'")
        admissible_dom = naming_domain(nattr, nattr in lex_id_attrs)
        if not domain_covered(admissible_dom, terminal_kind(st.terminal) or ""):
            why.append(
                f"site '{st.id}' accepts '{st.terminal.name}' but '{tgt_pc.name}.{nattr.name}' admits '{admissible_dom}'"
            )
        return not why, why

    def _eligible_attr(sc_obj: Any, st: Any, tgt_pc: Any) -> Any:
        """TwEligible: the naming attribute of a global binding with a supported naming domain whose
        only possible defect is presence (a key, covering terminal)."""
        if sc_obj.scopeExpr.kind != ScopeKind.GLOBAL:
            return None
        nattr = _pfeat(sc_obj.namingAttribute)
        if naming_attribute_unsupported(nattr):
            return None
        ok, why = _body_ok(sc_obj, st, tgt_pc)
        if ok or (why and all("presence not forced" in w for w in why)):
            return nattr
        return None

    def _classify_site(st: Any, tgt_pc: Any) -> tuple[bool, bool, list[str]]:
        """Return (design_ok, proved_incompat, reasons) for one active site."""
        sc_list = scopes_by_site.get(st, [])
        if not sc_list:
            return False, True, [f"no ScopeBinding for active site '{st.id}'"]
        reasons: list[str] = []
        any_ok = False
        all_global_failing = True
        for sc_obj in sc_list:
            if sc_obj.scopeExpr.kind != ScopeKind.GLOBAL:
                all_global_failing = False
                reasons.append(f"non-global scope on site '{st.id}'")
                msg = f"Unsupported scope kind '{sc_obj.scopeExpr.kind.name}' in '{sc_obj.id}'"
                if msg not in scope_unsupported:
                    scope_unsupported.append(msg)
                continue
            why_unsup = naming_attribute_unsupported(_pfeat(sc_obj.namingAttribute))
            if why_unsup:  # local unsupported obligation: never a proved failure
                msg = f"Unsupported {why_unsup} on site '{st.id}'"
                if msg not in scope_unsupported:
                    scope_unsupported.append(msg)
                all_global_failing = False
                continue
            ok, why = _body_ok(sc_obj, st, tgt_pc)
            if ok:
                any_ok = True
                all_global_failing = False
            else:
                reasons.extend(why)
        proved = (not any_ok) and all_global_failing and realizable_ok
        return any_ok, proved, reasons

    if addr_reqs and not realizable_ok:
        exact_failures.extend(f"schema not realizable: {r}" for r in realizable_failures)

    for areq in addr_reqs:
        prod_ref = _pfeat(areq.reference)
        if prod_ref is None:
            continue
        tgt_pc = prod_ref.eType
        active_sites = [
            st
            for pr in attached_prods
            for st in _sites_of(pr)
            if _pfeat(st.feature) is prod_ref
        ]
        if not active_sites:
            if areq.requireSite:
                addressability.append(
                    f"AddressabilityRequirement '{areq.id}' requires an active ReferenceSite for '{prod_ref.name}', but none is active"
                )
            continue

        verdicts = [(st, *_classify_site(st, tgt_pc)) for st in active_sites]
        if areq.mode == AddrMode.EVERY_ACTIVE_SITE:
            for st, ok, proved, why in verdicts:
                if ok:
                    continue
                msg = f"site '{st.id}': " + "; ".join(why)
                (addressability if proved else undetermined).append(msg)
        elif areq.mode == AddrMode.SOME_ACTIVE_SITE_ALL_TARGETS:
            if not any(ok for _, ok, _, _ in verdicts):
                detail = "; ".join(f"{st.id}: {', '.join(why)}" for st, _, _, why in verdicts)
                if all(proved for _, _, proved, _ in verdicts):
                    addressability.append(
                        f"No active site for '{prod_ref.name}' satisfies addressability ({detail})"
                    )
                else:
                    undetermined.append(
                        f"No active site for '{prod_ref.name}' is established adequate ({detail})"
                    )
        elif areq.mode == AddrMode.EVERY_TARGET_SOME_SITE:
            # Exact target-wise analysis (TwGuaranteed / productTwIncompat): every target resolves at
            # some site iff an eligible attribute is required without default, or some presence
            # invariant applying to the target class lists only eligible attributes.
            eligible: set[Any] = set()
            bindings_ok = True  # productTwBindingsOk: every binding global with a supported naming domain
            for st in active_sites:
                for sc_obj in scopes_by_site.get(st, []):
                    if sc_obj.scopeExpr.kind != ScopeKind.GLOBAL or naming_attribute_unsupported(
                        _pfeat(sc_obj.namingAttribute)
                    ):
                        bindings_ok = False
                        continue
                    attr = _eligible_attr(sc_obj, st, tgt_pc)
                    if attr is not None:
                        eligible.add(attr)
            site_classes = {_pcls(st.targetType) for st in active_sites}

            def _inherits(c: Any, owner: Any) -> bool:
                return c is owner or owner in c.eAllSuperTypes()

            guaranteed = any(a.lower >= 1 and not has_declared_default(a) for a in eligible) or any(
                any(c is not None and _inherits(c, owner) for c in site_classes)
                and all(a in eligible for a in attrs)
                for owner, attrs in presence
            )
            if not guaranteed:
                msg = (
                    f"Not every target of '{prod_ref.name}' resolves at some site: eligible naming "
                    f"attributes {sorted(a.name for a in eligible)} are neither required nor cover an invariant"
                )
                (addressability if (realizable_ok and bindings_ok) else undetermined).append(msg)
        else:
            raise ValueError(f"Unknown addressability mode {areq.mode!r} of '{areq.id}'")

    # Precedence: outside the abstraction > INCOMPATIBLE > UNSUPPORTED > UNDETERMINED > COMPATIBLE
    if unsupported:
        outcome = OutKind.UNSUPPORTED
    elif structural or coverage or initialization or addressability:
        outcome = OutKind.INCOMPATIBLE
    elif scope_unsupported:
        outcome = OutKind.UNSUPPORTED
    elif undetermined:
        outcome = OutKind.UNDETERMINED
    else:
        outcome = OutKind.COMPATIBLE

    dlang.outcome = outcome
    return {
        "outcome": outcome.name,
        "unsupported": unsupported + scope_unsupported,
        "outside_abstraction": unsupported,
        "relaxed_multiplicities": relaxed,
        "structural": structural,
        "coverage": coverage,
        "initialization": initialization,
        "addressability": addressability,
        "undetermined": undetermined,
        "exact_fragment": not (structural or unsupported or scope_unsupported or exact_failures),
        "exact_fragment_failure_reasons": (
            (["structural failures"] if structural else [])
            + (["unsupported constructs"] if unsupported or scope_unsupported else [])
            + exact_failures
        ),
    }


def _realizable_failures(prod_pkg: Any, nested: NestedSchema, presence: list[tuple[Any, list[Any]]]) -> list[str]:
    """Violated conditions of ``checkRealizable`` (the nested realizable schema fragment) on a product,
    plus the constructs outside the abstraction (``feature_outside_abstraction``). Attribute owners are
    declared by construction (features belong to product classes)."""
    if prod_pkg is None:
        return ["no product package"]
    classes = list(prod_pkg.eClassifiers)
    out: list[str] = []
    names = [c.name for c in classes]
    out += [f"class '{n}' is declared twice" for n in sorted({n for n in names if names.count(n) > 1})]
    for pc in classes:
        if pc.abstract or pc.interface:
            out.append(f"class '{pc.name}' is not concrete")
        if pc.eSuperTypes:
            out.append(f"class '{pc.name}' uses inheritance")
        fnames = [(sf.eClass.name, sf.name) for sf in pc.eStructuralFeatures]
        out += [f"feature '{pc.name}.{n}' is declared twice" for k, n in sorted(set(fnames)) if fnames.count((k, n)) > 1]
        for sf in pc.eStructuralFeatures:
            outside = feature_outside_abstraction(sf)
            if outside:
                out.append(outside)
            if isinstance(sf, EReference) and sf.eType not in classes:
                out.append(f"reference '{pc.name}.{sf.name}' has undeclared target")
    out += nested.graph_failures(lambda c: c.name)
    for owner, attrs in presence:
        if not attrs or any(a is None or a.eContainingClass is not owner for a in attrs):
            out.append(f"presence invariant of '{getattr(owner, 'name', None)}' lists no attribute or one of another class")
    return out


def _sites_of(pr: Any) -> list[Any]:
    sites: list[Any] = []
    _collect_prod_semantics(pr.body, [], sites, [])
    return sites
