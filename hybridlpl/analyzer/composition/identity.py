"""Identity of named declarations, resolved per configuration (Lean: references are ids).

In the Lean semantics a reference to a production, reference site, graphical mapping, input binding, or
attribute assignment is an identifier (`DocAttachment.entryProd`, `ScopeBinding.siteId`,
`CreateTool.mappingId`, site refinements keyed by `SiteId`), resolved in each product against the
declarations of the active modules; identity conflicts are checked per configuration only
(`declarationGroups`, `distinctIds`). The parser resolves a name to one representative object, which may
belong to a module that is inactive in a configuration where a same-named declaration of another
(mutually exclusive) module is active. Derivation therefore resolves every such reference through its
identity key to the active declaration of that configuration.
"""

from __future__ import annotations

from typing import Any

from models.ecore_utils import resolve_ecore

_MAPPINGS = ("NodeMapping", "EdgeMapping", "ReferenceEdgeMapping")


def identity_key(obj: Any) -> str | None:
    """Identity of a named declaration (the lifted IR's logical key), or None if it has none."""
    obj = resolve_ecore(obj)
    if obj is None:
        return None
    cn = obj.eClass.name
    if cn == "Production":
        return f"prod:{obj.name}"
    if cn == "ReferenceSite":
        return f"site:{obj.id}"
    if cn in _MAPPINGS:
        return f"mapping:{obj.id}"
    if cn == "InputBinding":
        return f"ib:{obj.id}"
    if cn == "AttributeAssignment":
        return f"aa:{obj.id}"
    return None


def grammar_nodes(expr: Any, out: list[Any]) -> None:
    """Attribute assignments and reference sites of a production body."""
    if expr is None:
        return
    cn = expr.eClass.name
    if cn in ("AttributeAssignment", "ReferenceSite"):
        out.append(expr)
    elif cn == "Sequence":
        for el in expr.elements:
            grammar_nodes(el, out)
    elif cn == "Alternative":
        for op in expr.options:
            grammar_nodes(op, out)


def tool_input_bindings(tl: Any) -> list[Any]:
    """Input bindings of a creation or attribute-editing tool."""
    if tl.eClass.name in ("CreateNode", "CreateEdge"):
        return [ini.inputBinding for ini in tl.initializations if ini.inputBinding is not None]
    if tl.eClass.name == "EditAttribute" and tl.inputBinding is not None:
        return [tl.inputBinding]
    return []


def active_identity_index(mappings: list[Any], tools: list[Any], prods: list[Any]) -> dict[str, list[Any]]:
    """Identity key -> active declarations with that identity, in composition order."""
    index: dict[str, list[Any]] = {}
    elems: list[Any] = list(mappings)
    for tl in tools:
        elems.extend(tool_input_bindings(tl))
    for pr in prods:
        elems.append(pr)
        grammar_nodes(pr.body, elems)
    for el in elems:
        key = identity_key(el)
        if key is not None:
            index.setdefault(key, []).append(el)
    return index


def resolve_active(obj: Any, index: dict[str, list[Any]]) -> Any:
    """`obj` if it is active, else the first active declaration with its identity (None if there is
    none: the reference has no target in this configuration)."""
    key = identity_key(obj)
    cands = index.get(key, []) if key is not None else []
    obj = resolve_ecore(obj)
    if any(c is obj for c in cands):
        return obj
    return cands[0] if cands else None


def family_identity_index(lfam: Any) -> dict[str, list[Any]]:
    """Identity key -> every declaration of the family with that identity (all modules)."""
    index: dict[str, list[Any]] = {}
    for m in lfam.modules:
        elems: list[Any] = []
        for gf in m.graphicalFragments:
            elems.extend(gf.mappings)
            for tl in gf.tools:
                elems.extend(tool_input_bindings(tl))
        for tf in m.textualFragments:
            for pr in tf.productions:
                elems.append(pr)
                grammar_nodes(pr.body, elems)
        for el in elems:
            key = identity_key(el)
            if key is not None and all(x is not el for x in index.get(key, [])):
                index.setdefault(key, []).append(el)
    return index


def same_identity(obj: Any, index: dict[str, list[Any]]) -> list[Any]:
    """Declarations of the family sharing the identity of `obj` (`obj` itself if it has none)."""
    key = identity_key(obj)
    if key is None:
        return [resolve_ecore(obj)]
    return index.get(key) or [resolve_ecore(obj)]


def identity_overrides(
    active_mappings: list[Any],
    active_tools: list[Any],
    active_prods: list[Any],
    active_attachments: list[Any],
    active_scopes: list[Any],
) -> dict[tuple[Any, str], Any]:
    """Reference overrides that redirect references to an inactive same-identity declaration onto the
    active one (attachment entry productions, scope sites, tool and reference-edge mappings)."""
    index = active_identity_index(active_mappings, active_tools, active_prods)
    out: dict[tuple[Any, str], Any] = {}

    def _redirect(owner: Any, fname: str) -> None:
        ref = owner.eGet(fname)
        alt = resolve_active(ref, index) if ref is not None else None
        if alt is not None and alt is not ref:
            out[(owner, fname)] = alt

    for att in active_attachments:
        _redirect(att, "entryProduction")
    for sc in active_scopes:
        _redirect(sc, "site")
    for tl in active_tools:
        if getattr(tl, "mapping", None) is not None:
            _redirect(tl, "mapping")
    for mp in active_mappings:
        if mp.eClass.name == "ReferenceEdgeMapping":
            _redirect(mp, "sourceNode")
            _redirect(mp, "targetNode")
    return out
