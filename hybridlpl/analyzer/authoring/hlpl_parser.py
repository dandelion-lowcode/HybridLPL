"""Lark-based parser & Ecore model builder for the .hlpl authoring DSL (V7)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import z3
from lark import Lark, Transformer, v_args
from lark.exceptions import VisitError
from pyecore.ecore import EAttribute, EClass, EReference
from pyecore.resources import URI

from authoring.langium_importer import import_langium_fragment, parse_langium_grammars
from composition.bool_expr import ast_to_z3
from authoring.uvl_importer import ExpressionBuilder, import_uvl_to_ecore
from models.ecore_registry import MetamodelRegistry
from models.ecore_utils import resolve_ecore

_GRAMMAR_PATH = Path(__file__).resolve().parent / "hlpl.lark"
_HLPL_PARSER = Lark(
    _GRAMMAR_PATH.read_text(encoding="utf-8"),
    parser="lalr",
    propagate_positions=True,
)


def _unquote(s: str) -> str:
    return s[1:-1] if len(s) >= 2 and s[0] == '"' and s[-1] == '"' else s


def _feat(tok: Any) -> str:
    """Feature name of a ``REL_FEAT`` token (``.name`` -> ``name``)."""
    return str(tok).lstrip(".")


def _flatten(items: Any) -> list[Any]:
    """Statements and block items; a comma list or an endpoint pair yields several of them."""
    out: list[Any] = []
    for it in items:
        if isinstance(it, list):
            out.extend(it)
        else:
            out.append(it)
    return out


# Keywords of the grammar: an id declared in HLPL (family, module, node, edge, refedge) must not be one,
# so that no word of a specification can read as both (2026-12-11 decision).
KEYWORDS: frozenset[str] = frozenset(
    re.findall(r'"([a-z_]+)"', _GRAMMAR_PATH.read_text(encoding="utf-8"))
)


def _declared_id(tok: Any, what: str) -> str:
    name = str(tok)
    if name in KEYWORDS:
        raise ValueError(f"{what} id '{name}' is a keyword of the DSL; choose another name")
    return name


@v_args(inline=True)
class _HlplAstTransformer(Transformer):
    def start(self, *items: Any) -> list[dict[str, Any]]:
        return _flatten(items)

    def family_decl(self, name: Any) -> dict[str, Any]:
        return {"kind": "family", "name": _declared_id(name, "family")}

    def metamodel_decl(self, path: Any) -> dict[str, Any]:
        return {"kind": "metamodel", "path": _unquote(str(path))}

    def features_decl(self, path: Any) -> dict[str, Any]:
        return {"kind": "features", "path": _unquote(str(path))}

    def import_module_decl(self, path: Any) -> dict[str, Any]:
        return {"kind": "import_module", "path": _unquote(str(path))}

    def module_decl(self, name: Any, *items: Any) -> dict[str, Any]:
        return {"kind": "module", "name": _declared_id(name, "module"), "items": _flatten(items)}

    def activate_decl(self, name: Any, expr: Any) -> dict[str, Any]:
        return {"kind": "activate", "module": str(name), "expr": expr}

    def import_classifiers_stmt(self, ids: list[str], path: Any) -> dict[str, Any]:
        return {
            "kind": "import_classifiers",
            "classifiers": ids,
            "path": _unquote(str(path)),
        }

    def extend_stmt(self, tgt: Any, *qfs: tuple[str, str]) -> dict[str, Any]:
        """``extend T from C.f, C.g``: features ``f`` and ``g`` of carrier class ``C`` added to ``T``."""
        carriers = {c for c, _ in qfs}
        if len(carriers) != 1:
            raise ValueError(f"extend {tgt}: all features must come from one carrier class, got {sorted(carriers)}")
        return {
            "kind": "extend",
            "target": str(tgt),
            "carrier": qfs[0][0],
            "features": [f for _, f in qfs],
        }

    def node_stmt(
        self, nid: Any, dcls: Any, qf: tuple[str, str], *props: Any
    ) -> dict[str, Any]:
        return {
            "kind": "node",
            "id": _declared_id(nid, "node"),
            "domain_class": str(dcls),
            "owner": qf[0],
            "containment": qf[1],
            "props": list(props),
        }

    def node_shape(self, s: Any) -> tuple[str, str]:
        return ("shape", str(s))

    def node_label(self, l: Any) -> tuple[str, str]:
        return ("label", _feat(l))

    def node_endpoint(self) -> tuple[str, bool]:
        return ("endpoint", True)

    def edge_stmt(
        self, eid: Any, dcls: Any, qf: tuple[str, str], *props: Any
    ) -> dict[str, Any]:
        return {
            "kind": "edge",
            "id": _declared_id(eid, "edge"),
            "domain_class": str(dcls),
            "owner": qf[0],
            "containment": qf[1],
            "props": _flatten(props),
        }

    def edge_ends(self, s: Any, t: Any) -> list[tuple[str, str]]:
        """``.s -> .t``: the edge connects the targets of references ``s`` (start) and ``t`` (end)."""
        return [("source", _feat(s)), ("target", _feat(t))]

    def edge_label(self, l: Any) -> tuple[str, str]:
        return ("label", _feat(l))

    def edge_arrow(self, a: Any) -> tuple[str, str]:
        return ("arrow", str(a))

    def refedge_stmt(self, rid: Any, qf: tuple[str, str], *items: Any) -> dict[str, Any]:
        """``refedge <id> for <Owner>.<ref> { <node> -> <node> label .<attr>? }``: exactly one
        source and one target node mapping, at most one label (an attribute of the target)."""
        rid = _declared_id(rid, "refedge")
        props: list[tuple[str, str]] = _flatten(items)
        for key, (lo, hi) in {"source": (1, 1), "target": (1, 1), "label": (0, 1)}.items():
            n = sum(1 for k, _ in props if k == key)
            if not lo <= n <= hi:
                expected = "exactly one" if lo == hi else "at most one"
                raise ValueError(f"refedge '{rid}' needs {expected} '{key}' (found {n})")
        values = dict(props)
        return {
            "kind": "refedge",
            "id": str(rid),
            "owner": qf[0],
            "reference": qf[1],
            "source": values["source"],
            "target": values["target"],
            "label": values.get("label"),
        }

    def refedge_ends(self, s: Any, t: Any) -> list[tuple[str, str]]:
        return [("source", str(s)), ("target", str(t))]

    def refedge_label(self, l: Any) -> tuple[str, str]:
        return ("label", _feat(l))

    def connect_stmt(self, rid: Any) -> dict[str, Any]:
        return {"kind": "connect", "mapping_id": str(rid)}

    def disconnect_stmt(self, rid: Any) -> dict[str, Any]:
        return {"kind": "disconnect", "mapping_id": str(rid)}

    def create_stmt(self, mid: Any, *inits: Any) -> dict[str, Any]:
        return {"kind": "create", "mapping_id": str(mid), "inits": _flatten(inits)}

    def init_input(self, feat: Any, dom: Any) -> dict[str, Any]:
        return {"kind": "input", "feature": _feat(feat), "domain": str(dom)}

    def init_ends(self, s: Any, t: Any) -> list[dict[str, Any]]:
        """``.s -> .t``: reference ``s`` from the drawn edge's start, ``t`` from its end."""
        return [
            {"kind": "endpoint", "feature": _feat(s), "dir": "source"},
            {"kind": "endpoint", "feature": _feat(t), "dir": "target"},
        ]

    def init_end(self, feat: Any, end: Any) -> dict[str, Any]:
        """``.f from start`` / ``.f from end``: one reference from one endpoint of the drawn edge."""
        return {"kind": "endpoint", "feature": _feat(feat), "dir": "source" if str(end) == "start" else "target"}

    def init_const(self, feat: Any, val: Any) -> dict[str, Any]:
        return {"kind": "const", "feature": _feat(feat), "value": _unquote(str(val))}

    def edit_stmt(self, qf: tuple[str, str], dom: Any = None) -> dict[str, Any]:
        return {
            "kind": "edit",
            "mapping_id": qf[0],
            "feature": qf[1],
            "domain": str(dom) if dom else "STRING",
        }

    def delete_stmt(self, mid: Any) -> dict[str, Any]:
        return {"kind": "delete", "mapping_id": str(mid)}

    def grammar_stmt(self, path: Any) -> dict[str, Any]:
        return {"kind": "grammar", "path": _unquote(str(path))}

    def attach_owner(self, prod: Any, qf: tuple[str, str]) -> dict[str, Any]:
        """``attach P to Owner.ref``: entries of ``P`` are children of an ``Owner`` object."""
        return {"kind": "attach", "prod": str(prod), "owner": qf[0], "containment": qf[1]}

    def attach_top(self, prod: Any) -> dict[str, Any]:
        """``attach P at top level``: entries of ``P`` are top-level objects of the model."""
        return {"kind": "attach", "prod": str(prod), "owner": None, "containment": None}

    def scope_stmt(self, *qfs: tuple[str, str]) -> dict[str, Any]:
        """``scope P.a, P.b named by C.attr``: a global binding (the only scope kind of the DSL)."""
        *sites, named_qf = qfs
        prods = {p for p, _ in sites}
        if len(prods) != 1:
            raise ValueError(f"scope: all reference sites must belong to one production, got {sorted(prods)}")
        return {
            "kind": "scope",
            "prod": sites[0][0],
            "refs": [r for _, r in sites],
            "target_class": named_qf[0],
            "naming_attr": named_qf[1],
        }

    def restrict_attr(self, qf: tuple[str, str], dom: Any) -> dict[str, Any]:
        return {
            "kind": "restrict_attr",
            "class_name": qf[0],
            "feature": qf[1],
            "domain": str(dom),
        }

    def replace_terminal_stmt(self, qf: tuple[str, str], dom: Any) -> dict[str, Any]:
        return {
            "kind": "replace_terminal",
            "prod": qf[0],
            "feature": qf[1],
            "terminal": str(dom),
        }

    def lexical_stmt(self, qf: tuple[str, str], dom: Any) -> dict[str, Any]:
        return {
            "kind": "lexical",
            "class_name": qf[0],
            "feature": qf[1],
            "domain": str(dom),
        }

    def internal_stmt(self, cls: Any, feat: Any = None) -> dict[str, Any]:
        return {
            "kind": "internal",
            "class_name": str(cls),
            "feature": _feat(feat) if feat else None,
        }

    def rep_item(self, cls: Any, feat: Any = None) -> tuple[str, str | None]:
        return (str(cls), _feat(feat) if feat else None)

    def represent_stmt(self, *items: tuple[str, str | None]) -> list[dict[str, Any]]:
        """``represent C, C.f, ...``: one representation intention per listed element."""
        return [{"kind": "represent", "class_name": c, "feature": f} for c, f in items]

    # Intention modes: the internal names stay the keywords of the previous syntax.
    def mode_at_least_one(self) -> str:
        return "at_least_one"

    def mode_every_operation(self) -> str:
        return "every_operation"

    def mode_every_site(self) -> str:
        return "every_site"

    def mode_some_site(self) -> str:
        return "some_site"

    def mode_target_wise(self) -> str:
        return "target_wise"

    def req_site(self) -> str:
        return "require_site"

    def addr_req_stmt(self, *args: Any) -> list[dict[str, Any]]:
        """``address C.f, ... [at every site | at some site | at some site per target]
        [, with at least one site]``: one addressability intention per listed reference."""
        qfs = [a for a in args if isinstance(a, tuple)]
        flags = [a for a in args if isinstance(a, str)]
        mode = next((f for f in flags if f != "require_site"), "every_site")
        return [
            {
                "kind": "require_addressability",
                "class_name": c,
                "feature": f,
                "mode": mode,
                "require_site": "require_site" in flags,
            }
            for c, f in qfs
        ]

    def require_stmt(self, *args: Any) -> list[dict[str, Any]]:
        """``initialize C, ... [by at least one operation | by every operation]``."""
        mode = next((str(a) for a in args if str(a) in ("at_least_one", "every_operation") and not hasattr(a, "type")), "every_operation")
        classes = [str(a) for a in args if hasattr(a, "type")]
        return [{"kind": "require", "class_name": c, "mode": mode} for c in classes]

    def id_list(self, *ids: Any) -> list[str]:
        return [str(x) for x in ids]

    def qual_feat(self, lhs: Any, rhs: Any) -> tuple[str, str]:
        return (str(lhs), _feat(rhs))

    def iff_expr(self, first: Any, *rest: Any) -> Any:
        cur = first
        for r in rest:
            cur = ("iff", cur, r)
        return cur

    def implies_expr(self, first: Any, *rest: Any) -> Any:
        cur = first
        for r in rest:
            cur = ("implies", cur, r)
        return cur

    def or_expr(self, first: Any, *rest: Any) -> Any:
        cur = first
        for r in rest:
            cur = ("or", cur, r)
        return cur

    def and_expr(self, first: Any, *rest: Any) -> Any:
        cur = first
        for r in rest:
            cur = ("and", cur, r)
        return cur

    def bool_not(self, op: Any) -> Any:
        return ("not", op)

    def bool_const(self, val: Any) -> Any:
        return ("const", str(val) == "true")

    def bool_var(self, name: Any) -> Any:
        return ("var", str(name))


_TRANSFORMER = _HlplAstTransformer()


# Syntax removed in step 3 (no root, forest models): a clear message instead of a parse error.
_REMOVED_SYNTAX: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^\s*root\s+\w+\s*$"),
     "`root C` was removed: models are forests (any object may be top-level)"),
    (re.compile(r"^\s*unique\s+\w+\.\w+\s+within\b"),
     "`unique C.a within ...` was removed: declare the key in Ecore (`iD=\"true\"`; Emfatic `attr id`)"),
    (re.compile(r"^\s*restrict\s+node\b"),
     "`restrict node` was removed: editors derive input validation from `restrict C.a to D`"),
    (re.compile(r"^\s*restrict\s+assignment\b"),
     "`restrict assignment` was removed: editors derive input validation from `restrict C.a to D`"),
    (re.compile(r"^\s*attach\b.*\bin\s+(root|owner)\s+document\b"),
     "`in root/owner document` was removed: write `attach P to C.ref` or `attach P at top level`, or omit "
     "`attach` (inferred from the containments of the production's class)"),
    (re.compile(r"^\s*require_addressability\b"),
     "`require_addressability C.f mode M` was replaced: write `address C.f` followed by `at every site`, "
     "`at some site`, or `at some site per target`, and `, with at least one site` for `require_site`"),
    (re.compile(r"^\s*require\s+[A-Za-z_]"),
     "`require C mode M` was replaced: write `initialize C by at least one operation` or "
     "`initialize C by every operation`"),
    (re.compile(r"\b[A-Za-z_]\w*\s+from\s+(source|target)\b"),
     "`f from source` / `g from target` was replaced: write `.f -> .g` (the drawn edge's start and end)"),
    (re.compile(r"^\s*(source|target)\s+[A-Za-z_]\w*\s*$"),
     "`source s` / `target t` was replaced: write `.s -> .t` (edge) or `nodeA -> nodeB` (refedge)"),
    (re.compile(r"^\s*extend\s+\w+\s+from\s+\w+\s*\("),
     "`extend T from C (f, g)` was replaced: write `extend T from C.f, C.g`"),
    (re.compile(r"^\s*(label\s+[A-Za-z_]|create\s+\w+\s*\{\s*[A-Za-z_]\w*\s+from\s+input\b)"),
     "a feature inside a block is written relative to the block's class: `label .name`, `.name from input STRING`"),
    (re.compile(r"^\s*scope\b.*\bfrom\s+(root|owner)\b"),
     "`from root/owner` was removed: scopes are global; write `scope P.ref named by C.a`, or omit it "
     "(implicit for a naming attribute `name`)"),
]


def _check_removed_syntax(text: str, path: Path) -> None:
    for lineno, line in enumerate(text.splitlines(), 1):
        code = line.split("//", 1)[0]
        for pattern, message in _REMOVED_SYNTAX:
            if pattern.search(code):
                raise ValueError(f"{path}:{lineno}: {message}")


def parse_hlpl_ast(hlpl_path: Path) -> list[dict[str, Any]]:
    text = hlpl_path.read_text(encoding="utf-8")
    _check_removed_syntax(text, hlpl_path)
    tree = _HLPL_PARSER.parse(text)
    try:
        return _TRANSFORMER.transform(tree)
    except VisitError as e:  # a statement rejected by the transformer: report its own error
        if isinstance(e.orig_exc, ValueError):
            raise ValueError(f"{hlpl_path}: {e.orig_exc}") from None
        raise


ADDRESSABILITY_MODES = {
    "every_site": "EVERY_ACTIVE_SITE",
    "some_site": "SOME_ACTIVE_SITE_ALL_TARGETS",
    "target_wise": "EVERY_TARGET_SOME_SITE",
}
"""DSL keyword of each addressability mode -> literal of ``constraints.AddressabilityMode``."""


def addressability_mode_literal(keyword: str) -> str:
    """Name of the ``AddressabilityMode`` literal for a DSL mode keyword; rejects unknown keywords."""
    if keyword not in ADDRESSABILITY_MODES:
        raise ValueError(f"Unknown addressability mode '{keyword}' (expected one of {sorted(ADDRESSABILITY_MODES)})")
    return ADDRESSABILITY_MODES[keyword]


DOMAIN_ANNOTATION_SOURCE = "urn:hlpl:domain"
"""EAnnotation source of HLPL domain semantics carried by an Ecore/Emfatic metamodel. In Emfatic:
``@EmfaticAnnotationMap(hlpl="urn:hlpl:domain")`` then ``@hlpl(presentOneOf="a b; c d")`` on a class
(positive presence invariants: every instance stores a value for at least one attribute of each
``;``-separated group). Keys are not annotations: they are Ecore ``iD`` attributes (Emfatic ``attr id``),
unique model-wide among the instances of their class. There is no root class: models are forests."""

PRESENCE_KEY = "presentOneOf"
_REMOVED_KEYS = {
    "root": "models are forests (no root class); remove the annotation",
    "uniqueWithin": 'keys are Ecore iD attributes; replace it by iD="true" on the attribute (Emfatic `attr id`)',
}


def _domain_annotations(element: Any) -> list[Any]:
    return [a for a in getattr(element, "eAnnotations", []) if a.source == DOMAIN_ANNOTATION_SOURCE]


def _presence_groups(clf: Any, value: str) -> list[list[Any]]:
    """Attribute groups of a ``presentOneOf`` value: ``;``-separated groups of space-separated
    attribute names of the class (own or inherited single-valued attributes)."""
    groups: list[list[Any]] = []
    for raw in value.split(";"):
        names = raw.split()
        if not names:
            raise ValueError(f"Empty {PRESENCE_KEY} group on class '{clf.name}'")
        attrs = []
        for n in names:
            sf = clf.findEStructuralFeature(n)
            if not isinstance(sf, EAttribute):
                raise ValueError(f"{PRESENCE_KEY} on class '{clf.name}' names '{n}', which is not an attribute")
            attrs.append(sf)
        groups.append(attrs)
    return groups


def _reject_key(key: str, where: str, supported: str) -> None:
    if key in _REMOVED_KEYS:
        raise ValueError(f"{DOMAIN_ANNOTATION_SOURCE} key '{key}' on {where} is no longer supported: {_REMOVED_KEYS[key]}")
    raise ValueError(f"Unknown {DOMAIN_ANNOTATION_SOURCE} key '{key}' on {where}; supported keys here: {supported}")


def read_domain_annotations(packages: list[Any]) -> list[tuple[Any, list[Any]]]:
    """Read the HLPL domain annotations of the base metamodel packages: the (class, attributes)
    positive presence invariants. Annotations of other sources are ignored. Unknown keys, the removed
    keys ``root`` and ``uniqueWithin``, and annotations on unsupported elements (packages, data types,
    features, operations) are rejected with an explanation."""
    presence: list[tuple[Any, list[Any]]] = []
    for pkg in packages:
        if _domain_annotations(pkg):
            raise ValueError(f"{DOMAIN_ANNOTATION_SOURCE} annotation on package '{pkg.name}' is not supported")
        for clf in pkg.eClassifiers:
            anns = _domain_annotations(clf)
            if not isinstance(clf, EClass):
                if anns:
                    raise ValueError(f"{DOMAIN_ANNOTATION_SOURCE} annotation on data type '{clf.name}' is not supported")
                continue
            for ann in anns:
                details = {str(k): str(v) for k, v in ann.details.items()}
                for key in details:
                    if key != PRESENCE_KEY:
                        _reject_key(key, f"class '{clf.name}'", PRESENCE_KEY)
                if PRESENCE_KEY in details:
                    presence += [(clf, g) for g in _presence_groups(clf, details[PRESENCE_KEY])]
            for op in getattr(clf, "eOperations", []):
                if _domain_annotations(op):
                    raise ValueError(f"{DOMAIN_ANNOTATION_SOURCE} annotation on operation '{clf.name}.{op.name}' is not supported")
            for sf in clf.eStructuralFeatures:
                where = f"{'attribute' if isinstance(sf, EAttribute) else 'reference'} '{clf.name}.{sf.name}'"
                for ann in _domain_annotations(sf):
                    for key in ann.details.keys():
                        _reject_key(str(key), where, "none")
                    raise ValueError(f"{DOMAIN_ANNOTATION_SOURCE} annotation on {where} is not supported")
    return presence


def reject_domain_annotations(pkg: Any, origin: str) -> None:
    """Domain annotations are read from the base metamodel only; an optional module's classifiers
    must not carry them (they would otherwise leak into the unconditional base module). Keys (Ecore
    ``iD``) are part of the attribute and are allowed in module packages."""
    elements = [pkg, *pkg.eClassifiers]
    for clf in pkg.eClassifiers:
        elements += list(getattr(clf, "eStructuralFeatures", [])) + list(getattr(clf, "eOperations", []))
    for el in elements:
        for ann in _domain_annotations(el):
            for key in ann.details.keys():
                if str(key) in _REMOVED_KEYS:
                    _reject_key(str(key), f"'{getattr(el, 'name', el)}' imported by {origin}", PRESENCE_KEY)
            raise ValueError(
                f"{DOMAIN_ANNOTATION_SOURCE} annotation on '{getattr(el, 'name', el)}' imported by {origin} "
                "is not supported; domain annotations are read from the base metamodel only"
            )


def is_key_attribute(sf: Any) -> bool:
    """Ecore ``iD``: the attribute is a key, unique model-wide among the instances of its class."""
    return isinstance(sf, EAttribute) and bool(getattr(sf, "iD", False))


def _conforms(c: Any, d: Any) -> bool:
    """Every instance of ``c`` is an instance of ``d``."""
    c, d = resolve_ecore(c), resolve_ecore(d)
    supers: Any = getattr(c, "eAllSuperTypes", None)
    return c is d or (isinstance(c, EClass) and d in supers())


def _want_attr(sf: Any) -> bool:
    return isinstance(sf, EAttribute)


def _want_cross_ref(sf: Any) -> bool:
    return isinstance(sf, EReference) and not sf.containment


def _want_containment_of(cls: Any) -> Any:
    return lambda sf: isinstance(sf, EReference) and bool(sf.containment) and _conforms(cls, sf.eType)


def load_hlpl_family(
    hlpl_path: Path,
    reg: MetamodelRegistry | None = None,
) -> tuple[MetamodelRegistry, Any, dict[str, Any]]:
    """
    Parse an .hlpl family specification (via Lark) + referenced .ecore, .uvl, and .langium files
    into a typed family.LanguageFamily EObject.

    Models are forests (no root class). Keys are Ecore ``iD`` attributes, placed in the module that
    contributes the attribute. A module's textual entry productions (not called by another production
    of its grammars) are attached as inferred from the containments that can hold their class (none:
    top level; one: that containment; several: ambiguous, an explicit ``attach`` is required), unless
    an ``attach`` statement (of any module) names them. A reference site of a module's grammar gets an
    implicit global scope binding naming its target class's attribute ``name``, unless a ``scope``
    statement (of any module) binds it.
    """
    if reg is None:
        reg = MetamodelRegistry()

    base_dir = hlpl_path.parent
    items = parse_hlpl_ast(hlpl_path)

    family_name = hlpl_path.stem
    uvl_path: Path | None = None
    ecore_paths: list[Path] = []
    top_stmts: list[dict[str, Any]] = []
    module_items: list[dict[str, Any]] = []
    activations: list[dict[str, Any]] = []

    for it in items:
        k = it["kind"]
        if k == "family":
            family_name = it["name"]
        elif k == "metamodel":
            ecore_paths.append((base_dir / it["path"]).resolve())
        elif k == "features":
            uvl_path = (base_dir / it["path"]).resolve()
        elif k == "import_module":
            imp_items = parse_hlpl_ast((base_dir / it["path"]).resolve())
            module_items.extend(x for x in imp_items if x["kind"] == "module")
        elif k == "module":
            module_items.append(it)
        elif k == "activate":
            activations.append(it)
        else:
            top_stmts.append(it)

    if uvl_path is None:
        raise ValueError(f"Missing 'features' declaration in {hlpl_path}")
    if not ecore_paths:
        raise ValueError(f"Missing 'metamodel' declaration in {hlpl_path}")

    from models.ecore_utils import require_epackage

    domain_classes: dict[str, Any] = {}
    base_epkgs: list[Any] = []
    for ep in ecore_paths:
        pkg = require_epackage(reg.rs.get_resource(URI(str(ep))).contents[0])
        reg.register_package(pkg)
        base_epkgs.append(pkg)
        for cls in pkg.eClassifiers:
            if isinstance(cls, EClass):
                domain_classes[cls.name] = cls

    # Domain annotations (urn:hlpl:domain) of the base metamodel packages: presence invariants
    annotated_presence = read_domain_annotations(base_epkgs)

    # Pre-load module Ecore packages
    for mod_ast in module_items:
        for sb in mod_ast["items"]:
            if sb["kind"] == "import_classifiers":
                ep = (base_dir / sb["path"]).resolve()
                pkg = require_epackage(reg.rs.get_resource(URI(str(ep))).contents[0])
                reject_domain_annotations(pkg, f"module '{mod_ast['name']}'")
                reg.register_package(pkg)
                for cls in pkg.eClassifiers:
                    if isinstance(cls, EClass) and cls.name not in domain_classes:
                        domain_classes[cls.name] = cls

    # Carrier classes of `extend` statements only hold features of the extended class.
    carriers = {sb["carrier"] for mod_ast in module_items for sb in mod_ast["items"] if sb["kind"] == "extend"}

    # Features that modules add to existing classes (`extend C from Carrier.f, ...`), indexed by the
    # extended class name, in module order, with the declaring module. Alternative modules may add
    # same-named features (DATASET D12): a statement resolves `C.f` among them by the kind and type its
    # position requires, then by its own module (`_find_feat`).
    extension_features: dict[str, list[tuple[str, Any]]] = {}
    for mod_ast in module_items:
        for sb in mod_ast["items"]:
            if sb["kind"] == "extend" and sb["carrier"] in domain_classes:
                car_c = domain_classes[sb["carrier"]]
                for fn in sb["features"]:
                    sf = car_c.findEStructuralFeature(fn)
                    if sf is not None:
                        extension_features.setdefault(sb["target"], []).append((mod_ast["name"], sf))

    def extra_features(cls: Any) -> dict[str, list[Any]]:
        """Candidate extension features of `cls` and of its supertypes, by name (module order)."""
        out: dict[str, list[Any]] = {}
        for c in [cls, *cls.eAllSuperTypes()]:
            for _, sf in extension_features.get(c.name, []):
                if all(x is not sf for x in out.get(sf.name, [])):
                    out.setdefault(sf.name, []).append(sf)
        return out

    pool = reg.create("variability", "ExpressionPool", id=f"pool_{family_name}")
    fmodel, feat_map, fm_z3 = import_uvl_to_ecore(reg, uvl_path, pool)

    # Module activations under the feature model, to resolve same-named features statically (below).
    act_asts: dict[str, list[Any]] = {}
    for act in activations:
        act_asts.setdefault(act["module"], []).append(act["expr"])
    declaring_module = {id(sf): m for decls in extension_features.values() for m, sf in decls}
    # created on first use: families without same-named declarations make no solver call here, so the
    # Z3 state seen by the later analyses (and their locally minimal exports) is unchanged
    entail_solver: list[Any] = []
    entail_cache: dict[tuple[str | None, str], bool] = {}

    def _act_z3(module: str | None) -> Any:
        if module is None:  # top-level statements belong to the base module (always active)
            return z3.BoolVal(True)
        asts = act_asts.get(module, [])
        return z3.Or(*[ast_to_z3(a, {}) for a in asts]) if asts else z3.BoolVal(False)

    def _entails(stmt_module: str | None, decl_module: str) -> bool:
        """Under the feature model, the statement's module is active only where the declaring module is."""
        key = (stmt_module, decl_module)
        if key not in entail_cache:
            if not entail_solver:
                entail_solver.append(z3.Solver())
                entail_solver[0].add(fm_z3)
            entail_cache[key] = (
                entail_solver[0].check(_act_z3(stmt_module), z3.Not(_act_z3(decl_module))) == z3.unsat
            )
        return entail_cache[key]

    def _prefer(cands: list[Any], module: str | None) -> list[Any]:
        """Same-named extension features in the order a statement of `module` prefers them: the one its own
        module adds, then those whose declaring module is active wherever the statement's module is, then the
        others. Same-named declarations of mutually exclusive modules (DATASET D3, D12) are one feature in
        Lean, resolved per configuration (references are ids); a statement whose module entails one of them
        refers to it in every configuration where the statement is active, so resolving it here is exact."""
        if len(cands) < 2:
            return cands

        def rank(sf: Any) -> int:
            decl = declaring_module.get(id(sf))
            if decl is not None and decl == module:
                return 0
            return 1 if decl is not None and _entails(module, decl) else 2

        return sorted(cands, key=rank)  # stable: module order within a rank

    def _find_feat(cname: str, fname: str, want: Any = None, module: str | None = None) -> Any:
        """Feature `cname.fname`: declared (own or inherited), else added by `extend` to the class or a
        supertype. Among same-named extension features of different modules, the ones whose kind and type
        fit the statement (`want`) are preferred, then in the order of `_prefer`; derivation then sees the
        chosen declaration."""
        if cname not in domain_classes:
            raise ValueError(f"Unknown EClass '{cname}'")
        cls = domain_classes[cname]
        sf = cls.findEStructuralFeature(fname)
        if sf is not None:
            return sf
        cands = extra_features(cls).get(fname, [])
        if not cands:
            raise ValueError(f"Unknown EStructuralFeature '{cname}.{fname}'")
        fitting = [c for c in cands if want is None or want(c)] or cands
        return _prefer(fitting, module)[0]

    def _module_extra_features(module: str) -> Any:
        """`extra_features` with the candidates of each name in the order a grammar of `module` prefers."""
        return lambda cls: {n: _prefer(c, module) for n, c in extra_features(cls).items()}
    eb = ExpressionBuilder(reg, pool, feat_map)

    base_mod = reg.create("family", "LanguageModule", id="mod_base", name="Base")
    for pkg in base_epkgs:
        base_cls_list = [c for c in pkg.eClassifiers if isinstance(c, EClass)]
        if base_cls_list:
            cc = reg.create(
                "family",
                "ClassifierContribution",
                id=f"cc_base_{pkg.name}",
                targetNamespace=pkg.nsURI,
            )
            cc.classifiers.extend(base_cls_list)
            base_mod.abstractContributions.append(cc)

    VisKind = reg.cls("constraints", "VisibilityKind")
    for cls in list(domain_classes.values()):
        for ann in getattr(cls, "eAnnotations", []):
            if (
                ann.source == "urn:hlpl:intentions"
                and ann.details.get("visibility") == "internal"
            ):
                base_mod.intentions.append(
                    reg.create(
                        "constraints",
                        "VisibilityOverride",
                        id=f"vis_{cls.name}",
                        element=cls,
                        visibility=VisKind.INTERNAL,
                    )
                )
        for sf in cls.eStructuralFeatures:
            for ann in getattr(sf, "eAnnotations", []):
                if (
                    ann.source == "urn:hlpl:intentions"
                    and ann.details.get("visibility") == "internal"
                ):
                    base_mod.intentions.append(
                        reg.create(
                            "constraints",
                            "VisibilityOverride",
                            id=f"vis_{cls.name}_{sf.name}",
                            element=sf,
                            visibility=VisKind.INTERNAL,
                        )
                    )

    lfam = reg.create(
        "family",
        "LanguageFamily",
        id=f"fam_{family_name}",
        name=family_name,
        featureModel=fmodel,
        expressionPool=pool,
        baseModule=base_mod,
    )
    lfam.modules.append(base_mod)
    lfam.activations.append(
        reg.create(
            "family",
            "ModuleActivation",
            id="act_base",
            module=base_mod,
            condition=eb.const(True),
        )
    )

    LexDom = reg.cls("constraints", "LexicalDomain")
    ShapeKind = reg.cls("graphical", "ShapeKind")
    InSrc = reg.cls("graphical", "InputSourceKind")
    AttKind = reg.cls("integration", "AttachmentKind")
    ScopeKind = reg.cls("constraints", "ScopeKind")
    AddrMode = reg.cls("constraints", "AddressabilityMode")
    AppPol = reg.cls("family", "ApplicabilityPolicy")

    def _lex(s: str) -> Any:
        return getattr(LexDom, s.upper())

    def _add_unique(class_name: str, sf: Any, target_mod: Any) -> None:
        """Key ``sf`` (Ecore ``iD``): a ``UniqueNameConstraint`` with a global context in the module
        that contributes the attribute. A key already established in the base module or in
        ``target_mod`` is not emitted twice."""
        for m in {id(base_mod): base_mod, id(target_mod): target_mod}.values():
            for c in m.constraints:
                if c.eClass.name == "UniqueNameConstraint" and c.attribute is sf:
                    return
        sc_expr = reg.create(
            "constraints",
            "GlobalSelector",
            id=f"gsel_{class_name}_{sf.name}",
            kind=ScopeKind.GLOBAL,
        )
        target_mod.constraints.append(
            reg.create(
                "constraints",
                "UniqueNameConstraint",
                id=f"uniq_{class_name}_{sf.name}",
                attribute=sf,
                context=sc_expr,
            )
        )

    # Keys of the base metamodel (Ecore iD)
    for pkg in base_epkgs:
        for cls in pkg.eClassifiers:
            if isinstance(cls, EClass):
                for sf in cls.eStructuralFeatures:
                    if is_key_attribute(sf):
                        _add_unique(cls.name, sf, base_mod)

    for i, (cls, attrs) in enumerate(annotated_presence):
        base_mod.constraints.append(
            reg.create(
                "constraints",
                "PresenceConstraint",
                id=f"pres_{cls.name}_{i}",
                owner=cls,
                attributes=list(attrs),
            )
        )

    def _add_representation(target_mod: Any, el: Any, rid: str) -> None:
        """Required representation of ``el`` in ``target_mod``. `initialize C` implies the representation of
        C, so an explicit `represent C` in the same module (same activation) is the same intention:
        it is recorded once (the first declaration's identifier is kept). Declarations in different
        modules are all kept, so the effective guard is their disjunction."""
        for i in target_mod.intentions:
            if i.eClass.name == "RepresentationRequirement" and i.required and i.element is el:
                return
        target_mod.intentions.append(
            reg.create("constraints", "RepresentationRequirement", id=rid, element=el, required=True)
        )

    def _apply_constraint_or_intent(st: dict[str, Any], target_mod: Any, module: str | None = None) -> None:
        sk = st["kind"]
        if sk == "lexical":
            sf = _find_feat(st["class_name"], st["feature"], _want_attr, module)
            target_mod.constraints.append(
                reg.create(
                    "constraints",
                    "LexicalDomainConstraint",
                    id=f"lex_{st['class_name']}_{st['feature']}",
                    attribute=sf,
                    domain=_lex(st["domain"]),
                )
            )
        elif sk == "internal":
            el = (
                _find_feat(st["class_name"], st["feature"], None, module)
                if st["feature"]
                else domain_classes[st["class_name"]]
            )
            target_mod.intentions.append(
                reg.create(
                    "constraints",
                    "VisibilityOverride",
                    id=f"vis_{st['class_name']}_{st['feature'] or 'cls'}",
                    element=el,
                    visibility=VisKind.INTERNAL,
                )
            )
        elif sk == "represent":  # explicit representation intention for a class or one attribute
            el = (
                _find_feat(st["class_name"], st["feature"], _want_attr, module)
                if st["feature"]
                else domain_classes[st["class_name"]]
            )
            _add_representation(target_mod, el, f"rep_{st['class_name']}_{st['feature'] or 'cls'}")
        elif sk == "require_addressability":
            sf = _find_feat(st["class_name"], st["feature"], _want_cross_ref, module)
            mode = getattr(AddrMode, addressability_mode_literal(st["mode"]))
            sc_expr = reg.create(
                "constraints",
                "GlobalSelector",
                id=f"arsel_{st['class_name']}_{st['feature']}",
                kind=ScopeKind.GLOBAL,
            )
            target_mod.intentions.append(
                reg.create(
                    "constraints",
                    "AddressabilityRequirement",
                    id=f"addr_{st['class_name']}_{st['feature']}",
                    reference=sf,
                    intendedScope=sc_expr,
                    mode=mode,
                    requireSite=st["require_site"],
                )
            )
        elif sk == "require":
            c = domain_classes[st["class_name"]]
            target_mod.intentions.append(
                reg.create(
                    "constraints",
                    "ConstructionRequirement",
                    id=f"creq_{st['class_name']}",
                    domainClass=c,
                    mode=(
                        reg.cls("constraints", "ConstructionMode").AT_LEAST_ONE
                        if st["mode"] == "at_least_one"
                        else reg.cls("constraints", "ConstructionMode").EVERY_ENABLED
                    ),
                )
            )
            _add_representation(target_mod, c, f"rreq_{st['class_name']}")

    for st in top_stmts:
        _apply_constraint_or_intent(st, base_mod)

    # Containments that can hold an instance of a class, over the whole family (declared by a class of
    # the language or added by `extend`), deduplicated by identity (owner, name, target): the candidates
    # of an inferred attachment.
    family_containments: list[tuple[Any, Any]] = []
    for cls in domain_classes.values():
        if cls.name in carriers:
            continue
        for sf in cls.eStructuralFeatures:
            if isinstance(sf, EReference) and sf.containment:
                family_containments.append((cls, sf))
    for tname, adds in extension_features.items():
        if tname in domain_classes:
            for _, sf in adds:
                if isinstance(sf, EReference) and sf.containment:
                    family_containments.append((domain_classes[tname], sf))

    def _holders(cls: Any) -> list[tuple[Any, Any]]:
        out: list[tuple[Any, Any]] = []
        seen: set[tuple[str, str, str]] = set()
        for owner, sf in family_containments:
            key = (owner.name, sf.name, resolve_ecore(sf.eType).name)
            if _conforms(cls, sf.eType) and key not in seen:
                seen.add(key)
                out.append((owner, sf))
        return out

    all_mappings: dict[str, Any] = {}
    all_prods: dict[str, Any] = {}
    all_sites: dict[str, Any] = {}
    all_terminals: dict[str, Any] = {}
    mod_by_name: dict[str, Any] = {}
    # Productions and sites per module. Mutually exclusive modules may reuse a production name (and so its
    # site ids): a reference by name prefers the declaration of its own module, and derivation resolves it
    # per configuration to the active declaration with that name (composition.identity).
    mod_prods: dict[str, dict[str, Any]] = {}
    mod_sites: dict[str, dict[str, Any]] = {}
    # Productions named by an `attach` statement and sites bound by a `scope` statement, in any module (by
    # object identity: mutually exclusive modules may reuse names): they get no inferred attachment, resp.
    # implicit scope binding.
    explicit_attach: set[int] = set()
    explicitly_bound_sites: set[int] = set()

    all_refedges: dict[str, Any] = {}

    # Statements that refer to definitions of any module (productions, sites, terminals, node mappings)
    # are resolved in a second pass, and the tools of reference edges and the inferred attachments and
    # scopes in a third, so that the result does not depend on module order.
    dependent_kinds = {"attach", "scope", "replace_terminal", "refedge"}
    tool_kinds = {"connect", "disconnect"}
    last_pass = 3

    def _pass_of(kind: str) -> int:
        return 2 if kind in dependent_kinds else 3 if kind in tool_kinds else 1

    def _production(mname: str, pname: str) -> Any:
        pr = mod_prods.get(mname, {}).get(pname) or all_prods.get(pname)
        if pr is None:
            raise ValueError(f"Unknown production '{pname}' in module '{mname}'")
        return pr

    def _attachment(mname: str, pr: Any, owner: Any, cont: Any) -> Any:
        if cont is None:
            return reg.create("integration", "Attachment", id=f"att_{mname}_{pr.name}", entryProduction=pr,
                              kind=AttKind.TOP_LEVEL)  # fmt: skip
        return reg.create("integration", "Attachment", id=f"att_{mname}_{pr.name}", ownerType=owner,
                          containment=cont, entryProduction=pr, kind=AttKind.OWNER)  # fmt: skip

    def _scope_binding(mname: str, site: Any, nattr_sf: Any) -> Any:
        sc_expr = reg.create("constraints", "GlobalSelector", id=f"sc_{mname}_{site.id}", kind=ScopeKind.GLOBAL)
        return reg.create("integration", "ScopeBinding", id=f"sb_{mname}_{site.id}", site=site,
                          scopeExpr=sc_expr, namingAttribute=nattr_sf)  # fmt: skip

    def _infer_integration(mname: str, ifrag: Any) -> None:
        """Inferred attachments of the module's entry productions and implicit scope bindings of its sites."""
        prods = list(mod_prods.get(mname, {}).values())
        called: set[int] = set()
        for pr in prods:
            calls: list[Any] = []
            _collect_calls(pr.body, calls)
            called |= {id(c.target) for c in calls if c.target is not pr}
        for pr in prods:
            if id(pr) in called or id(pr) in explicit_attach:
                continue
            holders = _holders(pr.semanticType)
            if len(holders) > 1:
                names = ", ".join(f"{o.name}.{sf.name}" for o, sf in holders)
                raise ValueError(
                    f"{hlpl_path}: ambiguous attachment of production '{pr.name}' in module '{mname}': "
                    f"containments {names} can hold '{pr.semanticType.name}'; write `attach {pr.name} to "
                    f"<Owner>.<containment>` or `attach {pr.name} at top level`"
                )
            owner, cont = holders[0] if holders else (None, None)
            ifrag.attachments.append(_attachment(mname, pr, owner, cont))
        for site in mod_sites.get(mname, {}).values():
            if id(site) in explicitly_bound_sites:
                continue
            nattr = resolve_ecore(site.targetType).findEStructuralFeature("name")
            if isinstance(nattr, EAttribute):
                ifrag.scopes.append(_scope_binding(mname, site, nattr))

    grammar_asts = parse_langium_grammars(
        [(base_dir / sb["path"]).resolve() for mod_ast in module_items for sb in mod_ast["items"]
         if sb["kind"] == "grammar"]
    )
    module_objs: dict[str, tuple[Any, Any, Any]] = {}
    for pass_no in range(1, last_pass + 1):
        for mod_ast in module_items:
            mname = mod_ast["name"]
            if pass_no == 1:
                if mname in mod_by_name:
                    raise ValueError(f"Duplicate module '{mname}' in {hlpl_path}")
                mod = reg.create("family", "LanguageModule", id=f"mod_{mname}", name=mname)
                lfam.modules.append(mod)
                mod_by_name[mname] = mod
                gfrag = reg.create(
                    "graphical", "GraphicalFragment", id=f"gf_{mname}", name=mname
                )
                ifrag = reg.create(
                    "integration", "IntegrationFragment", id=f"if_{mname}", name=mname
                )
                module_objs[mname] = (mod, gfrag, ifrag)
            else:
                mod, gfrag, ifrag = module_objs[mname]
            if pass_no == last_pass:
                _infer_integration(mname, ifrag)

            for sb in mod_ast["items"]:
                sk = sb["kind"]
                if _pass_of(sk) != pass_no:
                    continue
                if sk == "import_classifiers":
                    ep = (base_dir / sb["path"]).resolve()
                    pkg = require_epackage(reg.rs.get_resource(URI(str(ep))).contents[0])
                    cc = reg.create(
                        "family",
                        "ClassifierContribution",
                        id=f"cc_{mname}_{pkg.name}",
                        targetNamespace=pkg.nsURI,
                    )
                    # a class used as the carrier of an `extend` statement only holds features
                    # of the extended class; it is not a domain class of the language
                    mod_carriers = {i["carrier"] for i in mod_ast["items"] if i["kind"] == "extend"}
                    for cn in sb["classifiers"]:
                        clf = pkg.getEClassifier(cn)
                        if isinstance(clf, EClass) and cn not in mod_carriers:
                            cc.classifiers.append(clf)
                            for sf in clf.eStructuralFeatures:  # keys of the module's classes
                                if is_key_attribute(sf):
                                    _add_unique(clf.name, sf, mod)
                    mod.abstractContributions.append(cc)
                elif sk == "extend":
                    tgt_c = domain_classes[sb["target"]]
                    car_c = domain_classes[sb["carrier"]]
                    ec = reg.create(
                        "family",
                        "ExtendClass",
                        id=f"ext_{mname}_{tgt_c.name}",
                        target=tgt_c,
                        sourceCarrier=car_c,
                    )
                    for fn in sb["features"]:
                        sf = car_c.findEStructuralFeature(fn)
                        ec.features.append(sf)
                        if is_key_attribute(sf):  # a key added by the extension
                            _add_unique(tgt_c.name, sf, mod)
                    mod.abstractContributions.append(ec)
                elif sk == "node":
                    nid, dcls = sb["id"], sb["domain_class"]
                    props = dict(sb["props"])
                    shape = getattr(ShapeKind, props.get("shape", "rounded").upper())
                    nm = reg.create(
                        "graphical",
                        "NodeMapping",
                        id=nid,
                        domainClass=domain_classes[dcls],
                        containment=_find_feat(sb["owner"], sb["containment"],
                                               _want_containment_of(domain_classes[dcls]), mname),
                        style=shape,
                        isEndpointEligible=bool(props.get("endpoint", False)),
                    )
                    # every `label` statement adds a label (a dict of properties kept only the last one)
                    for lbl_name in [v for k, v in sb["props"] if k == "label"]:
                        lbl_sf = _find_feat(dcls, lbl_name, _want_attr, mname)
                        nm.labels.append(
                            reg.create(
                                "graphical",
                                "LabelMapping",
                                id=f"lbl_{nid}_{lbl_sf.name}",
                                attribute=lbl_sf,
                            )
                        )
                    gfrag.mappings.append(nm)
                    all_mappings[nid] = nm
                elif sk == "edge":
                    eid, dcls = sb["id"], sb["domain_class"]
                    props = dict(sb["props"])
                    em = reg.create(
                        "graphical",
                        "EdgeMapping",
                        id=eid,
                        domainClass=domain_classes[dcls],
                        containment=_find_feat(sb["owner"], sb["containment"],
                                               _want_containment_of(domain_classes[dcls]), mname),
                        style=ShapeKind.DIRECTED_EDGE,
                        sourceFeature=_find_feat(dcls, props["source"], _want_cross_ref, mname),
                        targetFeature=_find_feat(dcls, props["target"], _want_cross_ref, mname),
                    )
                    # every `label` statement adds a label (a dict of properties kept only the last one)
                    for lbl_name in [v for k, v in sb["props"] if k == "label"]:
                        lbl_sf = _find_feat(dcls, lbl_name, _want_attr, mname)
                        em.labels.append(
                            reg.create(
                                "graphical",
                                "LabelMapping",
                                id=f"lbl_{eid}_{lbl_sf.name}",
                                attribute=lbl_sf,
                            )
                        )
                    gfrag.mappings.append(em)
                    all_mappings[eid] = em
                elif sk == "refedge":
                    # Name resolution and typing only; whether the reference is non-containment, the node
                    # mappings are active, and their classes conform is well-formedness (both analyzers).
                    rid = sb["id"]
                    ends: dict[str, Any] = {}
                    for role in ("source", "target"):
                        nm_ = all_mappings.get(sb[role])
                        if nm_ is None or nm_.eClass.name != "NodeMapping":
                            raise ValueError(f"refedge '{rid}': {role} '{sb[role]}' is not a node mapping")
                        ends[role] = nm_
                    tgt_dc = ends["target"].domainClass
                    ref_sf = _find_feat(sb["owner"], sb["reference"],
                                        lambda f: _want_cross_ref(f) and _conforms(tgt_dc, f.eType), mname)
                    if not isinstance(ref_sf, EReference):
                        raise ValueError(f"refedge '{rid}': '{sb['owner']}.{sb['reference']}' is not a reference")
                    rem = reg.create(
                        "graphical",
                        "ReferenceEdgeMapping",
                        id=rid,
                        domainClass=domain_classes[sb["owner"]],
                        style=ShapeKind.DIRECTED_EDGE,
                        reference=ref_sf,
                        sourceNode=ends["source"],
                        targetNode=ends["target"],
                    )
                    if sb["label"] is not None:
                        lbl_sf = _find_feat(resolve_ecore(ref_sf.eType).name, sb["label"], _want_attr, mname)
                        rem.labels.append(
                            reg.create("graphical", "LabelMapping", id=f"lbl_{rid}_{lbl_sf.name}", attribute=lbl_sf)
                        )
                    gfrag.mappings.append(rem)
                    all_refedges[rid] = rem
                elif sk in ("connect", "disconnect"):
                    rem = all_refedges.get(sb["mapping_id"])
                    if rem is None:
                        raise ValueError(f"{sk} '{sb['mapping_id']}' does not name a refedge")
                    tid = f"{sk}_{sb['mapping_id']}"
                    gfrag.tools.append(
                        reg.create("graphical", "ConnectReference", id=tid, mapping=rem)
                        if sk == "connect"
                        else reg.create("graphical", "DisconnectReference", id=tid, mapping=rem)
                    )
                elif sk == "create":
                    mp = all_mappings[sb["mapping_id"]]
                    tool = (
                        reg.create(
                            "graphical",
                            "CreateEdge",
                            id=f"create_{sb['mapping_id']}",
                            mapping=mp,
                        )
                        if mp.eClass.name == "EdgeMapping"
                        else reg.create(
                            "graphical",
                            "CreateNode",
                            id=f"create_{sb['mapping_id']}",
                            mapping=mp,
                        )
                    )
                    for ini in sb["inits"]:
                        want = _want_cross_ref if ini["kind"] == "endpoint" else _want_attr
                        sf = _find_feat(mp.domainClass.name, ini["feature"], want, mname)
                        if ini["kind"] == "input":
                            ib = reg.create(
                                "graphical",
                                "InputBinding",
                                id=f"in_{sb['mapping_id']}_{sf.name}",
                                domain=_lex(ini["domain"]),
                            )
                            tool.initializations.append(
                                reg.create(
                                    "graphical",
                                    "InitializationBinding",
                                    id=f"init_{sb['mapping_id']}_{sf.name}",
                                    feature=sf,
                                    sourceKind=InSrc.INPUT,
                                    inputBinding=ib,
                                )
                            )
                        elif ini["kind"] == "endpoint":
                            sk_enum = (
                                InSrc.ENDPOINT_SOURCE
                                if ini["dir"] == "source"
                                else InSrc.ENDPOINT_TARGET
                            )
                            tool.initializations.append(
                                reg.create(
                                    "graphical",
                                    "InitializationBinding",
                                    id=f"init_{sb['mapping_id']}_{sf.name}",
                                    feature=sf,
                                    sourceKind=sk_enum,
                                )
                            )
                        elif ini["kind"] == "const":
                            tool.initializations.append(
                                reg.create(
                                    "graphical",
                                    "InitializationBinding",
                                    id=f"init_{sb['mapping_id']}_{sf.name}",
                                    feature=sf,
                                    sourceKind=InSrc.CONSTANT,
                                    constantValue=ini["value"],
                                )
                            )
                    gfrag.tools.append(tool)
                elif sk == "edit":
                    mp = all_mappings[sb["mapping_id"]]
                    sf = _find_feat(mp.domainClass.name, sb["feature"], _want_attr, mname)
                    ib = reg.create(
                        "graphical",
                        "InputBinding",
                        id=f"edit_in_{sb['mapping_id']}_{sf.name}",
                        domain=_lex(sb["domain"]),
                    )
                    gfrag.tools.append(
                        reg.create(
                            "graphical",
                            "EditAttribute",
                            id=f"edit_{sb['mapping_id']}_{sf.name}",
                            mapping=mp,
                            attribute=sf,
                            inputBinding=ib,
                        )
                    )
                elif sk == "delete":
                    gfrag.tools.append(
                        reg.create(
                            "graphical",
                            "DeleteTool",
                            id=f"del_{sb['mapping_id']}",
                            mapping=all_mappings[sb["mapping_id"]],
                        )
                    )
                elif sk == "grammar":
                    gp = (base_dir / sb["path"]).resolve()
                    tfrag, pmap, smap = import_langium_fragment(
                        reg, gp, domain_classes, f"tf_{mname}_{gp.stem}", _module_extra_features(mname),
                        grammar_asts[gp],
                    )
                    mod.textualFragments.append(tfrag)
                    all_prods.update(pmap)
                    all_sites.update(smap)
                    mod_prods.setdefault(mname, {}).update(pmap)
                    mod_sites.setdefault(mname, {}).update(smap)
                    for td in tfrag.terminals:
                        all_terminals[td.name] = td
                elif sk == "attach":
                    pr = _production(mname, sb["prod"])
                    explicit_attach.add(id(pr))
                    if sb["owner"] is None:
                        att = _attachment(mname, pr, None, None)
                    else:
                        cont = _find_feat(sb["owner"], sb["containment"], _want_containment_of(pr.semanticType), mname)
                        att = _attachment(mname, pr, domain_classes[sb["owner"]], cont)
                    ifrag.attachments.append(att)
                elif sk == "scope":
                    nattr_sf = _find_feat(sb["target_class"], sb["naming_attr"], _want_attr, mname)
                    for rn in sb["refs"]:
                        prefix = f"{sb['prod']}.{rn}#"
                        own = [s for s in mod_sites.get(mname, {}).values() if s.id.startswith(prefix)]
                        sites = own or [s for s in all_sites.values() if s.id.startswith(prefix)]
                        if not sites:
                            raise ValueError(f"scope '{sb['prod']}.{rn}' in module '{mname}' names no reference site")
                        for site in sites:
                            explicitly_bound_sites.add(id(site))
                            ifrag.scopes.append(_scope_binding(mname, site, nattr_sf))
                elif sk == "restrict_attr":
                    sf = _find_feat(sb["class_name"], sb["feature"], _want_attr, mname)
                    mod.refinements.append(
                        reg.create(
                            "family",
                            "RestrictLexicalDomain",
                            id=f"ref_lex_{mname}_{sf.name}",
                            policy=AppPol.WHEN_TARGET_PRESENT,
                            target=sf,
                            domain=_lex(sb["domain"]),
                        )
                    )
                elif sk == "replace_terminal":
                    for site in [
                        s
                        for s in all_sites.values()
                        if s.id.startswith(f"{sb['prod']}.{sb['feature']}#")
                    ]:
                        mod.refinements.append(
                            reg.create(
                                "family",
                                "SetReferenceTerminal",
                                id=f"ref_site_{mname}_{site.id}",
                                policy=AppPol.REQUIRE_TARGET,
                                target=site,
                                terminal=all_terminals[sb["terminal"]],
                            )
                        )
                else:
                    _apply_constraint_or_intent(sb, mod, mname)

            if pass_no == last_pass:
                if gfrag.mappings or gfrag.tools:
                    mod.graphicalFragments.append(gfrag)
                if ifrag.attachments or ifrag.scopes or ifrag.presentations:
                    mod.integrationFragments.append(ifrag)

    for act in activations:
        mname = act["module"]
        if mname not in mod_by_name:
            raise ValueError(f"Activation references unknown module '{mname}'")
        lfam.activations.append(
            reg.create(
                "family",
                "ModuleActivation",
                id=f"act_{mname}",
                module=mod_by_name[mname],
                condition=eb.from_ast(act["expr"]),
            )
        )

    return (
        reg,
        lfam,
        {"fm_z3": fm_z3, "domain_classes": domain_classes, "feature_map": feat_map},
    )


def _collect_calls(expr: Any, out: list[Any]) -> None:
    """Rule calls of a production body (the calls that make a production non-entry)."""
    if expr is None:
        return
    cn = expr.eClass.name
    if cn == "RuleCall":
        out.append(expr)
    elif cn == "Sequence":
        for el in expr.elements:
            _collect_calls(el, out)
    elif cn == "Alternative":
        for op in expr.options:
            _collect_calls(op, out)
