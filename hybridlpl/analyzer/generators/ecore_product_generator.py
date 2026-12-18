"""V8 Native Ecore-driven product & editor generator.

Consumes ONLY a validated product.DerivedLanguage resource graph (product.ecore + derived.xmi).
Never reads legacy YAML or abstract.json.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from pyecore.ecore import EAttribute, EReference

from models.paths import WORKBENCH


# Names Langium reserves for the JavaScript runtime (langium 3.5.0, grammar/validation/validator.js); a rule or
# type with such a name gets the suffix LANGIUM_RESERVED_SUFFIX, and the runtime maps it back (``langiumTypeToClass``)
LANGIUM_RESERVED = frozenset(
    "Array Int8Array Uint8Array Uint8ClampedArray Int16Array Uint16Array Int32Array Uint32Array Float32Array "
    "Float64Array BigInt64Array BigUint64Array Map Set WeakMap WeakSet Error AggregateError EvalError InternalError "
    "RangeError ReferenceError SyntaxError TypeError URIError BigInt RegExp Number Object Function Symbol String Math "
    "NaN Infinity isFinite isNaN Buffer ArrayBuffer SharedArrayBuffer Atomics DataView JSON globalThis "
    "decodeURIComponent decodeURI encodeURIComponent encodeURI parseInt parseFloat Promise Generator "
    "GeneratorFunction AsyncFunction AsyncGenerator AsyncGeneratorFunction Reflect Proxy Date Intl eval undefined "
    "langium".split()
)
LANGIUM_RESERVED_SUFFIX = "_"


def _ln(name: str) -> str:
    """The Langium name of a class or production (reserved names get a suffix)."""
    return name + LANGIUM_RESERVED_SUFFIX if name in LANGIUM_RESERVED else name


def _emit_gexpr(expr: Any) -> str:
    if expr is None:
        return ""
    cn = expr.eClass.name
    mult = getattr(expr, "multiplicity", None)
    suf = "" if mult in (None, "1", "") else str(mult)
    if cn == "Keyword":
        val = str(expr.value).replace("'", "\\'")
        return f"'{val}'{suf}"
    if cn == "Sequence":
        inner = " ".join(_emit_gexpr(el) for el in expr.elements if el is not None)
        return f"({inner}){suf}" if suf else inner
    if cn == "Alternative":
        inner = " | ".join(_emit_gexpr(op) for op in expr.options if op is not None)
        return f"({inner}){suf}" if suf or len(expr.options) > 1 else inner
    if cn == "AttributeAssignment":
        fname = expr.feature.name
        op = expr.operator or "="
        terms = list(expr.terminals)
        if len(terms) == 1:
            tname = terms[0].name or terms[0].id or "ID"
            return f"{fname}{op}{tname}{suf}"
        if len(terms) > 1:
            t_alt = " | ".join((t.name or t.id or "ID") for t in terms)
            return f"{fname}{op}({t_alt}){suf}"
        return f"{fname}{op}ID{suf}"
    if cn == "ReferenceSite":
        fname = expr.feature.name
        tname = _ln(expr.targetType.name)
        term_name = (
            (expr.terminal.name or expr.terminal.id)
            if expr.terminal is not None
            else "ID"
        )
        return f"{fname}=[{tname}:{term_name}]{suf}"
    if cn == "ContainmentAssignment":
        fname = expr.feature.name
        op = expr.operator or "+="
        pname = _ln(expr.productionCall.name) if expr.productionCall is not None else fname
        return f"{fname}{op}{pname}{suf}"
    if cn == "RuleCall":
        pname = _ln(expr.production.name) if expr.production is not None else "ID"
        return f"{pname}{suf}"
    return ""


def _creates_object(expr: Any) -> bool:
    """Whether a production body assigns a feature or calls a rule (Langium then creates the object)."""
    if expr is None:
        return False
    nodes = [expr, *expr.eAllContents()]
    return any(
        n.eClass.name in ("AttributeAssignment", "ReferenceSite", "ContainmentAssignment", "RuleCall")
        for n in nodes
    )


def _assigned_features(expr: Any) -> set[str]:
    """Names of the features a production body assigns, at any depth."""
    if expr is None:
        return set()
    return {
        n.feature.name
        for n in [expr, *expr.eAllContents()]
        if n.eClass.name in ("AttributeAssignment", "ReferenceSite", "ContainmentAssignment")
        and n.feature is not None
    }


def _list_assigned(pr: Any) -> set[tuple[str, str]]:
    """(class, feature) pairs a production assigns with ``+=`` (a list in Langium), for the class it returns and
    each supertype (the feature may be declared by either; the assignment names the module's feature, whose
    owner is a module class, so the product class is taken from the production)."""
    if pr.body is None or pr.semanticType is None:
        return set()
    names = {
        n.feature.name
        for n in [pr.body, *pr.body.eAllContents()]
        if n.eClass.name in ("AttributeAssignment", "ContainmentAssignment")
        and n.feature is not None
        and (n.operator or ("+=" if n.eClass.name == "ContainmentAssignment" else "=")) == "+="
    }
    return {(t, f) for t in _type_names(pr.semanticType) for f in names}


def _terminal_types(pr: Any, all_terms: dict[str, Any]) -> dict[tuple[str, str], set[str]]:
    """Langium types of the terminals that assign each (class, attribute) in a production (an attribute's
    declared type must accept what the parser assigns, e.g. a number read by the STRING terminal is a string)."""
    out: dict[tuple[str, str], set[str]] = {}
    if pr.body is None or pr.semanticType is None:
        return out
    for n in [pr.body, *pr.body.eAllContents()]:
        if n.eClass.name != "AttributeAssignment" or n.feature is None:
            continue
        names = [(t.name or t.id or "ID") for t in n.terminals] or ["ID"]
        kinds = {"number" if t == "INT" else "boolean" if t == "BOOLEAN" else "string" for t in names}
        for cls in _type_names(pr.semanticType):
            out.setdefault((cls, n.feature.name), set()).update(kinds)
    return out


def _attribute_type(type_name: str) -> str:
    """Langium type of an attribute of an Ecore datatype (the terminals return number, boolean or string)."""
    if "Boolean" in type_name:
        return "boolean"
    if any(k in type_name for k in ("Int", "Long", "Short", "Byte", "Double", "Float", "BigDecimal")):
        return "number"
    return "string"


def _type_names(cls: Any) -> set[str]:
    """The class's name and the names of all its supertypes."""
    return {cls.name, *(s.name for s in cls.eAllSuperTypes())}


def _action(pr: Any) -> str:
    return "" if _creates_object(pr.body) else f"{{{_ln(pr.semanticType.name)}}} "


def _build_langium_grammar(dlang: Any, doc_type: Any | None = None) -> str:
    """Emit a native Langium grammar directly from DerivedLanguage.grammarFragments."""
    pkg = dlang.productPackage
    raw_gname = f"{pkg.name}_{doc_type.id}" if doc_type is not None else pkg.name
    gname = raw_gname[0].upper() + raw_gname[1:]
    lines: list[str] = [f"grammar {gname}", ""]

    all_prods = [p for tf in dlang.grammarFragments for p in tf.productions]
    all_terms = {t.name: t for tf in dlang.grammarFragments for t in tf.terminals}
    # (returned class, features the rule assigns) for every emitted rule with a declared return type
    list_assigned = set().union(*(_list_assigned(pr) for pr in all_prods))
    terminal_types: dict[tuple[str, str], set[str]] = {}
    for pr in all_prods:
        for key, kinds in _terminal_types(pr, all_terms).items():
            terminal_types.setdefault(key, set()).update(kinds)
    rule_assignments: list[tuple[Any, set[str]]] = [
        (pr.semanticType, _assigned_features(pr.body)) for pr in all_prods if pr.semanticType is not None
    ]

    # Entry rule
    if doc_type is not None and doc_type.entryProduction is not None:
        ep = doc_type.entryProduction
        if doc_type.isTopLevel and len(doc_type.bindings) > 0:
            # Top-level document: its entries are top-level objects of the forest model, held by a
            # synthetic document node (an editor artifact, not a class of the language)
            alts = [_ln(b.entryProduction.name) for b in doc_type.bindings if b.entryProduction is not None]
            lines.append(f"entry TopLevelDoc: ({' | '.join(f'items+={a}' for a in alts)})*;")
        elif len(doc_type.bindings) > 0:
            # Owner document: one owner object holding the entries of every attachment to its class
            # (the runtime reads every attachment as a list, so `+=`; a single-valued containment takes at most one)
            parts: list[str] = []
            for rb in doc_type.bindings:
                if rb.containment is not None and rb.entryProduction is not None:
                    bound = "?" if rb.containment.upper == 1 else "*"
                    parts.append(f"{rb.containment.name}+={_ln(rb.entryProduction.name)}{bound}")
                    list_assigned.update((t, rb.containment.name) for t in _type_names(doc_type.ownerType))
            owner = _ln(doc_type.ownerType.name)
            body_str = " ".join(parts) if parts else f"{{{owner}}}"
            lines.append(f"entry {doc_type.ownerType.name}Doc returns {owner}: {body_str};")
            rule_assignments.append(
                (doc_type.ownerType, {rb.containment.name for rb in doc_type.bindings if rb.containment is not None})
            )
        else:
            lines.append(
                f"entry {_ln(ep.name)} returns {_ln(ep.semanticType.name)}: {_action(ep)}{_emit_gexpr(ep.body)};"
            )
    elif all_prods:
        ep = all_prods[0]
        lines.append(
            f"entry {_ln(ep.name)} returns {_ln(ep.semanticType.name)}: {_action(ep)}{_emit_gexpr(ep.body)};"
        )

    entry_name = (
        doc_type.entryProduction.name
        if doc_type is not None and len(doc_type.bindings) == 0 and doc_type.entryProduction is not None
        else ""
    )
    for pr in all_prods:
        if pr.name == entry_name:
            continue
        # a production without assignment or rule call (keywords only) still constructs an object of its
        # class: Langium needs an explicit action for that ("This parser rule does not create an object")
        lines.append(
            f"{_ln(pr.name)} returns {_ln(pr.semanticType.name)}: {_action(pr)}{_emit_gexpr(pr.body)};"
        )

    lines.append("")
    # Interfaces from productPackage EClasses so 'returns <Cls>' resolves natively
    for cls in pkg.eClassifiers:
        sup = ""
        if cls.eSuperTypes:
            sup = " extends " + ", ".join(_ln(s.name) for s in cls.eSuperTypes)
        lines.append(f"interface {_ln(cls.name)}{sup} {{")
        # Langium requires every rule returning a type (or a subtype) to assign each required property of
        # that type. A property is required here only if every such rule assigns it; the Ecore multiplicity
        # of a feature no rule sets (left to its default or to a graphical tool) is the validator's job.
        rules_of_cls = [assigned for typ, assigned in rule_assignments if cls.name in _type_names(typ)]
        inherited = {f.name for sup in cls.eAllSuperTypes() for f in sup.eStructuralFeatures}
        for sf in cls.eStructuralFeatures:
            if sf.name in inherited:  # declared by a supertype's interface; Langium forbids redeclaring it
                continue
            many = "[]" if (cls.name, sf.name) in list_assigned else ""
            always_assigned = all(sf.name in assigned for assigned in rules_of_cls)
            opt = "" if sf.lower >= 1 and always_assigned else "?"
            if isinstance(sf, EAttribute):
                assigned_kinds = terminal_types.get((cls.name, sf.name))
                lt = (
                    " | ".join(sorted(assigned_kinds))
                    if assigned_kinds
                    else _attribute_type(sf.eType.name if sf.eType is not None else "EString")
                )
                if many and " | " in lt:
                    lt = f"({lt})"
                lines.append(f"    {sf.name}{opt}: {lt}{many};")
            elif isinstance(sf, EReference):
                tname = _ln(sf.eType.name) if sf.eType is not None else "string"
                if sf.containment:
                    arr = "[]" if sf.upper == -1 or sf.upper > 1 or many else ""
                    lines.append(f"    {sf.name}{opt}: {tname}{arr};")
                else:
                    lines.append(f"    {sf.name}{opt}: @{tname}{many};")
        lines.append("}")
    lines.append("")
    # Terminals
    for tname, td in sorted(all_terms.items()):
        t_id = tname or td.id
        if not t_id:
            continue
        hid = "hidden " if td.hidden else ""
        ret = (
            " returns number"
            if t_id == "INT"
            else (" returns boolean" if t_id == "BOOLEAN" else "")
        )
        lines.append(f"{hid}terminal {t_id}{ret}: {td.pattern};")
    if "WS" not in all_terms:
        lines.append(r"hidden terminal WS: /\s+/;")

    return "\n".join(lines) + "\n"


def _serialize_gexpr(expr: Any, out: list[dict[str, Any]]) -> None:
    if expr is None:
        return
    cn = expr.eClass.name
    if cn == "Keyword":
        out.append({"kind": "keyword", "value": expr.value})
    elif cn == "Sequence":
        for el in expr.elements:
            _serialize_gexpr(el, out)
    elif cn == "Alternative":
        for op in expr.options:
            _serialize_gexpr(op, out)
    elif cn == "AttributeAssignment":
        out.append(
            {
                "kind": "assignment",
                "feature": expr.feature.name if expr.feature else "",
                "terminals": [t.name for t in expr.terminals],
            }
        )
    elif cn == "ReferenceSite":
        out.append(
            {
                "kind": "cross_ref",
                "site_id": expr.id,
                "feature": expr.feature.name if expr.feature else "",
                "target_class": expr.targetType.name if expr.targetType else "",
                "ref_terminal": expr.terminal.name if expr.terminal else "ID",
            }
        )


def build_product_descriptor(dlang: Any) -> dict[str, Any]:
    """Derive a complete transport/UI descriptor strictly from DerivedLanguage EObjects."""
    pkg = dlang.productPackage
    classes_desc: list[dict[str, Any]] = []
    for cls in pkg.eClassifiers:
        attrs = []
        refs = []
        for sf in cls.eStructuralFeatures:
            if isinstance(sf, EAttribute):
                et = sf.eType.name if sf.eType is not None else "EString"
                tname = (
                    "Int"
                    if et == "EInt"
                    else "Boolean"
                    if et == "EBoolean"
                    else "String"
                )
                dval = sf.default_value
                if hasattr(dval, "name"):
                    dval = dval.name
                attrs.append(
                    {
                        "name": sf.name,
                        "type": tname,
                        "lower": int(sf.lower),
                        "upper": "*" if sf.upper == -1 else int(sf.upper),
                        "required": int(sf.lower) >= 1,
                        "default": dval,
                    }
                )
            elif isinstance(sf, EReference):
                refs.append(
                    {
                        "name": sf.name,
                        "target": sf.eType.name if sf.eType is not None else "",
                        "containment": bool(sf.containment),
                        "lower": int(sf.lower),
                        "upper": "*" if sf.upper == -1 else int(sf.upper),
                    }
                )
        classes_desc.append(
            {
                "name": cls.name,
                "abstract": bool(cls.abstract),
                "supertypes": [s.name for s in cls.eSuperTypes],
                "attributes": attrs,
                "references": refs,
            }
        )

    mappings_desc: list[dict[str, Any]] = []
    tools_desc: list[dict[str, Any]] = []
    for gf in dlang.graphicalFragments:
        for mp in gf.mappings:
            if mp.eClass.name == "ReferenceEdgeMapping":
                ref = mp.reference
                mappings_desc.append(
                    {
                        "id": mp.id,
                        "kind": "ReferenceEdgeMapping",
                        "domain_class": mp.domainClass.name if mp.domainClass else "",
                        "reference": ref.name if ref else "",
                        "target_class": ref.eType.name if ref and ref.eType is not None else "",
                        "source_node": mp.sourceNode.id if mp.sourceNode else "",
                        "target_node": mp.targetNode.id if mp.targetNode else "",
                        "labels": [lbl.attribute.name for lbl in mp.labels if lbl.attribute],
                    }
                )
                continue
            md: dict[str, Any] = {
                "id": mp.id,
                "kind": mp.eClass.name,
                "domain_class": mp.domainClass.name if mp.domainClass else "",
                "containment": mp.containment.name if mp.containment else "",
                "style": mp.style.name if hasattr(mp.style, "name") else mp.style,
                "labels": [lbl.attribute.name for lbl in mp.labels if lbl.attribute],
            }
            if mp.eClass.name == "EdgeMapping":
                md["source_feature"] = mp.sourceFeature.name if mp.sourceFeature else ""
                md["target_feature"] = mp.targetFeature.name if mp.targetFeature else ""
            else:
                md["endpoint_eligible"] = bool(mp.isEndpointEligible)
            mappings_desc.append(md)
        for tl in gf.tools:
            td: dict[str, Any] = {
                "id": tl.id,
                "kind": tl.eClass.name,
                "mapping": tl.mapping.id if tl.mapping else "",
            }
            if tl.eClass.name in ("CreateNode", "CreateEdge"):
                td["initializations"] = [
                    {
                        "feature": ini.feature.name if ini.feature else "",
                        "source_kind": ini.sourceKind.name,
                        "input_domain": (
                            ini.inputBinding.domain.name
                            if ini.inputBinding is not None
                            and hasattr(ini.inputBinding.domain, "name")
                            else None
                        ),
                        "constant": ini.constantValue,
                    }
                    for ini in tl.initializations
                ]
            elif tl.eClass.name == "EditAttribute":
                td["attribute"] = tl.attribute.name if tl.attribute else ""
                td["input_domain"] = (
                    tl.inputBinding.domain.name
                    if tl.inputBinding is not None
                    and hasattr(tl.inputBinding.domain, "name")
                    else "STRING"
                )
            elif tl.eClass.name == "EditReference":
                td["reference"] = tl.reference.name if tl.reference else ""
            tools_desc.append(td)

    rules_desc: list[dict[str, Any]] = []
    terms_desc: list[dict[str, Any]] = []
    for tf in dlang.grammarFragments:
        for tm in tf.terminals:
            terms_desc.append(
                {"name": tm.name, "pattern": tm.pattern, "hidden": bool(tm.hidden)}
            )
        for pr in tf.productions:
            elems: list[dict[str, Any]] = []
            _serialize_gexpr(pr.body, elems)
            rules_desc.append(
                {
                    "id": pr.id,
                    "name": pr.name,
                    "constructs_class": pr.semanticType.name if pr.semanticType else "",
                    "elements": elems,
                }
            )

    scopes_desc: list[dict[str, Any]] = []
    for itg in dlang.integrationFragments:
        for sc in itg.scopes:
            scopes_desc.append(
                {
                    "id": sc.id,
                    "site_id": sc.site.id if sc.site else "",
                    "feature": sc.site.feature.name
                    if sc.site and sc.site.feature
                    else "",
                    "source_class": (
                        sc.site.feature.eContainingClass.name
                        if sc.site
                        and sc.site.feature
                        and sc.site.feature.eContainingClass
                        else ""
                    ),
                    "target_class": sc.site.targetType.name
                    if sc.site and sc.site.targetType
                    else "",
                    "naming_attribute": sc.namingAttribute.name
                    if sc.namingAttribute
                    else "name",
                    "scope_kind": sc.scopeExpr.kind.name
                    if sc.scopeExpr and hasattr(sc.scopeExpr.kind, "name")
                    else "GLOBAL",
                }
            )

    constraints_desc: list[dict[str, Any]] = []
    for cst in dlang.semanticConstraints:
        ck = cst.eClass.name
        if ck == "LexicalDomainConstraint":
            constraints_desc.append(
                {
                    "kind": ck,
                    "attribute": cst.attribute.name if cst.attribute else "",
                    "owner_class": (
                        cst.attribute.eContainingClass.name
                        if cst.attribute and cst.attribute.eContainingClass
                        else ""
                    ),
                    "domain": cst.domain.name
                    if hasattr(cst.domain, "name")
                    else str(cst.domain),
                }
            )
        elif ck == "PresenceConstraint":
            constraints_desc.append(
                {
                    "kind": ck,
                    "owner_class": cst.owner.name if cst.owner else "",
                    "attributes": [a.name for a in cst.attributes],
                }
            )
        elif ck == "UniqueNameConstraint":
            constraints_desc.append(
                {
                    "kind": ck,
                    "attribute": cst.attribute.name if cst.attribute else "",
                    "owner_class": (
                        cst.attribute.eContainingClass.name
                        if cst.attribute and cst.attribute.eContainingClass
                        else ""
                    ),
                }
            )

    # Models are forests (no root class). An editor session edits one top-level object, the "session
    # object", which hosts the diagram and the owner document of its class: the class owning most of the
    # containments of the graphical mappings and owner attachments (ties: by name).
    owner_votes: dict[str, int] = {}
    for gf in dlang.graphicalFragments:
        for mp in gf.mappings:
            cref = getattr(mp, "containment", None)
            if cref is not None and cref.eContainingClass is not None:
                owner_votes[cref.eContainingClass.name] = owner_votes.get(cref.eContainingClass.name, 0) + 1
    for dt in dlang.documentTypes:
        if not dt.isTopLevel and dt.ownerType is not None:
            owner_votes[dt.ownerType.name] = owner_votes.get(dt.ownerType.name, 0) + len(dt.bindings)
    session_class = min(owner_votes, key=lambda n: (-owner_votes[n], n)) if owner_votes else ""

    doc_types = [
        {
            "id": dt.id,
            "is_top_level": bool(dt.isTopLevel),
            # the editor session's object hosts the diagram; its owner document is the main document
            "is_session_document": not dt.isTopLevel and dt.ownerType is not None
            and dt.ownerType.name == session_class,
            "semantic_type": dt.semanticType.name if dt.semanticType else "",
            "owner_type": dt.ownerType.name if dt.ownerType else "",
            "containment": dt.containment.name if dt.containment else None,
            "containment_feature": ",".join(
                rb.containment.name for rb in dt.bindings if rb.containment is not None
            ) or None,
            "entry_productions": [rb.entryProduction.name for rb in dt.bindings if rb.entryProduction is not None],
            "entry_production": dt.entryProduction.name if dt.entryProduction else "",
        }
        for dt in dlang.documentTypes
    ]

    return {
        "id": dlang.id,
        "outcome": dlang.outcome.name,
        "runnable": dlang.outcome.name == "COMPATIBLE",
        "ecore_nsuri": pkg.nsURI,
        "session_class": session_class,
        "classes": classes_desc,
        "graphical": {"mappings": mappings_desc, "tools": tools_desc},
        "textual": {"rules": rules_desc, "terminals": terms_desc},
        "integration": {
            "document_types": doc_types,
            "scopes": scopes_desc,
            "constraints": constraints_desc,
        },
        "document_types": doc_types,
    }


def generate_editor_from_derived(
    dlang: Any,
    out_dir: Path,
    allow_invalid: bool = False,
    run_langium: bool = True,
) -> dict[str, Any]:
    """Generate native Langium grammars & product descriptor from DerivedLanguage."""
    if dlang.outcome.name != "COMPATIBLE" and not allow_invalid:
        raise ValueError(
            f"Refusing to generate editor for non-compatible DerivedLanguage '{dlang.id}' (outcome={dlang.outcome.name})"
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    # Persist product.ecore alongside descriptor so runtime can load it directly
    from pyecore.resources import URI, ResourceSet

    if dlang.productPackage is not None and not (out_dir / "product.ecore").exists():
        rs_tmp = ResourceSet()
        res_tmp = rs_tmp.create_resource(URI(str(out_dir / "product.ecore")))
        res_tmp.append(dlang.productPackage)
        res_tmp.save()

    desc = build_product_descriptor(dlang)
    (out_dir / "product_descriptor.json").write_text(
        json.dumps(desc, indent=2), encoding="utf-8"
    )

    dts = list(dlang.documentTypes)
    has_prods = any(len(tf.productions) > 0 for tf in dlang.grammarFragments)
    generated_grammars: list[str] = []
    if not dts and not has_prods:
        return {
            "out_dir": str(out_dir),
            "outcome": dlang.outcome.name,
            "runnable": desc["runnable"],
            "grammars": [],
        }

    lang_root = out_dir / "langium"
    lang_root.mkdir(parents=True, exist_ok=True)

    targets = [(dt.id, dt) for dt in dts] if dts else [("default", None)]
    for dt_id, dt in targets:
        dt_dir = lang_root / dt_id
        dt_dir.mkdir(parents=True, exist_ok=True)
        gram_txt = _build_langium_grammar(dlang, dt)
        gram_file = dt_dir / f"{dt_id}.langium"
        gram_file.write_text(gram_txt, encoding="utf-8")
        generated_grammars.append(str(gram_file))

        lcfg = {
            "projectName": f"hlpl_{dt_id}",
            "languages": [
                {
                    "id": dt_id,
                    "grammar": f"{dt_id}.langium",
                    "fileExtensions": [f".{dt_id}"],
                }
            ],
            "out": "generated",
        }
        (dt_dir / "langium-config.json").write_text(
            json.dumps(lcfg, indent=2), encoding="utf-8"
        )
        if run_langium:
            langium_cli = WORKBENCH / "node_modules" / ".bin" / "langium.exe"
            cmd = (
                [str(langium_cli), "generate"]
                if langium_cli.exists()
                else ["bunx", "langium", "generate"]
            )
            proc = subprocess.run(
                cmd,
                cwd=str(dt_dir),
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                raise RuntimeError(
                    f"langium generate failed in {dt_dir}: {proc.stdout}\n{proc.stderr}"
                )

    return {
        "out_dir": str(out_dir),
        "outcome": dlang.outcome.name,
        "runnable": desc["runnable"],
        "grammars": generated_grammars,
    }
