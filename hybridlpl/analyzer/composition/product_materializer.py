"""Shared low-level Ecore product materialization for direct derivation & lifted specialization."""

from __future__ import annotations

from typing import Any

from pyecore.ecore import EAttribute, EClass, EPackage, EReference

from composition.identity import identity_overrides
from models.ecore_copier import clone_eobjects
from models.ecore_registry import MetamodelRegistry
from models.ecore_utils import resolve_ecore


def clone_bexpr(eb: Any, expr: Any) -> Any:
    """Clone or reuse BooleanExpression nodes into a target ExpressionBuilder."""
    if expr is None:
        return None
    cn = expr.eClass.name
    if cn == "Constant":
        return eb.const(bool(expr.value))
    if cn == "FeatureRef":
        return eb.feat(expr.feature.name)
    if cn == "Not":
        return eb.not_(clone_bexpr(eb, expr.operand))
    if cn == "And":
        return eb.and_([clone_bexpr(eb, o) for o in expr.operands])
    if cn == "Or":
        return eb.or_([clone_bexpr(eb, o) for o in expr.operands])
    if cn == "Implies":
        return eb.implies(clone_bexpr(eb, expr.left), clone_bexpr(eb, expr.right))
    if cn == "Iff":
        return eb.iff(clone_bexpr(eb, expr.left), clone_bexpr(eb, expr.right))
    return eb.const(False)


def _copy_attr(sf: EAttribute) -> EAttribute:
    pa = EAttribute(
        sf.name,
        sf.eType,
        lower=sf.lower,
        upper=sf.upper,
        changeable=sf.changeable,
        volatile=sf.volatile,
        transient=sf.transient,
        derived=sf.derived,
        unique=sf.unique,
        ordered=sf.ordered,
        iD=bool(getattr(sf, "iD", False)),
    )
    if sf.default_value is not None:
        pa.default_value = sf.default_value
    pa.defaultValueLiteral = sf.defaultValueLiteral
    return pa


def materialize_derived_language(
    reg: MetamodelRegistry,
    family_name: str,
    fcfg: Any,
    active_classes: list[EClass],
    active_extensions: list[Any],
    active_mappings: list[Any],
    active_tools: list[Any],
    active_prods: list[Any],
    active_terminals: list[Any],
    active_attachments: list[Any],
    active_scopes: list[Any],
    active_constraints: list[Any],
    active_intentions: list[Any],
    refined_site_term: dict[Any, Any],
    refined_lex_dom: dict[Any, str],
    pre_diagnostics: list[tuple[str, str, str, Any]],
) -> tuple[Any, dict[str, Any]]:
    """Materialize a self-contained product.DerivedLanguage and fresh product EPackage."""
    cid = fcfg.id
    OutKind = reg.cls("analysis", "OutcomeKind")
    AttKind = reg.cls("integration", "AttachmentKind")

    dlang = reg.create(
        "product",
        "DerivedLanguage",
        id=f"drv_{family_name}_{cid}",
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

    for sev, cat, msg, el in pre_diagnostics:
        _diag(sev, cat, msg, el)

    # 1. Build fresh isolated product EPackage
    prod_pkg = EPackage(
        f"{family_name}_{cid}",
        nsURI=f"https://hlpl.org/products/{family_name}/{cid}/1.0",
        nsPrefix=f"p_{cid[:4]}",
    )
    reg.register_package(prod_pkg)
    dlang.productPackage = prod_pkg

    src_to_prod_cls: dict[Any, EClass] = {}
    prod_cls_by_name: dict[str, EClass] = {}
    src_to_prod_feat: dict[Any, Any] = {}
    pending_refs: list[tuple[EClass, EReference]] = []

    def _add_trace(src: Any, tgt: Any, role: str) -> None:
        dlang.traces.append(
            reg.create(
                "lifted",
                "TraceLink",
                id=f"tr_{len(dlang.traces) + 1}",
                sourceElement=src,
                targetElement=tgt,
                role=role,
            )
        )

    for orig_cls in active_classes:
        if orig_cls.name in prod_cls_by_name:
            _diag(
                "ERROR",
                "structural",
                f"Duplicate EClass '{orig_cls.name}' in active product",
                orig_cls,
            )
            continue
        pc = EClass(orig_cls.name, abstract=orig_cls.abstract)
        prod_pkg.eClassifiers.append(pc)
        src_to_prod_cls[orig_cls] = pc
        prod_cls_by_name[orig_cls.name] = pc
        _add_trace(orig_cls, pc, "product_class")

        for sf in orig_cls.eStructuralFeatures:
            if isinstance(sf, EAttribute):
                pa = _copy_attr(sf)
                pc.eStructuralFeatures.append(pa)
                src_to_prod_feat[sf] = pa
                _add_trace(sf, pa, "product_attribute")
            elif isinstance(sf, EReference):
                pending_refs.append((pc, sf))

    dropped_supers: list[tuple[str, str]] = []  # (class name, supertype name): the supertype is inactive
    for orig_cls in active_classes:
        pc = src_to_prod_cls.get(orig_cls)
        if pc is None:
            continue
        for sup in orig_cls.eSuperTypes:
            psup = src_to_prod_cls.get(resolve_ecore(sup))
            if psup is not None:
                pc.eSuperTypes.append(psup)
            else:
                dropped_supers.append((pc.name, resolve_ecore(sup).name))
                _diag(
                    "ERROR",
                    "structural",
                    f"Supertype '{sup.name}' of '{orig_cls.name}' is not active in product",
                    orig_cls,
                )

    for ec in active_extensions:
        tgt_pc = src_to_prod_cls.get(resolve_ecore(ec.target))
        if tgt_pc is None:
            _diag(
                "ERROR",
                "structural",
                f"ExtendClass targets inactive EClass '{ec.target.name}'",
                ec,
            )
            continue
        existing_names = {f.name for f in tgt_pc.eStructuralFeatures} | {
            r.name for o_pc, r in pending_refs if o_pc is tgt_pc
        }
        for sf in ec.features:
            if sf.name in existing_names:
                _diag(
                    "ERROR",
                    "structural",
                    f"Conflicting extension feature '{tgt_pc.name}.{sf.name}'",
                    ec,
                )
                continue
            existing_names.add(sf.name)
            if isinstance(sf, EAttribute):
                pa = _copy_attr(sf)
                tgt_pc.eStructuralFeatures.append(pa)
                src_to_prod_feat[sf] = pa
                _add_trace(sf, pa, "extended_attribute")
            elif isinstance(sf, EReference):
                pending_refs.append((tgt_pc, sf))

    orig_ref_to_prod_ref: dict[Any, EReference] = {}
    for owner_pc, orig_ref in pending_refs:
        tgt_pc = src_to_prod_cls.get(resolve_ecore(orig_ref.eType))
        if tgt_pc is None:
            tgt_name = orig_ref.eType.name if orig_ref.eType is not None else "<None>"
            _diag(
                "ERROR",
                "structural",
                f"Reference '{owner_pc.name}.{orig_ref.name}' targets inactive EClass '{tgt_name}'",
                orig_ref,
            )
            continue
        pr = EReference(
            orig_ref.name,
            tgt_pc,
            containment=orig_ref.containment,
            lower=orig_ref.lower,
            upper=orig_ref.upper,
            unique=orig_ref.unique,
            ordered=orig_ref.ordered,
            resolveProxies=orig_ref.resolveProxies,
        )
        owner_pc.eStructuralFeatures.append(pr)
        src_to_prod_feat[orig_ref] = pr
        orig_ref_to_prod_ref[orig_ref] = pr
        _add_trace(orig_ref, pr, "product_reference")

    for orig_ref, pr in orig_ref_to_prod_ref.items():
        if (
            orig_ref.eOpposite is not None
            and orig_ref.eOpposite in orig_ref_to_prod_ref
        ):
            pr.eOpposite = orig_ref_to_prod_ref[orig_ref.eOpposite]

    # 2. Reflectively clone and rebind composed definitions into DerivedLanguage
    rebind_map: dict[Any, Any] = {**src_to_prod_cls, **src_to_prod_feat}
    # References by name (entry productions, scope sites, tool and reference-edge mappings) resolve to the
    # declaration with that identity that is active in this configuration (Lean: ids, per product).
    overrides: dict[tuple[Any, str], Any] = identity_overrides(
        active_mappings, active_tools, active_prods, active_attachments, active_scopes
    )

    # GraphicalFragment
    gfrag = reg.create(
        "graphical",
        "GraphicalFragment",
        id=f"gf_prod_{cid}",
        name=f"{family_name}_{cid}",
    )
    gfrag.mappings.extend(
        clone_eobjects(active_mappings, rebind_map, overrides=overrides)
    )
    gfrag.tools.extend(clone_eobjects(active_tools, rebind_map, overrides=overrides))
    dlang.graphicalFragments.append(gfrag)

    # GrammarFragment (clone terminals first so Assignment/Site overrides resolve)
    tfrag = reg.create(
        "textual", "GrammarFragment", id=f"tf_prod_{cid}", name=f"{family_name}_{cid}"
    )
    tfrag.terminals.extend(clone_eobjects(active_terminals, rebind_map))
    for rs, term in refined_site_term.items():
        overrides[(rs, "terminal")] = rebind_map.get(term, term)
    tfrag.productions.extend(
        clone_eobjects(active_prods, rebind_map, overrides=overrides)
    )
    dlang.grammarFragments.append(tfrag)

    # IntegrationFragment
    ifrag = reg.create("integration", "IntegrationFragment", id=f"itg_prod_{cid}")
    ifrag.attachments.extend(clone_eobjects(active_attachments, rebind_map, overrides=overrides))
    ifrag.scopes.extend(clone_eobjects(active_scopes, rebind_map, overrides=overrides))
    dlang.integrationFragments.append(ifrag)

    # SemanticConstraints & DesignIntentions
    dlang.semanticConstraints.extend(
        clone_eobjects(active_constraints, rebind_map, overrides=overrides)
    )
    # An active lexical-domain refinement (`restrict C.a to D`) targets the source attribute, not a
    # constraint: it yields the typed LexicalDomainConstraint of the rebound product attribute, as the
    # symbolic analysis reads it (one NamingDomainFact per declaration). A refinement whose target
    # attribute is absent from the product has no effect (WHEN_TARGET_PRESENT; REQUIRE_TARGET is
    # diagnosed during composition). An identical constraint already present is not duplicated.
    lexical: list[Any] = [c for c in dlang.semanticConstraints if c.eClass.name == "LexicalDomainConstraint"]
    present = {(c.attribute, c.domain) for c in lexical}
    for src_attr, dom in refined_lex_dom.items():
        p_attr = src_to_prod_feat.get(src_attr)
        if p_attr is None or (p_attr, dom) in present:
            continue
        present.add((p_attr, dom))
        dlang.semanticConstraints.append(
            reg.create(
                "constraints",
                "LexicalDomainConstraint",
                id=f"lex_ref_{p_attr.eContainingClass.name}_{p_attr.name}",
                attribute=p_attr,
                domain=dom,
            )
        )
    # A lexical restriction of an attribute also narrows every graphical input that sets it (Lean
    # `applyToolRefinements`): the creation-tool initializations and the edit tools of the attribute
    # read the restricted domain. Several restrictions intersect, so ID prevails.
    restricted: dict[Any, Any] = {}
    all_constraints: list[Any] = list(dlang.semanticConstraints)
    for c in all_constraints:
        if c.eClass.name == "LexicalDomainConstraint":
            if c.attribute not in restricted or c.domain.name == "ID":
                restricted[c.attribute] = c.domain
    product_tools: list[Any] = list(gfrag.tools)
    for tl in product_tools:
        if tl.eClass.name in ("CreateNode", "CreateEdge"):
            inputs = [(i.feature, i.inputBinding) for i in tl.initializations
                      if i.sourceKind.name == "INPUT" and i.inputBinding is not None]
        elif tl.eClass.name == "EditAttribute" and tl.inputBinding is not None:
            inputs = [(tl.attribute, tl.inputBinding)]
        else:
            inputs = []
        for feat, binding in inputs:
            if feat in restricted:
                binding.domain = restricted[feat]
    dlang.intentions.extend(clone_eobjects(active_intentions, rebind_map))

    # 3. Derive DocumentTypes from cloned Attachments (editor artifacts, not analyzed): one document type
    # for the top-level attachments (its entries are top-level objects of the forest model) and one per
    # owner class, grouping the owner attachments of that class (a document of one owner object holding
    # its children through the attachments' containments).
    cloned_att_list = list(ifrag.attachments)
    top_atts = [a for a in cloned_att_list if a.kind == AttKind.TOP_LEVEL]
    owner_groups: dict[str, list[Any]] = {}
    for a in cloned_att_list:
        if a.kind == AttKind.OWNER and a.ownerType is not None:
            owner_groups.setdefault(a.ownerType.name, []).append(a)

    if top_atts:
        dt = reg.create(
            "product",
            "DocumentType",
            id="doc_top",
            entryProduction=top_atts[0].entryProduction,
            isTopLevel=True,
        )
        dt.bindings.extend(top_atts)
        dlang.documentTypes.append(dt)

    for owner_name, atts in owner_groups.items():
        dt = reg.create(
            "product",
            "DocumentType",
            id=f"doc_{owner_name}",
            entryProduction=atts[0].entryProduction,
            semanticType=atts[0].ownerType,
            ownerType=atts[0].ownerType,
            containment=atts[0].containment,
            isTopLevel=False,
        )
        dt.bindings.extend(atts)
        dlang.documentTypes.append(dt)

    ctx = {
        "src_to_prod_cls": src_to_prod_cls,
        "prod_cls_by_name": prod_cls_by_name,
        "src_to_prod_feat": src_to_prod_feat,
        "dropped_supers": dropped_supers,
    }
    return dlang, ctx
