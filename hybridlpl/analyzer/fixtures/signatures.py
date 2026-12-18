"""Generic recursive signature of Ecore models, used to compare derived products in tests."""

from __future__ import annotations

from typing import Any


def _generic_ecore_signature(obj: Any, seen: dict[int, int] | None = None) -> Any:
    """Generic recursive Ecore signature walking all containments & typed cross-references.

    Normalizes generated IDs and order-insensitive collections without hardcoding
    type-specific field projections.
    """
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if hasattr(obj, "name") and type(obj).__name__ in (
        "EEnumLiteral",
        "OutcomeKind",
        "LexicalDomain",
        "AttachmentKind",
        "ScopeKind",
        "AddressabilityMode",
        "VisibilityKind",
        "InputSourceKind",
        "ConstructionMode",
    ):
        return obj.name
    if not hasattr(obj, "eClass"):
        return str(obj)
    if seen is None:
        seen = {}
    oid = id(obj)
    if oid in seen:
        return ("REF", seen[oid], obj.eClass.name)
    idx = len(seen)
    seen[oid] = idx

    ecls = obj.eClass
    attrs_sig: list[tuple[str, Any]] = []
    for att in sorted(ecls.eAllAttributes(), key=lambda a: a.name):
        if att.name in ("id", "nsURI", "nsPrefix"):
            continue
        val = obj.eGet(att)
        if att.many:
            attrs_sig.append(
                (att.name, tuple(_generic_ecore_signature(v, seen) for v in val))
            )
        else:
            attrs_sig.append((att.name, _generic_ecore_signature(val, seen)))

    refs_sig: list[tuple[str, Any]] = []
    for ref in sorted(ecls.eAllReferences(), key=lambda r: r.name):
        if ref.eOpposite and ref.eOpposite.containment:
            continue
        val = obj.eGet(ref)
        if ref.containment or ref.name == "productPackage":
            if ref.many:
                items = [_generic_ecore_signature(v, seen) for v in val]
                if ref.name in (
                    "eClassifiers",
                    "eStructuralFeatures",
                    "graphicalFragments",
                    "grammarFragments",
                    "textualFragments",
                    "integrationFragments",
                    "mappings",
                    "tools",
                    "terminals",
                    "productions",
                    "attachments",
                    "scopes",
                    "constraints",
                    "semanticConstraints",
                    "intentions",
                    "diagnostics",
                ):
                    items = sorted(items, key=repr)
                refs_sig.append((ref.name, tuple(items)))
            else:
                refs_sig.append((ref.name, _generic_ecore_signature(val, seen)))
        else:
            if ref.many:
                refs_sig.append(
                    (
                        ref.name,
                        tuple(
                            sorted(
                                (getattr(v, "name", None), v.eClass.name)
                                for v in val
                                if v is not None
                            )
                        ),
                    )
                )
            else:
                refs_sig.append(
                    (
                        ref.name,
                        (getattr(val, "name", None), val.eClass.name)
                        if val is not None
                        else None,
                    )
                )

    return (ecls.name, tuple(attrs_sig), tuple(refs_sig))
