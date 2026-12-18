"""Lifted 150% VariabilityAwareLanguage IR builder & specialization (V7 Phase C)."""

from __future__ import annotations

from typing import Any

from authoring.uvl_importer import ExpressionBuilder, eval_bexpr
from composition.identity import active_identity_index, identity_key, resolve_active
from composition.product_materializer import materialize_derived_language
from models.ecore_registry import MetamodelRegistry


def lift_family(reg: MetamodelRegistry, lfam: Any) -> Any:
    """
    Construct the explicit 150% lifted.VariabilityAwareLanguage EObject spanning
    abstract syntax, graphical syntax, textual syntax, integration, constraints, and intentions.
    Preserves distinct competing declarations and separates activation from target availability.
    """
    pool = lfam.expressionPool
    feat_map = {f.name: f for f in lfam.featureModel.features}
    eb = ExpressionBuilder(reg, pool, feat_map)

    val_lang = reg.create(
        "lifted",
        "VariabilityAwareLanguage",
        id=f"lifted_{lfam.name}",
        family=lfam,
        expressionPool=pool,
    )

    # Map module -> combined activation condition (OR if multiple activations target same module)
    mod_conds: dict[str, list[Any]] = {}
    for act in lfam.activations:
        mod_conds.setdefault(act.module.id, []).append(act.condition)
    mod_pc: dict[str, Any] = {mid: eb.or_(conds) for mid, conds in mod_conds.items()}

    # Track logical keys to detect PotentialConflicts without collapsing declarations!
    by_key: dict[str, list[Any]] = {}
    cls_decls_by_src: dict[Any, list[Any]] = {}
    feat_decls_by_src: dict[Any, list[Any]] = {}
    ib_decls_by_src: dict[Any, Any] = {}
    aa_decls_by_src: dict[Any, Any] = {}
    site_decls_by_src: dict[Any, Any] = {}

    decl_counter = 0

    def _add_decl(
        logical_key: str,
        role: str,
        src_el: Any,
        act_expr: Any,
        avail_expr: Any,
        mod: Any,
    ) -> Any:
        nonlocal decl_counter
        decl_counter += 1
        cd = reg.create(
            "lifted",
            "ConditionalDeclaration",
            id=f"cd_{decl_counter}",
            logicalKey=logical_key,
            role=role,
            sourceElement=src_el,
            activation=act_expr,
            availability=avail_expr,
        )
        cd.modules.append(mod)
        val_lang.declarations.append(cd)
        by_key.setdefault(logical_key, []).append(cd)
        return cd

    # 1. Abstract classes & base features
    for m in lfam.modules:
        mpc = mod_pc.get(m.id, eb.const(False))
        for ac in m.abstractContributions:
            if ac.eClass.name == "ClassifierContribution":
                for sc in ac.classifiers:
                    cd = _add_decl(f"class:{sc.name}", "EClass", sc, mpc, mpc, m)
                    cls_decls_by_src.setdefault(sc, []).append(cd)
                    for sf in sc.eStructuralFeatures:
                        fd = _add_decl(
                            f"feat:{sc.name}.{sf.name}",
                            "EStructuralFeature",
                            sf,
                            mpc,
                            mpc,
                            m,
                        )
                        feat_decls_by_src.setdefault(sf, []).append(fd)

    def _cls_avail(sc: Any) -> Any:
        decls = cls_decls_by_src.get(sc, [])
        return eb.or_([d.activation for d in decls]) if decls else eb.const(False)

    # 2. ExtendClass structural features (order-independent!)
    for m in lfam.modules:
        mpc = mod_pc.get(m.id, eb.const(False))
        for ac in m.abstractContributions:
            if ac.eClass.name == "ExtendClass":
                tgt_avail = _cls_avail(ac.target)
                eff = eb.and_([mpc, tgt_avail])
                _add_decl(
                    f"ext:{ac.id}",
                    "ExtendClass",
                    ac,
                    mpc,
                    eff,
                    m,
                )
                for sf in ac.features:
                    fd = _add_decl(
                        f"feat:{ac.target.name}.{sf.name}",
                        "EStructuralFeature",
                        sf,
                        mpc,
                        eff,
                        m,
                    )
                    feat_decls_by_src.setdefault(sf, []).append(fd)

    # 3. Graphical, Textual, Integration, Constraints, Intentions
    for m in lfam.modules:
        mpc = mod_pc.get(m.id, eb.const(False))
        for gf in m.graphicalFragments:
            for mp in gf.mappings:
                tgt_ok = _cls_avail(mp.domainClass)
                _add_decl(
                    f"mapping:{mp.id}",
                    mp.eClass.name,
                    mp,
                    mpc,
                    eb.and_([mpc, tgt_ok]),
                    m,
                )
            for tl in gf.tools:
                _add_decl(f"tool:{tl.id}", tl.eClass.name, tl, mpc, mpc, m)
                if tl.eClass.name in ("CreateNode", "CreateEdge"):
                    for ini in tl.initializations:
                        if ini.inputBinding is not None:
                            ib_decls_by_src[ini.inputBinding] = _add_decl(
                                f"ib:{ini.inputBinding.id}",
                                "InputBinding",
                                ini.inputBinding,
                                mpc,
                                mpc,
                                m,
                            )
                elif tl.eClass.name == "EditAttribute" and tl.inputBinding is not None:
                    ib_decls_by_src[tl.inputBinding] = _add_decl(
                        f"ib:{tl.inputBinding.id}",
                        "InputBinding",
                        tl.inputBinding,
                        mpc,
                        mpc,
                        m,
                    )
        for tf in m.textualFragments:
            for td in tf.terminals:
                _add_decl(
                    f"term:{td.name}",
                    "TerminalDefinition",
                    td,
                    mpc,
                    mpc,
                    m,
                )
            for pr in tf.productions:
                _add_decl(
                    f"prod:{pr.name}",
                    "Production",
                    pr,
                    mpc,
                    eb.and_([mpc, _cls_avail(pr.semanticType)]),
                    m,
                )
                _lift_prod_nodes(
                    pr.body, mpc, m, _add_decl, aa_decls_by_src, site_decls_by_src
                )
        for itg in m.integrationFragments:
            for att in itg.attachments:
                _add_decl(f"att:{att.id}", "Attachment", att, mpc, mpc, m)
            for sc in itg.scopes:
                _add_decl(f"scope:{sc.id}", "ScopeBinding", sc, mpc, mpc, m)
        for cst in m.constraints:
            _add_decl(f"cst:{cst.id}", cst.eClass.name, cst, mpc, mpc, m)
        for intent in m.intentions:
            _add_decl(f"intent:{intent.id}", intent.eClass.name, intent, mpc, mpc, m)

    # 4. Pairwise conflicts on duplicate logical keys: Lean `declarationGroups` (classes, attributes and
    # references, mappings, tools, productions, sites, attachments, scope bindings), per configuration
    conf_idx = 0
    for lkey, decls in by_key.items():
        if len(decls) > 1 and lkey.startswith(
            ("class:", "feat:", "mapping:", "tool:", "prod:", "site:", "att:", "scope:")
        ):
            for i in range(len(decls)):
                for j in range(i + 1, len(decls)):
                    conf_idx += 1
                    pc = reg.create(
                        "lifted",
                        "PotentialConflict",
                        id=f"conf_{conf_idx}",
                        category="duplicate_declaration",
                        condition=eb.and_([decls[i].activation, decls[j].activation]),
                        explanation=f"Conflicting declarations for '{lkey}'",
                    )
                    pc.declarations.extend([decls[i], decls[j]])
                    val_lang.conflicts.append(pc)

    # 5. ConditionalPropertyValues & Refinement conflicts
    pval_idx = 0
    ref_groups: dict[tuple[str, Any], list[tuple[Any, Any, Any]]] = {}
    for m in lfam.modules:
        mpc = mod_pc.get(m.id, eb.const(False))
        for rf in m.refinements:
            rk = rf.eClass.name
            # notation refinements target a name: refinements of same-identity declarations (of
            # mutually exclusive modules) are grouped, as they refine the same active declaration
            if rk == "SetReferenceTerminal" and rf.target in site_decls_by_src:
                ref_groups.setdefault(("ref_terminal", identity_key(rf.target)), []).append(
                    (mpc, rf.terminal.name, rf)
                )
            elif rk == "RestrictLexicalDomain":
                ref_groups.setdefault(("lexical_domain", rf.target), []).append(
                    (mpc, rf.domain.name, rf)
                )

    for (prop_name, tgt_key), entries in ref_groups.items():
        # A lexical refinement only applies when its target attribute is present in the product
        # (direct derivation skips it otherwise), so a conflict requires the attribute's availability.
        conflict_scope = (
            [eb.or_([d.availability for d in feat_decls_by_src.get(tgt_key, [])])]
            if prop_name == "lexical_domain"
            else []
        )
        for i in range(len(entries)):
            pi, vi, ri = entries[i]
            pval_idx += 1
            tgt_obj = ri.target
            tgt_cd = (
                ib_decls_by_src.get(tgt_obj)
                or aa_decls_by_src.get(tgt_obj)
                or site_decls_by_src.get(tgt_obj)
            )
            val_lang.propertyValues.append(
                reg.create(
                    "lifted",
                    "ConditionalPropertyValue",
                    id=f"pv_{pval_idx}",
                    target=tgt_cd,
                    propertyName=prop_name,
                    valueRepr=str(vi),
                    valueObject=ri,
                    activation=pi,
                )
            )
            for j in range(i + 1, len(entries)):
                pj, vj, _ = entries[j]
                if vi != vj:
                    conf_idx += 1
                    pc = reg.create(
                        "lifted",
                        "PotentialConflict",
                        id=f"conf_{conf_idx}",
                        category="refinement_conflict",
                        condition=eb.and_([pi, pj, *conflict_scope]),
                        explanation=f"Conflicting refinement on '{prop_name}': '{vi}' vs '{vj}'",
                    )
                    if tgt_cd is not None:
                        pc.declarations.append(tgt_cd)
                    val_lang.conflicts.append(pc)

    return val_lang


def _lift_prod_nodes(
    expr: Any, mpc: Any, mod: Any, add_decl: Any, aa_map: dict, site_map: dict
) -> None:
    cn = expr.eClass.name
    if cn == "AttributeAssignment":
        aa_map[expr] = add_decl(
            f"aa:{expr.id}", "AttributeAssignment", expr, mpc, mpc, mod
        )
    elif cn == "ReferenceSite":
        site_map[expr] = add_decl(
            f"site:{expr.id}", "ReferenceSite", expr, mpc, mpc, mod
        )
    elif cn == "Sequence":
        for el in expr.elements:
            _lift_prod_nodes(el, mpc, mod, add_decl, aa_map, site_map)
    elif cn == "Alternative":
        for op in expr.options:
            _lift_prod_nodes(op, mpc, mod, add_decl, aa_map, site_map)


def specialize_lifted(
    reg: MetamodelRegistry, val_lang: Any, fcfg: Any
) -> tuple[Any, dict[str, Any]]:
    """
    Specialize a VariabilityAwareLanguage for a concrete FeatureConfiguration.
    Operates strictly on val_lang declarations, relationships, conflicts, and
    propertyValues — never calls derive_product_direct or re-reads family modules.
    """
    cfg_map = {sel.feature.name: bool(sel.selected) for sel in fcfg.selections}
    pre_diags: list[tuple[str, str, str, Any]] = []

    # 1. Select active declarations from val_lang.declarations
    active_decls: list[Any] = []
    active_decl_set: set[Any] = set()
    for cd in val_lang.declarations:
        if eval_bexpr(cd.activation, cfg_map):
            active_decls.append(cd)
            active_decl_set.add(cd)

    # 2. Check relationships (requires / target availability) & PotentialConflicts
    for rel in val_lang.relationships:
        if rel.source in active_decl_set and rel.target not in active_decl_set:
            if rel.kind == "requires":
                pre_diags.append(
                    (
                        "ERROR",
                        "structural",
                        f"'{rel.source.logicalKey}' requires inactive '{rel.target.logicalKey}'",
                        rel,
                    )
                )

    for conf in val_lang.conflicts:
        if eval_bexpr(conf.condition, cfg_map):
            pre_diags.append(("ERROR", conf.category, conf.explanation, conf))

    # 3. Bucket active declarations by role
    active_classes: list[Any] = []
    active_extensions: list[Any] = []
    active_mappings: list[Any] = []
    active_tools: list[Any] = []
    active_prods: list[Any] = []
    active_terminals: list[Any] = []
    active_attachments: list[Any] = []
    active_scopes: list[Any] = []
    active_constraints: list[Any] = []
    active_intentions: list[Any] = []

    for cd in active_decls:
        r = cd.role
        el = cd.sourceElement
        if el is None:
            continue
        if r == "EClass":
            active_classes.append(el)
        elif r == "ExtendClass":
            active_extensions.append(el)
        elif r in ("NodeMapping", "EdgeMapping", "ReferenceEdgeMapping"):
            if all(m.id != el.id for m in active_mappings):
                active_mappings.append(el)
        elif r in (
            "CreateNode",
            "CreateEdge",
            "EditAttribute",
            "EditReference",
            "DeleteTool",
            "ConnectReference",
            "DisconnectReference",
        ):
            active_tools.append(el)
        elif r == "Production":
            if all(p.name != el.name for p in active_prods):
                active_prods.append(el)
        elif r == "TerminalDefinition":
            if all(t.name != el.name for t in active_terminals):
                active_terminals.append(el)
        elif r == "Attachment":
            active_attachments.append(el)
        elif r == "ScopeBinding":
            active_scopes.append(el)
        elif r in ("LexicalDomainConstraint", "UniqueNameConstraint", "PresenceConstraint"):
            active_constraints.append(el)
        elif r in (
            "RepresentationRequirement",
            "ConstructionRequirement",
            "AddressabilityRequirement",
            "VisibilityOverride",
        ):
            active_intentions.append(el)

    # Collect active constraints/intentions from active declarations
    # (already bucketed above)

    # 4. Resolve ConditionalPropertyValues for active targets. A notation refinement names its target:
    # it refines the active declaration with that identity (possibly of another module than the parsed
    # representative, see composition.identity).
    refined_site_term: dict[Any, Any] = {}
    refined_lex_dom: dict[Any, str] = {}
    active_index = active_identity_index(active_mappings, active_tools, active_prods)

    for pv in val_lang.propertyValues:
        if not eval_bexpr(pv.activation, cfg_map):
            continue
        rf = pv.valueObject
        if rf is None:
            continue
        rk = rf.eClass.name
        tgt = resolve_active(rf.target, active_index) if rk != "RestrictLexicalDomain" else None
        if rk == "SetReferenceTerminal" and tgt is not None:
            refined_site_term[tgt] = rf.terminal
        elif rk == "RestrictLexicalDomain":
            # Target attribute may belong to an active class or extension
            refined_lex_dom[rf.target] = rf.domain

    lfam = val_lang.family
    mat_dlang, mat_ctx = materialize_derived_language(
        reg=reg,
        family_name=lfam.name,
        fcfg=fcfg,
        active_classes=active_classes,
        active_extensions=active_extensions,
        active_mappings=active_mappings,
        active_tools=active_tools,
        active_prods=active_prods,
        active_terminals=active_terminals,
        active_attachments=active_attachments,
        active_scopes=active_scopes,
        active_constraints=active_constraints,
        active_intentions=active_intentions,
        refined_site_term=refined_site_term,
        refined_lex_dom=refined_lex_dom,
        pre_diagnostics=pre_diags,
    )

    ctx = {
        "cfg_map": cfg_map,
        "src_to_prod_cls": mat_ctx["src_to_prod_cls"],
        "prod_cls_by_name": mat_ctx["prod_cls_by_name"],
        "src_to_prod_feat": mat_ctx["src_to_prod_feat"],
        "mappings": list(mat_dlang.graphicalFragments[0].mappings),
        "tools": list(mat_dlang.graphicalFragments[0].tools),
        "productions": list(mat_dlang.grammarFragments[0].productions),
        "terminals": {t.name: t for t in mat_dlang.grammarFragments[0].terminals},
        "attachments": list(mat_dlang.integrationFragments[0].attachments),
        "scopes": list(mat_dlang.integrationFragments[0].scopes),
        "constraints": list(mat_dlang.semanticConstraints),
        "intentions": list(mat_dlang.intentions),
        "refined_site_term": refined_site_term,
        "refined_lex_dom": refined_lex_dom,
    }
    return mat_dlang, ctx
