"""Materialize and independently validate semantic addressability witnesses.

A witness is a finite object graph that conforms to the derived product's domain Ecore package.
``materialize_witness`` writes it as XMI (``model.xmi``) with the package (``domain.ecore``) and a
small claim file (``meta.json``). The claim names the product, the production and reference of the
reference site, the binding, the violation kind, and the containment paths of the claimed context and
target objects. The language definition itself is not taken from the claim: it is read from
``language.json``, the canonical form of the complete derived language
(``composition/canonical_language.py``), whose SHA-256 digest is the product identity used in RQ1
and is recorded in the claim and the manifest.

``validate_witness_dir`` reads only these files. From the language snapshot it determines whether the
claimed site exists and is reachable from a document attachment, its terminal and the terminal's
pattern, its single global naming binding, keys, and identifier restrictions. From the graph it checks
admissibility against the Ecore package (models are forests: several top-level objects, each other
object with exactly one container), resolves the claimed context and target objects by their
containment paths (``<top-level index>/role.index/...``), and recomputes whether that very target violates addressability (no stored name,
a name that no accepted spelling encodes, or a name shared with another target), by complete reasoning
over the lexical abstraction. It also checks that the schema lies in the nested realizable fragment and
the size bound ``modelBound`` of the canonical counterexamples (``analysis/nested_fragment.py``, the
executable mirror of the reference definitions). It does not re-evaluate the sufficient condition that
produced the witness and shares no code with the witness construction (the Lean reference semantics).

Lexical abstraction (as in the paper): an identifier terminal encodes exactly the values matching
its pattern, a string terminal encodes every string through quoting and escaping, an integer
terminal encodes integers. Reserved keywords are not modeled.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from pyecore.ecore import EAttribute, EClass, EReference
from pyecore.resources import URI, ResourceSet

from analysis.nested_fragment import NestedSchema, Role

_SEMVAL = re.compile(r"some \(HybridPLCore\.SemVal\.(idVal|freeStr|intVal) (-?\d+)\)")


_OPAQUE = re.compile(r'some \(HybridPLCore\.SemVal\.opaqueVal "[^"]*" (\d+)\)')


def opaque_value(feature: Any, number: int) -> Any:
    """A concrete value of an opaque datatype for abstract token ``number`` (keys never range over
    opaque datatypes, so the encoding need not be injective on finite datatypes)."""
    etype = feature.eType
    literals = list(getattr(etype, "eLiterals", []) or [])
    if literals:
        return literals[number % len(literals)]
    name = getattr(etype, "name", "")
    if name in ("EBoolean", "EBooleanObject"):
        return number % 2 == 1
    if name in ("EDouble", "EDoubleObject", "EFloat", "EFloatObject", "EBigDecimal"):
        return float(number)
    return number


def concrete_value(text: str) -> Any:
    """Map a semantic value of the mathematical model to a concrete domain value
    (``("opaque", n)`` for an opaque token, converted per feature by ``opaque_value``)."""
    if text == "none":
        return None
    opaque = _OPAQUE.fullmatch(text)
    if opaque:
        return ("opaque", int(opaque[1]))
    match = _SEMVAL.fullmatch(text)
    if not match:
        raise ValueError(f"Unrecognized semantic value {text!r}")
    kind, number = match[1], int(match[2])
    # Fixed, injective encodings of the lexical value categories. These depend
    # only on the category and index, never on a family, class, or attribute name.
    return {"idVal": f"v{number}", "freeStr": f"v {number}", "intVal": number}[kind]


def _encode_string(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _pattern(raw: str) -> re.Pattern[str]:
    return re.compile(raw[1:-1] if raw.startswith("/") and raw.endswith("/") else raw)


def encodable(terminal: dict[str, str], value: Any) -> bool:
    """Whether ``value`` has a spelling accepted by ``terminal`` (complete over the abstraction)."""
    pattern = _pattern(terminal["pattern"])
    name = terminal["name"]
    if name == "STRING":
        return isinstance(value, str) and bool(pattern.fullmatch(_encode_string(value)))
    if name == "INT":
        return isinstance(value, int) and bool(pattern.fullmatch(str(value)))
    return isinstance(value, str) and bool(pattern.fullmatch(value))  # ID and other raw terminals


def language_digest(language: dict[str, Any]) -> str:
    """SHA-256 of a canonical language snapshot (equal to ``canonical_signature`` of the product)."""
    return hashlib.sha256(json.dumps(language, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# --------------------------------------------------------------------------------------------
# Materialization
# --------------------------------------------------------------------------------------------


def _containment_paths(tops: list[Any]) -> dict[int, str]:
    """Containment path of every object of a forest: 'i' for the i-th top-level object,
    'i/role.index/role.index' below it."""
    paths = {id(t): str(i) for i, t in enumerate(tops)}
    stack = list(tops)
    while stack:
        obj = stack.pop()
        for f in obj.eClass.eAllStructuralFeatures():
            if isinstance(f, EReference) and f.containment:
                value = obj.eGet(f)
                children = list(value) if f.many else ([] if value is None else [value])
                for i, child in enumerate(children):
                    step = f"{f.name}.{i}"
                    paths[id(child)] = f"{paths[id(obj)]}/{step}"
                    stack.append(child)
    return paths


def materialize_witness(
    product_package: Any, witness: dict[str, Any], meta: dict[str, Any], out_dir: Path,
    language_file: str = "../language.json",
) -> Path:
    """Write ``domain.ecore``, ``model.xmi`` and ``meta.json`` for one witness into ``out_dir``.

    ``meta`` names the product digest, the site (production and reference), and the binding; the
    language snapshot is written once per configuration by the caller (``language_file``)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    classes = {c.name: c for c in product_package.eClassifiers if isinstance(c, EClass)}
    objects: dict[int, Any] = {}
    for o in witness["objects"]:
        objects[o["oid"]] = classes[o["class"]]()
    for o in witness["objects"]:
        obj = objects[o["oid"]]
        for key, text in o["attributes"].items():
            value = concrete_value(text)
            if isinstance(value, tuple):
                value = opaque_value(obj.eClass.findEStructuralFeature(key.split(".", 1)[1]), value[1])
            if value is not None:
                obj.eSet(key.split(".", 1)[1], value)
    for o in witness["objects"]:
        if o["parent"] is not None:
            parent_oid, role = o["parent"]
            parent = objects[parent_oid]
            feature = parent.eClass.findEStructuralFeature(role.split(".", 1)[1])
            if feature.many:
                parent.eGet(feature).append(objects[o["oid"]])
            else:  # single-valued containment role: set, never append to a scalar
                if parent.eGet(feature) is not None:
                    raise ValueError(f"two children for the single-valued role {role}")
                parent.eSet(feature, objects[o["oid"]])
        for key, targets in o["references"].items():
            if targets is None:  # legacy single-valued encoding
                continue
            obj = objects[o["oid"]]
            feature = obj.eClass.findEStructuralFeature(key.split(".", 1)[1])
            for target in targets if isinstance(targets, list) else [targets]:
                if feature.many:
                    obj.eGet(feature).append(objects[target])
                else:
                    obj.eSet(feature, objects[target])

    tops = [objects[o["oid"]] for o in witness["objects"] if o["parent"] is None]  # the forest's top level
    paths = _containment_paths(tops)
    rset = ResourceSet()
    pkg_res = rset.create_resource(URI(str(out_dir / "domain.ecore")))
    pkg_res.append(product_package)
    pkg_res.save()
    model_res = rset.create_resource(URI(str(out_dir / "model.xmi")))
    for top in tops:
        model_res.append(top)
    model_res.save()
    full = dict(meta)
    full.update(
        package="domain.ecore",
        model="model.xmi",
        language=language_file,
        nsURI=product_package.nsURI,
        context_path=paths[id(objects[witness["context"]])],
        target_path=paths[id(objects[witness["target"]])],
        claimed_kind=witness["kind"],
        constructed_object_count=witness["size"],
        constructed_bound=witness["bound"],
    )
    (out_dir / "meta.json").write_text(json.dumps(full, indent=2), encoding="utf-8")
    return out_dir


# --------------------------------------------------------------------------------------------
# Language snapshot queries (canonical form of the derived language)
# --------------------------------------------------------------------------------------------


def _nodes(tree: Any):
    if isinstance(tree, dict):
        yield tree
        for v in tree.values():
            yield from _nodes(v)
    elif isinstance(tree, list):
        for v in tree:
            yield from _nodes(v)


def _reachable_productions(language: dict[str, Any]) -> set[str]:
    productions = {p["name"]: p for p in language["textual"].get("productions", [])}
    todo = [a["entryProduction"][1] for a in language["integration"].get("attachments", []) if a.get("entryProduction")]
    seen: set[str] = set()
    while todo:
        name = todo.pop()
        if name in seen or name not in productions:
            continue
        seen.add(name)
        for n in _nodes(productions[name].get("body")):
            for key in ("target", "productionCall"):
                ref = n.get(key)
                if isinstance(ref, list) and ref[:1] == ["Production"]:
                    todo.append(ref[1])
    return seen


def _site_facts(language: dict[str, Any], production: str, reference: str) -> dict[str, Any]:
    """Facts about the claimed site, read from the language snapshot only."""
    facts: dict[str, Any] = {"site_found": False, "site_reachable": False, "single_global_binding": False}
    prod = next((p for p in language["textual"].get("productions", []) if p["name"] == production), None)
    if prod is None:
        return facts
    sites = [n for n in _nodes(prod.get("body")) if n.get("@") == "ReferenceSite" and n.get("feature") == ["EReference", reference]]
    if len(sites) != 1:
        return facts
    site = sites[0]
    facts.update(site_found=True, site_reachable=production in _reachable_productions(language),
                 target_class=site["targetType"][1])  # fmt: skip
    terminals = {t["name"]: t for t in language["textual"].get("terminals", [])}
    tname = site["terminal"][1] if site.get("terminal") else None
    facts["terminal"] = {"name": tname, "pattern": terminals[tname]["pattern"]} if tname in terminals else None
    bindings = [b for b in language["integration"].get("scopes", []) if b["site"] == ["at", ["Production", production], site]]
    if len(bindings) == 1 and bindings[0]["scopeExpr"].get("kind") == "GLOBAL":
        facts.update(single_global_binding=True, naming_attr=bindings[0]["namingAttribute"][1])
    return facts


def _language_shape(language: dict[str, Any]) -> set[tuple]:
    """Classes and features with their kinds, types, and multiplicities, from the snapshot."""
    shape = set()
    for c in language["classifiers"]:
        if c["@"] != "EClass":
            continue
        shape.add((c["name"], bool(c.get("abstract"))))
        for f in c.get("eStructuralFeatures", []):
            shape.add((c["name"], f["name"], f["@"], f["eType"][1], f["lowerBound"], f["upperBound"], bool(f.get("containment"))))
    return shape


def _package_shape(classes: dict[str, Any]) -> set[tuple]:
    shape = set()
    for name, c in classes.items():
        shape.add((name, bool(c.abstract)))
        for f in c.eStructuralFeatures:
            shape.add((name, f.name, f.eClass.name, getattr(f.eType, "name", None), f.lowerBound, f.upperBound,
                       bool(getattr(f, "containment", False))))  # fmt: skip
    return shape


def _language_constraints(language: dict[str, Any]) -> tuple[set[str], set[str]]:
    keys, id_restricted = set(), set()
    for c in language.get("constraints", []):
        if c["@"] == "UniqueNameConstraint" and c.get("context", {}).get("kind") == "GLOBAL":
            keys.add(c["attribute"][1])
        elif c["@"] == "LexicalDomainConstraint" and c.get("domain") == "ID":
            id_restricted.add(c["attribute"][1])
    return keys, id_restricted


# --------------------------------------------------------------------------------------------
# Independent validation
# --------------------------------------------------------------------------------------------


def _conforms(obj: Any, expected: Any) -> bool:
    names = {obj.eClass.name} | {c.name for c in obj.eClass.eAllSuperTypes()}
    return getattr(expected, "name", None) in names


def _all_objects(tops: list[Any]) -> list[Any]:
    return [o for t in tops for o in (t, *t.eAllContents())]


def _resolve_path(tops: list[Any], path: str) -> Any:
    first, *steps = path.split("/")
    obj = tops[int(first)]
    for step in [s for s in steps if s]:
        role, index = step.rsplit(".", 1)
        value = obj.eGet(role)
        children = list(value) if obj.eClass.findEStructuralFeature(role).many else [value]
        obj = children[int(index)]
    return obj


def validate_witness_dir(directory: Path) -> dict[str, Any]:
    """Validate a materialized witness from disk. Returns the checks and an overall verdict."""
    meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
    language = json.loads((directory / meta["language"]).read_text(encoding="utf-8"))
    checks: dict[str, bool] = {"language_matches_product_digest": language_digest(language) == meta["product_digest"]}
    keys, id_restricted = _language_constraints(language)

    rset = ResourceSet()
    pkg_res = rset.get_resource(URI(str(directory / meta["package"])))
    pkg: Any = pkg_res.contents[0]
    rset.metamodel_registry[pkg.nsURI] = pkg
    model_res = rset.get_resource(URI(str(directory / meta["model"])))
    classes = {c.name: c for c in pkg.eClassifiers if isinstance(c, EClass)}
    checks["package_matches_language"] = _package_shape(classes) == _language_shape(language)

    tops = list(model_res.contents)  # the top-level objects of the forest
    checks["nonempty_model"] = bool(tops)
    objs = _all_objects(tops)
    ids = {id(o) for o in objs}
    checks["distinct_identities"] = len(ids) == len(objs)
    checks["concrete_declared_classes"] = all(o.eClass in classes.values() and not o.eClass.abstract for o in objs)

    def features(cls: EClass):
        return list(cls.eAllStructuralFeatures())

    # attribute typing, mandatory stored values, declared defaults
    typing_ok = presence_ok = True
    for o in objs:
        for f in features(o.eClass):
            if isinstance(f, EAttribute):
                v = o.eGet(f)
                type_name = getattr(f.eType, "name", None)  # proxies after reloading: compare by name
                if v is not None and type_name in ("EString", "EInt") and not (
                    (type_name == "EString" and isinstance(v, str))
                    or (type_name == "EInt" and isinstance(v, int) and not isinstance(v, bool))
                ):  # other datatypes are opaque: any stored value of the datatype is admissible
                    typing_ok = False
                if v is None and f.lower >= 1 and f.defaultValueLiteral is None:
                    presence_ok = False
                if v is not None and f"{f.eContainingClass.name}.{f.name}" in id_restricted:
                    if not re.fullmatch(r"[_a-zA-Z][\w_]*", str(v)):
                        typing_ok = False
    checks["attribute_typing"] = typing_ok
    checks["mandatory_values_present"] = presence_ok

    keys_ok = True
    for key in keys:
        cname, aname = key.split(".", 1)
        vals = [o.eGet(aname) for o in objs if o.eClass.name == cname and o.eGet(aname) is not None]
        keys_ok &= len(vals) == len(set(vals))
    checks["key_uniqueness"] = keys_ok

    # positive presence invariants: some listed attribute stores a value
    invariants_ok = True
    for c in language.get("constraints", []):
        if c["@"] == "PresenceConstraint":
            owner = c["owner"][1] if isinstance(c["owner"], list) else c["owner"]
            names = [a[1].split(".", 1)[-1] if isinstance(a, list) else a for a in c["attributes"]]
            for o in objs:
                if o.eClass.name == owner and all(o.eGet(n) is None for n in names):
                    invariants_ok = False
    checks["presence_invariants"] = invariants_ok

    # references and containment (each object below the top level has exactly one containing object)
    ref_ok = contain_ok = bounds_ok = True
    parents: dict[int, list[Any]] = {}
    for o in objs:
        for f in features(o.eClass):
            if not isinstance(f, EReference):
                continue
            v = o.eGet(f)
            targets = list(v) if f.many else ([] if v is None else [v])
            if f.containment:
                if len(targets) < f.lower or (f.upper not in (-1,) and len(targets) > f.upper):
                    bounds_ok = False
                for t in targets:
                    if not _conforms(t, f.eType):
                        contain_ok = False
                    parents.setdefault(id(t), []).append(o)
            else:
                if f.lower >= 1 and not targets:
                    ref_ok = False
                for t in targets:
                    if not _conforms(t, f.eType) or id(t) not in ids:
                        ref_ok = False
    checks["reference_typing_and_mandatory"] = ref_ok
    checks["containment_typing"] = contain_ok
    checks["containment_multiplicities"] = bounds_ok
    top_ids = {id(t) for t in tops}
    checks["every_contained_object_has_one_parent"] = all(
        len(parents.get(id(o), [])) == 1 for o in objs if id(o) not in top_ids
    )
    checks["top_level_objects_have_no_parent"] = not any(id(t) in parents for t in tops)
    acyclic = True
    for o in objs:
        seen, cur = set(), o
        while id(cur) in parents:
            if id(cur) in seen:
                acyclic = False
                break
            seen.add(id(cur))
            cur = parents[id(cur)][0]
    checks["containment_acyclic"] = acyclic

    # the schema lies in the realizable fragment (checkRealizable's containment-graph and inheritance
    # conditions, by class name), and the model respects its size bound modelBound
    schema = NestedSchema(
        list(classes),
        [Role(f, c.name, getattr(f.eType, "name", None), bool(f.containment), f.lower >= 1, f.upper == 1)
         for c in classes.values() for f in c.eStructuralFeatures if isinstance(f, EReference)],
    )  # fmt: skip
    roles = [r for r in schema.roles if r.containment]
    checks["schema_realizable"] = (
        all(not c.abstract and not c.interface and not c.eSuperTypes for c in classes.values())
        and all(r.target in classes for r in schema.roles)
        and not schema.graph_failures(str)
    )
    bound = schema.model_bound()
    checks["within_size_bound"] = len(objs) <= bound
    checks["size_matches_construction"] = len(objs) == meta["constructed_object_count"]

    # the claimed site, its binding and terminal, read from the language snapshot
    site = _site_facts(language, meta["production"], meta["reference"])
    checks["site_exists"] = site["site_found"]
    checks["site_reachable_from_attachment"] = site["site_reachable"]
    checks["single_global_binding"] = site["single_global_binding"]
    checks["terminal_declared"] = site.get("terminal") is not None

    # the claimed context and target objects, resolved by containment path
    ref_cname, ref_fname = meta["reference"].split(".", 1)
    try:
        context, target = _resolve_path(tops, meta["context_path"]), _resolve_path(tops, meta["target_path"])
    except (AttributeError, IndexError, ValueError, TypeError):
        context = target = None
    checks["context_owns_reference"] = context is not None and context.eClass.name == ref_cname and ref_fname in {
        f.name for f in context.eClass.eAllStructuralFeatures()}  # fmt: skip
    checks["target_is_intended_target"] = target is not None and target.eClass.name == site.get("target_class")

    # violation for that very target, by complete reasoning over the lexical abstraction
    kind: str | None = None
    if target is not None and site.get("naming_attr") and site.get("terminal"):
        owner, na = site["naming_attr"].split(".", 1)
        value = target.eGet(na) if owner == target.eClass.name else None
        if value is None:
            kind = "omission"
        elif not encodable(site["terminal"], value):
            kind = "lexical"
        elif any(o is not target and o.eClass.name == target.eClass.name and o.eGet(na) == value for o in objs):
            kind = "collision"
    checks["addressability_violated"] = kind is not None
    checks["violation_matches_claim"] = kind == meta["claimed_kind"]

    admissible = (
        "nonempty_model", "distinct_identities", "concrete_declared_classes",
        "attribute_typing", "mandatory_values_present", "key_uniqueness", "reference_typing_and_mandatory",
        "containment_typing", "containment_multiplicities", "every_contained_object_has_one_parent",
        "top_level_objects_have_no_parent", "containment_acyclic",
    )  # fmt: skip
    return {
        "checks": checks,
        "valid": all(checks.values()),
        "violation_kind": kind,
        "object_count": len(objs),
        "containment_role_count": len(roles),
        "theoretical_size_bound": bound,
        "admissibility_result": all(checks[k] for k in admissible),
    }
