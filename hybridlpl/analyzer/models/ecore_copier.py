"""Generic reflective PyEcore EObject tree copier and reference rebinding utility."""

from __future__ import annotations

from typing import Any

from pyecore.ecore import EAttribute, EReference


def clone_eobjects(
    items: list[Any],
    rebind_map: dict[Any, Any],
    *,
    overrides: dict[tuple[Any, str], Any] | None = None,
) -> list[Any]:
    """
    Global two-phase deep copy across multiple roots:
    Phase 1 allocates all roots and containment trees into `rebind_map`.
    Phase 2 resolves all non-containment EReferences and reference overrides.
    """
    memo: dict[int, Any] = {}
    pending_refs: list[tuple[Any, EReference, Any]] = []
    ov = overrides or {}

    def _alloc(obj: Any) -> Any:
        oid = id(obj)
        if oid in memo:
            return memo[oid]
        copy_obj = obj.eClass()
        memo[oid] = copy_obj
        rebind_map[obj] = copy_obj

        for sf in obj.eClass.eAllStructuralFeatures():
            if not sf.changeable or sf.derived or sf.transient or sf.volatile:
                continue
            fname = sf.name
            if isinstance(sf, EAttribute):
                val = ov[(obj, fname)] if (obj, fname) in ov else obj.eGet(fname)
                if sf.many:
                    copy_obj.eGet(fname).extend(list(val))
                elif val is not None:
                    copy_obj.eSet(fname, val)
            elif isinstance(sf, EReference):
                if sf.containment:
                    if sf.many:
                        tgt_list = copy_obj.eGet(fname)
                        for child in obj.eGet(fname):
                            tgt_list.append(_alloc(child))
                    else:
                        child = obj.eGet(fname)
                        if child is not None:
                            copy_obj.eSet(fname, _alloc(child))
                else:
                    raw = ov[(obj, fname)] if (obj, fname) in ov else obj.eGet(fname)
                    pending_refs.append((copy_obj, sf, raw))
        return copy_obj

    copies = [_alloc(it) for it in items]

    for copy_obj, sf, raw_val in pending_refs:
        fname = sf.name
        if sf.many:
            tgt_list = copy_obj.eGet(fname)
            for item in raw_val:
                tgt_list.append(rebind_map.get(item, item))
        elif raw_val is not None:
            copy_obj.eSet(fname, rebind_map.get(raw_val, raw_val))

    return copies


def copy_eobject_tree(
    src: Any,
    rebind_map: dict[Any, Any],
    *,
    overrides: dict[tuple[Any, str], Any] | None = None,
) -> Any:
    """Deep-copy a single PyEcore EObject containment tree."""
    return clone_eobjects([src], rebind_map, overrides=overrides)[0]
