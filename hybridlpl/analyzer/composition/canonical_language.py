"""Canonical representation of a derived language product, used as the product-equivalence oracle.

Two derived products are the same language product iff their canonical forms are equal. The
canonical form covers the complete derived language definition, read reflectively from the models:

* the product package (models are forests: there is no root class): every classifier with all its non-derived attributes (abstractness, enum
  literals and their values, data-type names) and every structural feature with type, lower and
  upper bound, containment, opposite, default value, ordering, uniqueness, and ID flag;
* the semantic constraints (unique keys, lexical domains);
* the graphical fragments: mappings, styles, labels, tools, and initialization bindings;
* the grammar fragments: terminals (with patterns and hidden flags) and productions with their full
  body trees (assignments, operators, multiplicities, reference sites, terminals, keywords);
* the integration fragments: document attachments, scope bindings, and presentation bindings.

It deliberately does *not* reuse the RQ1 counting keys. Excluded are only serialization artifacts:
identifiers (``id``), source locations (``sourceUri``, ``sourceSpan``), fragment names (fragments are
flattened, since splitting a definition into fragments does not change the language), the product
package's name, namespace URI, and prefix (which embed the configuration identifier), the feature
configuration, diagnostics, analysis outcomes, and design intentions (analysis inputs, not part of the
language). Order is kept where it is semantically relevant (``Sequence.elements``,
``Alternative.options``, enum literals); every other collection is compared as a multiset.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from models.ecore_utils import resolve_ecore

IGNORED_ATTRIBUTES = frozenset({"id", "sourceUri", "sourceSpan"})
ORDERED_FEATURES = frozenset({("Sequence", "elements"), ("Alternative", "options"), ("EEnum", "eLiterals")})
# Elements referred to by name: their identity within one language is their (qualified) name.
NAMED_KINDS = frozenset({"EClass", "EEnum", "EDataType", "EEnumLiteral", "Production", "TerminalDefinition"})


def _ref_key(obj: Any, stack: tuple[int, ...]) -> Any:
    """Key of the target of a non-containment reference."""
    if obj is None:
        return None
    obj = resolve_ecore(obj)
    kind = obj.eClass.name
    if kind in ("EAttribute", "EReference"):
        owner = obj.eContainingClass.name if obj.eContainingClass is not None else None
        return [kind, f"{owner}.{obj.name}"]
    if kind == "EEnumLiteral":
        return [kind, f"{obj.eEnum.name}.{obj.name}"]
    if kind in NAMED_KINDS or kind.startswith("E"):
        return [kind, getattr(obj, "name", None)]
    # unnamed language element (reference site, mapping, attachment): its content plus its position
    return ["at", _named_ancestor(obj), _canon(obj, stack)]


def _named_ancestor(obj: Any) -> Any:
    cur = obj.eContainer()
    while cur is not None and hasattr(cur, "eClass"):
        if cur.eClass.name in NAMED_KINDS:
            return [cur.eClass.name, cur.name]
        cur = cur.eContainer()
    return None


def _features(eclass: Any) -> list[Any]:
    return sorted(
        (f for f in eclass.eAllStructuralFeatures() if not f.derived and not f.transient),
        key=lambda f: f.name,
    )


def _canon(obj: Any, stack: tuple[int, ...] = ()) -> Any:
    obj = resolve_ecore(obj)
    if id(obj) in stack:  # cyclic non-containment chain: refer by kind only
        return ["cycle", obj.eClass.name]
    stack = (*stack, id(obj))
    kind = obj.eClass.name
    out: dict[str, Any] = {"@": kind}
    for f in _features(obj.eClass):
        name = f.name
        if name in IGNORED_ATTRIBUTES or name == "eAnnotations":
            continue
        value = obj.eGet(f)
        if f.eClass.name == "EAttribute":
            if f.many:
                vals = [_scalar(v) for v in value]
                out[name] = vals if (kind, name) in ORDERED_FEATURES else sorted(vals, key=repr)
            else:
                out[name] = _scalar(value)
            continue
        if f.containment:
            items = list(value) if f.many else ([value] if value is not None else [])
            canon = [_canon(v, stack) for v in items]
            if (kind, name) not in ORDERED_FEATURES:
                canon.sort(key=lambda c: json.dumps(c, sort_keys=True))
            out[name] = canon if f.many else (canon[0] if canon else None)
        else:
            opposite = getattr(f, "eOpposite", None)
            if opposite is not None and opposite.containment:  # back-reference to the container
                continue
            items = list(value) if f.many else [value]
            keys = [_ref_key(v, stack) for v in items]
            if f.many:
                keys.sort(key=lambda c: json.dumps(c, sort_keys=True))
                out[name] = keys
            else:
                out[name] = keys[0]
    return out


def _scalar(v: Any) -> Any:
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if hasattr(v, "eClass") and v.eClass.name == "EEnumLiteral":
        return v.name
    return repr(v)


def canonical_language(dlang: Any) -> dict[str, Any]:
    """Canonical form of a derived language product (see the module docstring)."""
    pkg = dlang.productPackage

    def flat(fragments: Any, *features: str) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for feat in features:
            items = [_canon(x) for frag in fragments for x in getattr(frag, feat)]
            out[feat] = sorted(items, key=lambda c: json.dumps(c, sort_keys=True))
        return out

    classifiers = sorted((_canon(c) for c in pkg.eClassifiers), key=lambda c: json.dumps(c, sort_keys=True))
    return {
        "classifiers": classifiers,
        "constraints": sorted((_canon(c) for c in dlang.semanticConstraints), key=lambda c: json.dumps(c, sort_keys=True)),
        "graphical": flat(dlang.graphicalFragments, *_containments(dlang.graphicalFragments)),
        "textual": flat(dlang.grammarFragments, *_containments(dlang.grammarFragments)),
        "integration": flat(dlang.integrationFragments, *_containments(dlang.integrationFragments)),
    }


def _containments(fragments: Any) -> list[str]:
    names: set[str] = set()
    for frag in fragments:
        names |= {f.name for f in frag.eClass.eAllStructuralFeatures() if f.eClass.name == "EReference" and f.containment}
    return sorted(names)


def canonical_signature(dlang: Any) -> str:
    """SHA-256 of the canonical form."""
    blob = json.dumps(canonical_language(dlang), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()
