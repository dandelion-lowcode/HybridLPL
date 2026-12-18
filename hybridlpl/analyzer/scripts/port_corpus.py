"""Port the 28 published language product lines to the HLPL specification format (corpus phase 1).

Phase 1 covers abstract syntax, feature models, domain annotations, and modules only (no notations,
no intentions). Inputs are the copies of the upstream
sources under ``datasets/<dataset>/upstream/``; outputs are ``datasets/<dataset>/<family>/port/``
(``family.hlpl``, ``family.uvl``, ``base.ecore``, ``ext_<module>.ecore``, ``PROVENANCE.md``) and
``datasets/PORT.md``.

Run: ``uv run python -m scripts.port_corpus`` (from ``hybridlpl/analyzer``). The output is deterministic.
"""

from __future__ import annotations

import argparse
import re
import shutil
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath
from typing import Union

from models.paths import DATASETS, SOURCE_DIRS, published_dir, upstream_dir


XSI = "http://www.w3.org/2001/XMLSchema-instance"
XMI = "http://www.omg.org/XMI"
ECORE = "http://www.eclipse.org/emf/2002/Ecore"
XT = f"{{{XSI}}}type"
ECORE_ANN = "http://www.eclipse.org/emf/2002/Ecore"
NAME_LIKE = {"name", "id", "identifier"}
SKIP_DIRS = {"products", "bin", ".featureide", "configs", "bindings", "eval-setup"}

ET.register_namespace("xmi", XMI)
ET.register_namespace("xsi", XSI)
ET.register_namespace("ecore", ECORE)


# ----------------------------------------------------------------------------------------------
# Sources and families
# ----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Source:
    key: str
    label: str
    paper: str
    url: str
    license: str
    license_files: tuple[str, ...]


SOURCES: dict[str, Source] = {
    "capone-cs": Source(
        "capone-cs",
        "Capone-CS",
        "A. Garmendía, E. Guerra, J. de Lara. Product Lines of Graphical Modelling Languages. "
        "MODELS 2024, pp. 69-79, https://doi.org/10.1145/3640310.3674082",
        "https://github.com/antoniogarmendia/capone-graphical-pl (folder capone-examples/)",
        "EPL-2.0",
        ("capone-graphical-pl/LICENSE",),
    ),
    "capone-pl": Source(
        "capone-pl",
        "Capone-pl",
        "J. de Lara, E. Guerra, P. Bottoni. Modular language product lines: concept, tool and analysis. "
        "Software and Systems Modeling 24:981-1010, 2025, https://doi.org/10.1007/s10270-024-01179-9",
        "example projects of the Capone tool distributed with the paper (zip archives Automata, GPL, "
        "Networking, PetriNets, StateMachines; exact download URL not recorded in the local inventory)",
        "no license file; used with permission (stated 2026-12-09)",
        (),
    ),
    "merlin-tse": Source(
        "merlin-tse",
        "MERLIN (TSE)",
        "E. Guerra, J. de Lara, M. Chechik, R. Salay. Property Satisfiability Analysis for Product Lines "
        "of Modelling Languages. IEEE TSE 48(2):397-416, 2022",
        "http://miso.es/tools/merlin/evaluation_tse (evaluation package of the paper)",
        "no license file; used with permission (stated 2026-12-09)",
        (),
    ),
    "merlin-examples": Source(
        "merlin-examples",
        "MERLIN (examples)",
        "E. Guerra, J. de Lara, M. Chechik, R. Salay. Property Satisfiability Analysis for Product Lines "
        "of Modelling Languages. IEEE TSE 48(2):397-416, 2022 (tool examples)",
        "http://miso.es/tools/merlin (example projects of the MERLIN tool)",
        "no license file; used with permission (stated 2026-12-09)",
        (),
    ),
    "merlin-a": Source(
        "merlin-a",
        "Merlin-A",
        "J. de Lara, E. Guerra. Adaptive Modelling Languages: Abstract Syntax and Model Migration",
        "https://github.com/jdelara/merlin-a (example projects)",
        "MIT (per the repository; the license file is not part of the downloaded example archives)",
        (),
    ),
}


@dataclass(frozen=True)
class FamilySpec:
    label: str
    source: str
    rel: str
    kind: str  # "modular" (Capone) or "150" (MERLIN / Merlin-A)

    @property
    def family_id(self) -> str:
        prefix = {
            "capone-cs": "CaponeCS",
            "capone-pl": "CaponePL",
            "merlin-tse": "MerlinTSE",
            "merlin-examples": "MerlinEx",
            "merlin-a": "MerlinA",
        }[self.source]
        return f"{prefix}_{self.label}"


FAMILIES: tuple[FamilySpec, ...] = (
    FamilySpec("StateMachines", "capone-cs", "capone-graphical-pl/capone-examples/StateMachines.pl.visualization", "modular"),
    FamilySpec("PetriNets", "capone-cs", "capone-graphical-pl/capone-examples/PetriNets.pl.visualization", "modular"),
    FamilySpec("Networking", "capone-cs", "capone-graphical-pl/capone-examples/networking.visualization", "modular"),
    FamilySpec("Factories", "capone-cs", "capone-graphical-pl/capone-examples/factories.pl.visualization", "modular"),
    FamilySpec("Automata", "capone-pl", "capone-pl/x_Automata/AutomataLPL", "modular"),
    FamilySpec("GPL", "capone-pl", "capone-pl/x_GPL/GPL", "modular"),
    FamilySpec("Networking", "capone-pl", "capone-pl/x_Networking/Networking", "modular"),
    FamilySpec("PetriNets", "capone-pl", "capone-pl/x_PetriNets/PetriNets", "modular"),
    FamilySpec("StateMachines", "capone-pl", "capone-pl/x_StateMachines/StateMachines", "modular"),
    FamilySpec("Automata", "merlin-tse", "merlin-tse/Automata", "150"),
    FamilySpec("DDBBSchema", "merlin-tse", "merlin-tse/DDBBSchema", "150"),
    FamilySpec("GPL", "merlin-tse", "merlin-tse/GPL", "150"),
    FamilySpec("GraphAlgorithms", "merlin-tse", "merlin-tse/GraphAlgorithms", "150"),
    FamilySpec("ProcessModelling", "merlin-tse", "merlin-tse/ProcessModelling", "150"),
    FamilySpec("RoleBasedModelling", "merlin-tse", "merlin-tse/RoleBasedModelling", "150"),
    FamilySpec("StateMachines", "merlin-tse", "merlin-tse/StateMachines", "150"),
    FamilySpec("RunningExample", "merlin-tse", "merlin-tse/TSE_runningExample", "150"),
    FamilySpec("ComponentLang", "merlin-examples", "merlin-examples/x_ComponentLang", "150"),
    FamilySpec("ECommerce", "merlin-examples", "merlin-examples/x_ECommerce", "150"),
    FamilySpec("Graph", "merlin-examples", "merlin-examples/x_graph", "150"),
    FamilySpec("PetriNets", "merlin-examples", "merlin-examples/x_PetriNets", "150"),
    FamilySpec("PetriNetsSimple", "merlin-examples", "merlin-examples/x_PetriNetsSimple", "150"),
    FamilySpec("ClassDiagrams", "merlin-a", "merlin-a/x_adaptive_class_diagrams", "150"),
    FamilySpec("Metamodelling", "merlin-a", "merlin-a/x_adaptive_mlm", "150"),
    FamilySpec("PetriNets", "merlin-a", "merlin-a/x_adaptive_petri_nets", "150"),
    FamilySpec("ProcessModelling", "merlin-a", "merlin-a/x_adaptive_process_modelling", "150"),
    FamilySpec("Relational", "merlin-a", "merlin-a/x_adaptive_relational", "150"),
    FamilySpec("StateMachines", "merlin-a", "merlin-a/x_adaptive_state_machines", "150"),
)


def family_dir(spec: FamilySpec) -> Path:
    return published_dir(spec.source, spec.label) / "port"


def find_files(d: Path, suffix: str) -> list[Path]:
    out: list[Path] = []
    for p in sorted(d.rglob(f"*{suffix}")):
        rel = p.relative_to(d).parts
        if any(part in SKIP_DIRS for part in rel[:-1]):
            continue
        if p.name.endswith("_effective.ecore"):
            continue
        out.append(p)
    return out


def is_feature_model(p: Path) -> bool:
    try:
        return ET.parse(p).getroot().find("struct") is not None
    except ET.ParseError:
        return False


def source_files(d: Path) -> list[Path]:
    """Source files a family needs: Ecore metamodels, the FeatureIDE model, and Capone modules."""
    files = find_files(d, ".ecore") + find_files(d, ".capone")
    files += [x for x in find_files(d, ".xml") if is_feature_model(x)]
    return sorted(files)


# ----------------------------------------------------------------------------------------------
# Boolean expressions (feature-model constraints and presence conditions)
# ----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Var:
    name: str


@dataclass(frozen=True)
class Const:
    value: bool


@dataclass(frozen=True)
class Not:
    op: Expr


@dataclass(frozen=True)
class Nary:
    kind: str  # "and" | "or"
    ops: tuple[Expr, ...]


@dataclass(frozen=True)
class Bin:
    kind: str  # "imp" | "eq"
    left: Expr
    right: Expr


Expr = Union[Var, Const, Not, Nary, Bin]

_PREC = {"eq": 1, "imp": 2, "or": 3, "and": 4}
_SYM = {"eq": "<=>", "imp": "=>", "or": "|", "and": "&"}


def show(e: Expr, parent: int = 0) -> str:
    """Render in HLPL/UVL syntax (``!``, ``&``, ``|``, ``=>``, ``<=>``), parenthesizing by precedence
    (binary operators are parenthesized when nested in another binary operator of equal precedence)."""
    if isinstance(e, Var):
        return e.name
    if isinstance(e, Const):
        return "true" if e.value else "false"
    if isinstance(e, Not):
        return "!" + show(e.op, 5)
    if isinstance(e, Nary):
        p = _PREC[e.kind]
        s = f" {_SYM[e.kind]} ".join(show(o, p + 1) for o in e.ops)
    else:
        p = _PREC[e.kind]
        s = f"{show(e.left, p + 1)} {_SYM[e.kind]} {show(e.right, p + 1)}"
    return f"({s})" if p < parent else s


def expr_vars(e: Expr) -> set[str]:
    if isinstance(e, Var):
        return {e.name}
    if isinstance(e, Const):
        return set()
    if isinstance(e, Not):
        return expr_vars(e.op)
    if isinstance(e, Nary):
        return set().union(*(expr_vars(o) for o in e.ops))
    return expr_vars(e.left) | expr_vars(e.right)


def eval3(e: Expr, fixed: dict[str, bool]) -> bool | None:
    """Three-valued evaluation under a partial assignment (None = undetermined)."""
    if isinstance(e, Var):
        return fixed.get(e.name)
    if isinstance(e, Const):
        return e.value
    if isinstance(e, Not):
        v = eval3(e.op, fixed)
        return None if v is None else not v
    if isinstance(e, Nary):
        vals = [eval3(o, fixed) for o in e.ops]
        if e.kind == "and":
            return False if False in vals else (None if None in vals else True)
        return True if True in vals else (None if None in vals else False)
    a, b = eval3(e.left, fixed), eval3(e.right, fixed)
    if e.kind == "imp":
        if a is False or b is True:
            return True
        return False if (a is True and b is False) else None
    return None if (a is None or b is None) else a == b


def xml_expr(el: ET.Element) -> Expr:
    """FeatureIDE constraint element -> expression."""
    t = el.tag
    if t == "var":
        return Var((el.text or "").strip())
    if t == "not":
        return Not(xml_expr(el[0]))
    if t in ("conj", "disj"):
        return Nary("and" if t == "conj" else "or", tuple(xml_expr(x) for x in el))
    if t in ("imp", "eq"):
        return Bin(t, xml_expr(el[0]), xml_expr(el[1]))
    raise ValueError(f"Unsupported FeatureIDE constraint element <{t}>")


_TOKEN = re.compile(r"\s*(\(|\)|[A-Za-z_][A-Za-z0-9_]*)")


class ConditionError(ValueError):
    pass


def parse_condition(text: str) -> Expr:
    """MERLIN presence condition (``and``/``or``/``not``/``implies``/``true``/``false``; precedence
    not > and > or > implies, as in OCL) -> expression. Other constructs raise ConditionError."""
    toks: list[str] = []
    pos = 0
    while pos < len(text):
        if text[pos:].strip() == "":
            break
        m = _TOKEN.match(text, pos)
        if not m:
            raise ConditionError(f"cannot tokenize {text!r} at {pos}")
        toks.append(m.group(1))
        pos = m.end()
    i = 0

    def peek() -> str | None:
        return toks[i] if i < len(toks) else None

    def take() -> str:
        nonlocal i
        t = toks[i]
        i += 1
        return t

    def implies() -> Expr:
        left = or_()
        while peek() == "implies":
            take()
            left = Bin("imp", left, or_())
        return left

    def or_() -> Expr:
        ops = [and_()]
        while peek() == "or":
            take()
            ops.append(and_())
        return ops[0] if len(ops) == 1 else Nary("or", tuple(ops))

    def and_() -> Expr:
        ops = [not_()]
        while peek() == "and":
            take()
            ops.append(not_())
        return ops[0] if len(ops) == 1 else Nary("and", tuple(ops))

    def not_() -> Expr:
        if peek() == "not":
            take()
            return Not(not_())
        return atom()

    def atom() -> Expr:
        t = peek()
        if t is None:
            raise ConditionError(f"unexpected end of {text!r}")
        take()
        if t == "(":
            e = implies()
            if peek() != ")":
                raise ConditionError(f"missing ')' in {text!r}")
            take()
            return e
        if t in ("true", "false"):
            return Const(t == "true")
        if t in ("xor", "and", "or", "implies", ")"):
            raise ConditionError(f"unsupported or misplaced token {t!r} in {text!r}")
        return Var(t)

    e = implies()
    if i != len(toks):
        raise ConditionError(f"trailing tokens in {text!r}")
    return e


# ----------------------------------------------------------------------------------------------
# Feature models: FeatureIDE XML -> UVL, and exact configuration counting
# ----------------------------------------------------------------------------------------------


@dataclass
class FNode:
    name: str
    group: str  # "and" | "or" | "alt" (a leaf <feature> is an "and" node without children)
    mandatory: bool
    abstract: bool
    children: list[FNode] = field(default_factory=lambda: [])


@dataclass
class FeatureModel:
    root: FNode
    constraints: list[Expr]
    notes: list[str]

    def nodes(self) -> list[FNode]:
        out: list[FNode] = []

        def walk(n: FNode) -> None:
            out.append(n)
            for c in n.children:
                walk(c)

        walk(self.root)
        return out

    def names(self) -> list[str]:
        return [n.name for n in self.nodes()]


def read_feature_model(path: Path) -> FeatureModel:
    r = ET.parse(path).getroot()
    struct = r.find("struct")
    if struct is None:
        raise ValueError(f"No <struct> in {path}")
    notes: list[str] = []

    def node(e: ET.Element, parent_group: str | None) -> FNode:
        name = e.get("name") or ""
        mandatory = e.get("mandatory") == "true"
        if parent_group in ("or", "alt") and mandatory:
            notes.append(f"`mandatory` flag of '{name}' inside an {parent_group} group is ignored (FeatureIDE semantics)")
            mandatory = False
        group = {"feature": "and"}.get(e.tag, e.tag)
        n = FNode(name, group, mandatory, e.get("abstract") == "true")
        n.children = [node(c, group) for c in e if c.tag in ("and", "or", "alt", "feature")]
        return n

    tops = [c for c in struct if c.tag in ("and", "or", "alt", "feature")]
    if len(tops) != 1:
        raise ValueError(f"Expected one root feature in {path}")
    root = node(tops[0], None)
    cons_el = r.find("constraints")
    rules = [] if cons_el is None else [xml_expr(x[0]) for x in cons_el.findall("rule")]
    return FeatureModel(root, rules, notes)


_UVL_ID = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def to_uvl(fm: FeatureModel, header: str) -> str:
    for n in fm.names():
        if not _UVL_ID.fullmatch(n):
            raise ValueError(f"Feature name {n!r} is not an identifier")
    lines = [f"// {header}", "features"]

    def walk(n: FNode, depth: int) -> None:
        ind = "    " * depth
        lines.append(f"{ind}{n.name}")
        if not n.children:
            return
        if n.group in ("or", "alt"):
            lines.append(f"{ind}    {'or' if n.group == 'or' else 'alternative'}")
            for c in n.children:
                walk(c, depth + 2)
            return
        groups: list[tuple[str, list[FNode]]] = []
        for c in n.children:
            kind = "mandatory" if c.mandatory else "optional"
            for g in groups:
                if g[0] == kind:
                    g[1].append(c)
                    break
            else:
                groups.append((kind, [c]))
        for kind, kids in groups:
            lines.append(f"{ind}    {kind}")
            for c in kids:
                walk(c, depth + 2)

    walk(fm.root, 1)
    if fm.constraints:
        lines.append("")
        lines.append("constraints")
        for c in fm.constraints:
            lines.append(f"    {show(c)}")
    return "\n".join(lines) + "\n"


def count_configurations(fm: FeatureModel, extra: list[Expr] | None = None) -> int:
    """Exact number of valid configurations (root selected; and/or/alt groups; cross-tree
    constraints; optional extra constraints). Enumerates the assignments of the constraint
    variables (pruned three-valued) and counts the completions of the tree by dynamic programming."""
    cons = list(fm.constraints) + list(extra or [])
    order = {n: i for i, n in enumerate(fm.names())}
    used: set[str] = set().union(*(expr_vars(c) for c in cons)) if cons else set()
    unknown = used - set(order)
    if unknown:
        raise ValueError(f"Constraint refers to undeclared features: {sorted(unknown)}")
    cvars = sorted(used, key=lambda v: order[v])
    fixed: dict[str, bool] = {}

    def sel(n: FNode) -> int:
        if fixed.get(n.name) is False:
            return 0
        if n.group == "and":
            r = 1
            for c in n.children:
                r *= sel(c) if c.mandatory else sel(c) + unsel(c)
                if r == 0:
                    return 0
            return r
        ss = [sel(c) for c in n.children]
        us = [unsel(c) for c in n.children]
        if n.group == "alt":
            total = 0
            for i, s in enumerate(ss):
                p = s
                for j, u in enumerate(us):
                    if j != i:
                        p *= u
                total += p
            return total
        both = 1
        none = 1
        for s, u in zip(ss, us):
            both *= s + u
            none *= u
        return both - none

    def unsel(n: FNode) -> int:
        if fixed.get(n.name) is True:
            return 0
        for c in n.children:
            if unsel(c) == 0:
                return 0
        return 1

    def dfs(i: int) -> int:
        states = [eval3(c, fixed) for c in cons]
        if False in states:
            return 0
        base = sel(fm.root)
        if base == 0 or all(s is True for s in states):
            return base
        v = cvars[i]
        total = 0
        for b in (False, True):
            fixed[v] = b
            total += dfs(i + 1)
            del fixed[v]
        return total

    return dfs(0)


def fm_implies(fm: FeatureModel, a: Expr, b: Expr) -> bool:
    """Whether every valid configuration satisfying ``a`` satisfies ``b``."""
    return count_configurations(fm, [a, Not(b)]) == 0


# ----------------------------------------------------------------------------------------------
# Ecore model of a family (intermediate representation)
# ----------------------------------------------------------------------------------------------


@dataclass
class EFeat:
    el: ET.Element  # source element (attributes copied except eOpposite; eType rewritten)
    name: str
    is_ref: bool
    type_local: str | None  # classifier name in the family, or None for external (Ecore) types
    type_external: str | None
    cond: Expr | None = None
    cond_text: str | None = None

    @property
    def lower(self) -> int:
        return int(self.el.get("lowerBound", "0"))

    @property
    def upper(self) -> int:
        return int(self.el.get("upperBound", "1"))

    @property
    def containment(self) -> bool:
        return self.el.get("containment") == "true"

    def signature(self) -> tuple[object, ...]:
        return (self.is_ref, self.type_local, self.type_external, self.lower, self.upper, self.containment)


@dataclass
class EClassifierIR:
    el: ET.Element
    name: str
    kind: str  # "EClass" | "EEnum" | "EDataType"
    supertypes: list[str] = field(default_factory=lambda: [])
    feats: list[EFeat] = field(default_factory=lambda: [])
    cond: Expr | None = None
    cond_text: str | None = None
    home: str = "base.ecore"
    added_name: bool = False

    @property
    def abstract(self) -> bool:
        return self.el.get("abstract") == "true"


@dataclass
class Carrier:
    target: str
    name: str
    feats: list[EFeat]


@dataclass
class Module:
    name: str
    activation: Expr
    comment: str
    new_classes: list[EClassifierIR] = field(default_factory=lambda: [])
    carriers: list[Carrier] = field(default_factory=lambda: [])

    @property
    def ext_file(self) -> str:
        return f"ext_{self.name}.ecore"

    @property
    def has_ext(self) -> bool:
        return bool(self.new_classes or self.carriers)


@dataclass
class Deviation:
    kind: str
    text: str


@dataclass
class Family:
    spec: FamilySpec
    fm: FeatureModel
    fm_path: Path
    pkg_attrs: dict[str, str]
    base: list[EClassifierIR]
    modules: list[Module]
    deviations: list[Deviation] = field(default_factory=lambda: [])
    unchanged: list[str] = field(default_factory=lambda: [])
    sources: list[Path] = field(default_factory=lambda: [])
    status: str = "converted"
    container_opposites: set[str] = field(default_factory=lambda: set())  # containments whose opposite was dropped
    runtime_removed: set[tuple[str, str, str | None]] = field(default_factory=lambda: set())
    runtime_classes: set[str] = field(default_factory=lambda: set())

    def dev(self, kind: str, text: str) -> None:
        self.deviations.append(Deviation(kind, text))

    def all_classes(self) -> list[EClassifierIR]:
        out = [c for c in self.base]
        for m in self.modules:
            out += m.new_classes
        return out

    def classifier(self, name: str) -> EClassifierIR:
        for c in self.all_classes():
            if c.name == name:
                return c
        raise KeyError(name)

    def features_of(self, cname: str) -> list[EFeat]:
        """Own features of a class in the whole family (declared ones and module extensions)."""
        out = list(self.classifier(cname).feats)
        for m in self.modules:
            for car in m.carriers:
                if car.target == cname:
                    out += car.feats
        return out


_ECORE_TYPE = re.compile(r"^ecore:E(DataType|Class|Enum) http://www\.eclipse\.org/emf/2002/Ecore#//(\w+)$")


def _local_name(ref: str, file_name: str) -> str | None:
    """Classifier name of a reference into the same file: ``#//X``, or an absolute platform path
    ending in the same file name (``ecore:EClass /Project/File.ecore#//X``), else None."""
    ref = ref.split(" ")[-1]
    if ref.startswith("#//"):
        return ref[3:]
    path, _, frag = ref.partition("#//")
    if frag and path.split("/")[-1] == file_name:
        return frag
    return None


def _type_of(sf: ET.Element, where: str, file_name: str) -> tuple[str | None, str | None]:
    et = sf.get("eType")
    if et is None:
        sub = sf.find("eType")
        if sub is None:
            raise ValueError(f"{where}: feature without eType")
        href = sub.get("href") or ""
        kind = (sub.get(XT) or "ecore:EDataType").split(":")[-1]
        et = f"ecore:{kind} {href}"
    if _ECORE_TYPE.match(et):
        return None, et
    local = _local_name(et, file_name)
    if local is not None:
        return local, None
    raise ValueError(f"{where}: unsupported eType {et!r}")


def _presence(el: ET.Element) -> tuple[str | None, list[str]]:
    """(condition of the element, conditions attached to OCL constraints of the element)."""
    conds: list[str] = []
    inv_conds: list[str] = []
    for a in el.findall("eAnnotations"):
        if a.get("source") != "presence":
            continue
        d = {x.get("key"): x.get("value") or "" for x in a.findall("details")}
        if "constraint" in d:
            inv_conds.append(f"{d.get('constraint')}: {d.get('condition')}")
        elif "condition" in d:
            conds.append(d["condition"])
    if len(conds) > 1:
        raise ValueError(f"Several presence conditions on {el.get('name')}: {conds}")
    return (conds[0] if conds else None), inv_conds


def read_ecore(path: Path) -> tuple[dict[str, str], list[EClassifierIR]]:
    r = ET.parse(path).getroot()
    if r.findall("eSubpackages"):
        raise ValueError(f"{path}: sub-packages are not supported")
    pkg = {k: v for k, v in r.attrib.items() if k in ("name", "nsURI", "nsPrefix")}
    out: list[EClassifierIR] = []
    for c in r.findall("eClassifiers"):
        kind = (c.get(XT) or "").split(":")[-1]
        name = c.get("name") or ""
        ir = EClassifierIR(c, name, kind)
        if kind == "EClass":
            for s in (c.get("eSuperTypes") or "").split():
                local = _local_name(s, path.name)
                if local is None:
                    raise ValueError(f"{path}: unsupported supertype reference {s!r}")
                ir.supertypes.append(local)
            for sf in c.findall("eStructuralFeatures"):
                tl, te = _type_of(sf, f"{path}:{name}.{sf.get('name')}", path.name)
                ir.feats.append(
                    EFeat(sf, sf.get("name") or "", (sf.get(XT) or "").endswith("EReference"), tl, te)
                )
        out.append(ir)
    return pkg, out


# ----------------------------------------------------------------------------------------------
# Common checks: OCL, opposites, operations, annotations, bounds, datatypes
# ----------------------------------------------------------------------------------------------


def record_dropped_constructs(fam: Family, origin: str, classes: list[EClassifierIR]) -> None:
    for c in classes:
        for a in c.el.findall("eAnnotations"):
            src = a.get("source")
            d = {x.get("key"): x.get("value") or "" for x in a.findall("details")}
            if src == ECORE_ANN and "constraints" in d:
                fam.dev("ocl", f"{origin}: OCL invariants of `{c.name}` dropped: {', '.join(d['constraints'].split())}")
            if src == "modifier":
                det = ", ".join(f"{k}={v}" for k, v in d.items())
                fam.dev("modifier", f"{origin}: conditional inheritance modifier on class `{c.name}` ({det}) not expressible; "
                        "the supertypes as declared in the source file (the source default) are kept")
        for op in c.el.findall("eOperations"):
            fam.dev("operation", f"{origin}: operation `{c.name}.{op.get('name')}()` dropped (OCL body / behaviour)")
        for f in c.feats:
            q = f"{c.name}.{f.name}"
            if f.el.get("eOpposite") and q not in fam.container_opposites:
                fam.dev("opposite", f"{origin}: eOpposite of `{q}` (`{f.el.get('eOpposite', '').split('#//')[-1]}`) dropped; both references kept independent")
            if f.lower > 1:
                fam.dev("lower-bound", f"{origin}: `{q}` keeps lower bound {f.lower} [{f.lower}..{'*' if f.upper == -1 else f.upper}] (the analysis relaxes it and reports it)")
            for a in f.el.findall("eAnnotations"):
                d = {x.get("key"): x.get("value") or "" for x in a.findall("details")}
                if a.get("source") == "modifier" and not CARDINALITY_KEYS.issuperset(d):
                    det = ", ".join(f"{k}={v}" for k, v in d.items())
                    fam.dev("modifier", f"{origin}: conditional modifier on `{q}` ({det}) not expressible; the source multiplicity/type is kept")
            for k in ("derived", "volatile", "transient"):
                if f.el.get(k) == "true":
                    fam.dev("derived", f"{origin}: `{q}` is {k} in the source (flag kept; any OCL derivation dropped)")
        _, inv_conds = _presence(c.el)
        for ic in inv_conds:
            fam.dev("ocl", f"{origin}: presence condition of the OCL invariant of `{c.name}` dropped with the invariant ({ic})")


CARDINALITY_KEYS = {"condition", "min", "max"}  # a MERLIN modifier with only these keys changes a multiplicity


def cardinality_modifier(f: EFeat) -> dict[str, str] | None:
    """Details (``condition``, ``min``, ``max``) of the MERLIN cardinality modifier of ``f``, if any."""
    mods = [
        {x.get("key") or "": x.get("value") or "" for x in a.findall("details")}
        for a in f.el.findall("eAnnotations")
        if a.get("source") == "modifier"
    ]
    card = [d for d in mods if CARDINALITY_KEYS.issuperset(d) and ("min" in d or "max" in d)]
    if len(card) > 1:
        raise ValueError(f"several cardinality modifiers on {f.name}: {card}")
    return card[0] if card else None


def _mult(f: EFeat) -> str:
    return f"[{f.lower}..{'*' if f.upper == -1 else f.upper}]"


def _type_text(f: EFeat) -> str:
    return f.type_local or (f.type_external or "?").split("#//")[-1]


def drop_container_opposites(fam: Family, origin: str, classes: list[EClassifierIR]) -> None:
    """Drop the container side of every containment opposite (decision D2): a non-containment reference
    whose eOpposite is a containment reference of the same file (e.g., ``Place.net`` opposite to
    ``PetriNet.places``). The container is implied by the containment tree; opposites are outside the
    analysis (Lean keeps them out of scope), and the container side would otherwise be ported as an
    independent, mandatory cross-reference."""
    by_name = {c.name: c for c in classes if c.kind == "EClass"}
    for c in classes:
        for f in list(c.feats):
            opp = f.el.get("eOpposite")
            if not opp or not f.is_ref or f.containment:
                continue
            oc, _, of = opp.split("#//")[-1].partition("/")
            owner = by_name.get(oc)
            other = next((g for g in owner.feats if g.name == of), None) if owner else None
            if other is None or not other.containment:
                continue
            c.feats.remove(f)
            fam.container_opposites.add(f"{oc}.{of}")
            cond = _presence(f.el)[0]
            fam.dev(
                "container-opposite",
                f"{origin}: `{c.name}.{f.name} : {_type_text(f)} {_mult(f)}`"
                + (f" (presence condition {cond})" if cond else "")
                + f" dropped: container side of the containment `{oc}.{of}` (eOpposite); the container is implied by "
                "the containment, and opposites are outside the analysis",
            )


@dataclass(frozen=True)
class RuntimeState:
    """Simulator runtime state ported as language syntax in the source (decision D7): a feature
    (``feature`` set) or a whole class (``feature`` None) declared in the metamodel file ``file``."""

    file: str
    cls: str
    feature: str | None
    why: str


_PN_PHASES = (
    "a firing marker of the simulator `PetriNetSim.henshin`, which `PetriNets.capone` binds with the rules enable, "
    "firing_start, marking_remove, removing_start, removing, erase_remove_markers, removing_ends, marking_add, "
    "adding_start, adding, erase_add_markers, firing_ends (the reference is named after a firing phase and points to "
    "the transition being fired; the Arcs and Tokens modules extend these rules)"
)
_PN_CHANGER = (
    "records, during a firing of `PetriNetSim.henshin` (bound in `PetriNets.capone`), how many tokens to remove from "
    "or add to which place (`marked_to_remove`/`marked_to_add`; reset by erase_remove_markers/erase_add_markers)"
)
_TIMED_CLOCK = (
    "simulation clock (default 0) advanced by the step rules of `modules/Transitions/Timed/Timed.henshin`, which "
    "Capone-pl's `modules/Transitions/Timed/Timed.capone` binds; a timed state machine is defined by its transitions' "
    "`time`, not by the current time"
)
RUNTIME_STATE: dict[tuple[str, str], tuple[RuntimeState, ...]] = {
    ("capone-pl", "Automata"): (
        RuntimeState("Automata.ecore", "Automaton", "current",
                     "current state of a run of the simulator `Automata_sim.henshin`, which `Automata.capone` binds "
                     "with the rules init, move, accept, reject; an automaton is defined by its states and "
                     "transitions, not by its current state"),
        RuntimeState("Stack.ecore", "Automaton", "stack",
                     "run-time stack of a pushdown automaton, manipulated by stack_move and stack_accept of "
                     "`modules/Memory/Stack/Stack.henshin` (bound in `Stack.capone`); the stack alphabet, initial "
                     "stack symbol, and the transitions' stack operations, which define the automaton, are kept"),
        RuntimeState("Stack.ecore", "Stack", None,
                     "the stack contents (`first`/`last` of a linked list of `StackElement`) of a run of "
                     "`modules/Memory/Stack/Stack.henshin` (bound in `Stack.capone`)"),
        RuntimeState("Stack.ecore", "StackElement", None,
                     "a cell of the run-time stack (`symbol`, `next`) of `modules/Memory/Stack/Stack.henshin` "
                     "(bound in `Stack.capone`)"),
    ),
    ("capone-pl", "PetriNets"): (
        *(RuntimeState("PetriNets.ecore", "PetriNet", r, _PN_PHASES)
          for r in ("enabled", "marking_remove", "removing", "marking_add", "adding")),
        RuntimeState("PetriNets.ecore", "PetriNet", "marked_to_remove", _PN_CHANGER),
        RuntimeState("PetriNets.ecore", "PetriNet", "marked_to_add", _PN_CHANGER),
        RuntimeState("PetriNets.ecore", "TokenChanger", None, _PN_CHANGER),
    ),
    ("capone-pl", "GPL"): (
        RuntimeState("Graph.ecore", "Graph", "visited",
                     "traversal record of the breadth-first traversal `BFTraversal.henshin`, which `Graph.capone` "
                     "binds with the rules init, start, next (the Edges and Nodes modules extend `next`)"),
        RuntimeState("Graph.ecore", "Visited", None,
                     "a visited node and its visit order (`order`, `target`) recorded by `BFTraversal.henshin` "
                     "(bound in `Graph.capone`)"),
        RuntimeState("Weighted_Graph.ecore", "Graph", "visitedWeight",
                     "weight accumulated by the traversal `modules/Edges/Weighted/Weighted_BFTraversal.henshin` "
                     "(bound in `Weighted.capone`, extending `BFTraversal.henshin`'s next)"),
    ),
    ("capone-pl", "StateMachines"): (
        RuntimeState("StateMachines.ecore", "StateMachine", "currents",
                     "active states of a run of the simulator `StateMachines.henshin`, which `StateMachines.capone` "
                     "binds with the rules step, step_autonomous; a state machine is defined by its states "
                     "(`isInitial`), transitions, and events, not by its active states"),
        RuntimeState("Timed.ecore", "StateMachine", "currentTime", _TIMED_CLOCK),
    ),
    ("capone-cs", "StateMachines"): (
        RuntimeState("Timed.ecore", "StateMachine", "currentTime",
                     _TIMED_CLOCK + "; Capone-CS ships the same `Timed.ecore` without rules, and its diagram "
                     "`modules/Transitions/Timed/Timed.odesign` does not show it"),
    ),
}


def remove_runtime_state(fam: Family, origin: str, classes: list[EClassifierIR]) -> list[EClassifierIR]:
    """Remove the simulator runtime state of ``RUNTIME_STATE`` declared in the metamodel file ``origin``
    (decision D7); returns the remaining classifiers."""
    entries = [e for e in RUNTIME_STATE.get((fam.spec.source, fam.spec.label), ()) if e.file == Path(origin).name]
    out: list[EClassifierIR] = []
    for c in classes:
        whole = next((e for e in entries if e.cls == c.name and e.feature is None), None)
        if whole is not None:
            feats = ", ".join(f"{f.name} : {_type_text(f)} {_mult(f)}" for f in c.feats)
            fam.dev("runtime-state", f"{origin}: class `{c.name}` ({feats}) removed: {whole.why}")
            fam.runtime_removed.add((whole.file, c.name, None))
            fam.runtime_classes.add(c.name)
            continue
        for e in entries:
            if e.cls != c.name or e.feature is None:
                continue
            f = next((g for g in c.feats if g.name == e.feature), None)
            if f is None:
                continue
            c.feats.remove(f)
            fam.dev("runtime-state", f"{origin}: `{c.name}.{f.name} : {_type_text(f)} {_mult(f)}` removed: {e.why}")
            fam.runtime_removed.add((e.file, c.name, e.feature))
        out.append(c)
    return out


def check_runtime_state(fam: Family) -> None:
    """Every listed runtime-state element was found, and nothing left refers to a removed class."""
    for e in RUNTIME_STATE.get((fam.spec.source, fam.spec.label), ()):
        if (e.file, e.cls, e.feature) not in fam.runtime_removed:
            raise ValueError(f"{fam.spec.source}/{fam.spec.label}: runtime state {e.cls}.{e.feature} not found in {e.file}")
    for c in fam.all_classes():
        if any(s in fam.runtime_classes for s in c.supertypes):
            raise ValueError(f"{c.name} specializes a removed runtime class")
        for f in fam.features_of(c.name) if c.kind == "EClass" else []:
            if f.type_local in fam.runtime_classes:
                raise ValueError(f"{c.name}.{f.name} refers to the removed runtime class {f.type_local}")


def datatypes_used(fam: Family) -> list[str]:
    out: set[str] = set()
    for c in fam.all_classes():
        if c.kind == "EEnum":
            out.add(f"{c.name} (enum)")
        if c.kind == "EDataType":
            out.add(f"{c.name} (data type)")
        for f in fam.features_of(c.name) if c.kind == "EClass" else []:
            if not f.is_ref and f.type_external:
                t = f.type_external.split("#//")[-1]
                if t not in ("EString", "EInt"):
                    out.add(t)
    return sorted(out)


# ----------------------------------------------------------------------------------------------
# Root class and added names
# ----------------------------------------------------------------------------------------------


def _subclasses(fam: Family) -> dict[str, set[str]]:
    classes = [c for c in fam.all_classes() if c.kind == "EClass"]
    subs: dict[str, set[str]] = {c.name: {c.name} for c in classes}
    changed = True
    while changed:
        changed = False
        for c in classes:
            for s in c.supertypes:
                for anc in list(subs):
                    if s in subs[anc] and c.name not in subs[anc]:
                        subs[anc].add(c.name)
                        changed = True
    return subs


def _ancestors(fam: Family, cname: str) -> list[str]:
    out: list[str] = []
    todo = [cname]
    while todo:
        n = todo.pop(0)
        if n in out:
            continue
        out.append(n)
        todo += fam.classifier(n).supertypes
    return out


def add_names(fam: Family) -> None:
    """Classes targeted by non-containment references without a name/id-like attribute (own or
    inherited, anywhere in the family) get ``name : EString [1..1]``, a key (Ecore ``iD``: unique
    model-wide among the instances of the class; models are forests, there is no root)."""
    classes = [c for c in fam.all_classes() if c.kind == "EClass"]
    targets: list[str] = []
    for c in classes:
        for f in fam.features_of(c.name):
            if f.is_ref and not f.containment and f.type_local and f.type_local not in targets:
                targets.append(f.type_local)
    subs = _subclasses(fam)

    def has_name(cname: str) -> bool:
        return any(
            not f.is_ref and f.name.lower() in NAME_LIKE for a in _ancestors(fam, cname) for f in fam.features_of(a)
        )

    # supertypes first, so that subclasses inherit an added name
    order = sorted(targets, key=lambda t: len(_ancestors(fam, t)))
    for t in order:
        if has_name(t):
            continue
        # a subclass that inherits a name through another supertype would inherit two `name` attributes
        above = set(_ancestors(fam, t))
        diamond = sorted(
            sub for sub in subs[t] - {t}
            if any(not f.is_ref and f.name == "name" for a in _ancestors(fam, sub)[1:]
                   if a not in above and a not in subs[t] for f in fam.features_of(a))
        )  # fmt: skip
        if diamond:
            fam.dev("name-not-added", f"`{t}` is the target of a non-containment reference and has no name/id-like "
                    f"attribute, but its subclass(es) {', '.join(f'`{x}`' for x in diamond)} inherit `name` through "
                    "another supertype; adding `name` would give them two, so none is added")  # fmt: skip
            continue
        c = fam.classifier(t)
        pulled: list[EFeat] = []
        pulled_from: list[str] = []
        for s in sorted(subs[t] - {t}):
            owner_feats = fam.classifier(s).feats
            for f in list(owner_feats):
                if f.name == "name":
                    owner_feats.remove(f)
                    pulled.append(f)
                    pulled_from.append(s)
        # D10: a pull-up keeps the source's multiplicity; only all-optional single-valued names occur
        if pulled and not all(f.lower == 0 and f.upper == 1 for f in pulled):
            raise ValueError(f"pull-up of {t}.name from names with mixed multiplicities: {[_mult(f) for f in pulled]}")
        lower = 0 if pulled else 1
        el = ET.Element("eStructuralFeatures")
        el.set(XT, "ecore:EAttribute")
        el.set("name", "name")
        if lower:
            el.set("lowerBound", "1")
        el.set("iD", "true")
        el.set("eType", "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString")
        feat = EFeat(el, "name", False, None, "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString")
        c.feats.insert(0, feat)
        c.added_name = True
        where = "base metamodel, Ecore iD"
        if c.home != "base.ecore":
            mod = next(m for m in fam.modules if c in m.new_classes)
            where = f"module `{mod.name}`, Ecore iD in `{mod.ext_file}`"
        reason = f"`{t}` is the target of a non-containment reference and has no name/id-like attribute"
        if not pulled:
            fam.dev("added-name", f"added `{t}.name : EString [1..1]`, a key unique model-wide ({where}); {reason}")
            continue
        others = sorted(x for x in subs[t] if x not in pulled_from and fam.classifier(x).kind == "EClass")
        fam.dev(
            "pulled-name",
            f"`{t}.name : EString [0..1]` pulled up from the subclass attribute(s) "
            + ", ".join(f"`{o}.name : EString {_mult(f)}`" for o, f in zip(pulled_from, pulled, strict=True))
            + f", which are removed and now inherited; {reason}. Multiplicity: every pulled attribute is optional "
            "[0..1] in the source, so the pulled-up attribute stays optional [0..1] (not made mandatory). "
            f"A key, unique model-wide ({where})."
            + (f" Classes that gain an optional name with the pull-up: {', '.join(f'`{x}`' for x in others)}." if others else ""),
        )


# ----------------------------------------------------------------------------------------------
# Capone (modular) families
# ----------------------------------------------------------------------------------------------


@dataclass
class CaponeModule:
    name: str
    top: bool
    metamodel: str
    parent: str | None
    path: Path


def read_capone(path: Path) -> CaponeModule:
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    m = re.search(r"(top\s+)?Module\s+(\w+)\s*\{", text)
    mm = re.search(r"metamodel\s+'([^']+)'", text)
    if not m or not mm:
        raise ValueError(f"Cannot parse {path}")
    ext = re.search(r"extends\.\w+\s+(\w+)", text)
    return CaponeModule(m.group(2), bool(m.group(1)), mm.group(1), ext.group(1) if ext else None, path)


def convert_capone(spec: FamilySpec) -> Family:
    d = upstream_dir(spec.source) / spec.rel
    fm_path = next(x for x in find_files(d, ".xml") if is_feature_model(x))
    fm = read_feature_model(fm_path)
    mods = [read_capone(p) for p in find_files(d, ".capone")]
    tops = [m for m in mods if m.top]
    if len(tops) != 1:
        raise ValueError(f"{d}: expected one top module")
    top = tops[0]
    by_name = {m.name: m for m in mods}
    pkg, base = read_ecore(d / top.metamodel)
    fam = Family(spec, fm, fm_path, pkg, base, [])
    # Windows path order (case-insensitive) on every platform, as in the committed PROVENANCE.md files
    fam.sources = sorted({fm_path, *(m.path for m in mods), *(d / m.metamodel for m in mods)}, key=PureWindowsPath)
    base = fam.base = remove_runtime_state(fam, top.metamodel, base)
    drop_container_opposites(fam, top.metamodel, base)
    record_dropped_constructs(fam, top.metamodel, base)
    for c in base:
        c.home = "base.ecore"
    feature_order = {n: i for i, n in enumerate(fm.names())}
    others = [m for m in mods if not m.top]
    for m in others:
        if m.name not in feature_order:
            raise ValueError(f"{d}: module {m.name} has no feature")
    others.sort(key=lambda m: feature_order[m.name])
    if top.name != fm.root.name:
        fam.dev("structure", f"top module `{top.name}` differs from root feature `{fm.root.name}`")

    # context per module: classes known (name -> home) and features known per class (name -> signature)
    introduced: dict[str, str] = {}  # new class name -> module that introduced it
    ext_feats: dict[str, dict[str, dict[str, EFeat]]] = {}  # module -> class -> feature name -> feat

    def ancestors(mname: str) -> list[str]:
        out: list[str] = []
        p = by_name[mname].parent
        while p is not None and p != top.name:
            out.append(p)
            p = by_name[p].parent if p in by_name else None
        return out

    base_names = {c.name for c in base}
    for k, cm in enumerate(others):
        mod = Module(cm.name, Var(cm.name), f"module {cm.name} (extends {cm.parent})")
        fam.modules.append(mod)
        anc = ancestors(cm.name)
        _, mclasses = read_ecore(d / cm.metamodel)
        mclasses = remove_runtime_state(fam, cm.metamodel, mclasses)
        drop_container_opposites(fam, cm.metamodel, mclasses)
        record_dropped_constructs(fam, cm.metamodel, mclasses)
        ext_feats[cm.name] = {}
        visible = set(base_names) | {n for n, mo in introduced.items() if mo in anc}
        local_new = [c for c in mclasses if c.kind == "EClass" and c.name not in visible]
        for c in local_new:
            if c.name in introduced:
                fam.dev(
                    "duplicate-class",
                    f"module `{cm.name}` introduces class `{c.name}`, also introduced by the non-ancestor module `{introduced[c.name]}`; kept as a separate declaration",
                )
        for c in mclasses:
            if c.kind != "EClass":
                if c.name not in visible:
                    c.home = mod.ext_file
                    mod.new_classes.append(c)
                    introduced.setdefault(c.name, cm.name)
                continue
            if c.name not in visible:
                c.home = mod.ext_file
                mod.new_classes.append(c)
                continue
            # existing class: compare flags, supertypes, features with the base and ancestor modules
            known = fam.classifier(c.name) if c.name in base_names else next(
                x for mo in fam.modules if mo.name in anc for x in mo.new_classes if x.name == c.name
            )
            if c.abstract != known.abstract:
                fam.dev(
                    "abstract-change",
                    f"module `{cm.name}` declares `{c.name}` as {'abstract' if c.abstract else 'concrete'} "
                    f"({'abstract' if known.abstract else 'concrete'} in its origin); a module cannot change the abstract flag, the origin's flag is kept",
                )
            extra_sup = [s for s in c.supertypes if s not in known.supertypes]
            if extra_sup:
                fam.dev("supertype-change", f"module `{cm.name}` adds supertypes {extra_sup} to `{c.name}`; not expressible, dropped")
            known_feats: dict[str, EFeat] = {f.name: f for f in known.feats}
            for a in anc:
                known_feats.update(ext_feats.get(a, {}).get(c.name, {}))
            new_feats: list[EFeat] = []
            for f in c.feats:
                if f.name in known_feats:
                    kf = known_feats[f.name]
                    if f.signature() != kf.signature():
                        fam.dev(
                            "redefinition",
                            f"module `{cm.name}` redeclares `{c.name}.{f.name}` with a different type or multiplicity; not expressible, the earlier declaration is kept",
                        )
                    continue
                new_feats.append(f)
            if new_feats:
                mod.carriers.append(Carrier(c.name, f"{c.name}Ext_{k}", new_feats))
                ext_feats[cm.name].setdefault(c.name, {}).update({f.name: f for f in new_feats})
        for c in mod.new_classes:
            introduced.setdefault(c.name, cm.name)
    fam.unchanged = [
        "feature model structure, feature names, and cross-tree constraints",
        "classes, attributes, references, multiplicities, supertypes, and abstract flags of the root module's metamodel (base.ecore)",
        "one module per Capone module, activated by the feature of the same name; classes new in a module are imported, "
        "features added to classes of the base or of an ancestor module are module extensions",
    ]
    check_runtime_state(fam)
    add_names(fam)
    return fam


# ----------------------------------------------------------------------------------------------
# MERLIN / Merlin-A (150%) families
# ----------------------------------------------------------------------------------------------


def emulate_cardinality_modifiers(fam: Family, origin: str, c: EClassifierIR, features: set[str]) -> None:
    """Decision D3: a MERLIN cardinality modifier (``condition``, ``min``, ``max``) changes the multiplicity of a
    feature when its condition holds. It is emulated by two mutually exclusive declarations of the same feature:
    the source multiplicity when the feature is present and the condition does not hold, and the modified
    multiplicity when both hold. Exclusive modules may reuse the name: identity is resolved per configuration
    (RUNNING_EXAMPLE_decisions Q12)."""
    out: list[EFeat] = []
    for f in c.feats:
        out.append(f)
        mod = cardinality_modifier(f)
        if mod is None:
            continue
        cond = parse_condition(mod["condition"])
        undeclared = expr_vars(cond) - features
        if undeclared:
            raise ValueError(f"modifier condition of {c.name}.{f.name} names undeclared features {sorted(undeclared)}")
        el = ET.Element(f.el.tag, dict(f.el.attrib))
        lower = int(mod["min"]) if "min" in mod else f.lower
        upper = (-1 if mod["max"] == "*" else int(mod["max"])) if "max" in mod else f.upper
        for key, value, default in (("lowerBound", lower, 0), ("upperBound", upper, 1)):
            el.attrib.pop(key, None)
            if value != default:
                el.set(key, str(value))
        modified = EFeat(el, f.name, f.is_ref, f.type_local, f.type_external)
        presence = f.cond
        source_mult = _mult(f)
        modified.cond = cond if presence is None else Nary("and", (presence, cond))
        modified.cond_text = (f"({f.cond_text}) and ({mod['condition']})" if presence is not None
                              else mod["condition"])  # fmt: skip
        f.cond = Not(cond) if presence is None else Nary("and", (presence, Not(cond)))
        f.cond_text = (f"({f.cond_text}) and not ({mod['condition']})" if presence is not None
                       else f"not ({mod['condition']})")  # fmt: skip
        out.append(modified)
        fam.dev(
            "cardinality-modifier",
            f"{origin}: modifier on `{c.name}.{f.name}` (condition={mod['condition']}"
            + "".join(f", {k}={mod[k]}" for k in ("min", "max") if k in mod)
            + f") emulated by two mutually exclusive declarations of `{c.name}.{f.name}`: {source_mult} (source) when "
            f"`{show(f.cond)}`, {_mult(modified)} (modified) when `{show(modified.cond)}`; identity is resolved per "
            "configuration",
        )
    c.feats = out


def convert_150(spec: FamilySpec) -> Family:
    d = upstream_dir(spec.source) / spec.rel
    fm_path = next(x for x in find_files(d, ".xml") if is_feature_model(x))
    fm = read_feature_model(fm_path)
    ecores = find_files(d, ".ecore")
    if len(ecores) != 1:
        raise ValueError(f"{d}: expected one 150% metamodel, found {ecores}")
    pkg, classes = read_ecore(ecores[0])
    fam = Family(spec, fm, fm_path, pkg, [], [])
    fam.sources = [fm_path, ecores[0]]
    origin = ecores[0].name
    classes = remove_runtime_state(fam, origin, classes)
    drop_container_opposites(fam, origin, classes)
    record_dropped_constructs(fam, origin, classes)
    feats = set(fm.names())

    def cond_of(el: ET.Element, what: str) -> tuple[Expr | None, str | None]:
        text, _ = _presence(el)
        if text is None:
            return None, None
        try:
            e = parse_condition(text)
        except ConditionError as ex:
            fam.dev("condition", f"{origin}: presence condition of {what} not translated ({ex}); treated as unconditional")
            fam.status = "partial"
            return None, None
        undeclared = expr_vars(e) - feats
        if undeclared:
            fam.dev("condition", f"{origin}: presence condition of {what} ({text}) names undeclared features {sorted(undeclared)}; treated as unconditional")
            fam.status = "partial"
            return None, None
        return e, text

    for c in classes:
        c.cond, c.cond_text = cond_of(c.el, f"`{c.name}`")
        if c.kind != "EClass":
            for lit in c.el.findall("eLiterals"):
                if _presence(lit)[0] is not None:
                    fam.dev("enum-condition", f"{origin}: presence condition of literal `{c.name}.{lit.get('name')}` dropped; literal kept")
            if c.cond is not None:
                fam.dev(
                    "enum-condition",
                    f"{origin}: presence condition `{c.cond_text}` of {c.kind} `{c.name}` dropped; it stays in the base metamodel (data types have no instances; attributes using it carry their own conditions)",
                )
                c.cond, c.cond_text = None, None
        for f in c.feats:
            f.cond, f.cond_text = cond_of(f.el, f"`{c.name}.{f.name}`")
        emulate_cardinality_modifiers(fam, origin, c, feats)

    modules: dict[str, Module] = {}
    module_order: list[str] = []
    counter = 0

    def module_for(act: Expr, comment: str) -> Module:
        nonlocal counter
        key = show(act)
        if key not in modules:
            if isinstance(act, Var):
                name = f"m_{act.name}"
            else:
                counter += 1
                name = f"m_c{counter}"
            modules[key] = Module(name, act, comment)
            module_order.append(key)
        return modules[key]

    # classes: base or the module of their condition
    for c in classes:
        if c.cond is None:
            c.home = "base.ecore"
            fam.base.append(c)
        else:
            mod = module_for(c.cond, f"presence condition (source): {c.cond_text}")
            c.home = mod.ext_file
            mod.new_classes.append(c)

    # features: stay in their class if unconditional or equal to the class condition; else extensions
    carrier_ids: dict[tuple[str, str], Carrier] = {}
    for c in classes:
        if c.kind != "EClass":
            continue
        keep: list[EFeat] = []
        for f in c.feats:
            if f.cond is None or (c.cond is not None and show(f.cond) == show(c.cond)):
                keep.append(f)
                continue
            act: Expr = f.cond
            comment = f"presence condition (source): {f.cond_text}"
            if c.cond is not None and not fm_implies(fm, f.cond, c.cond):
                act = Nary("and", (f.cond, c.cond))
                comment = f"presence condition (source): {f.cond_text}, conjoined with the owner's condition {c.cond_text}"
                fam.dev(
                    "condition-conjunction",
                    f"`{c.name}.{f.name}` ({f.cond_text}) is owned by `{c.name}` ({c.cond_text}) and its condition does not imply the owner's under the feature model: activated by `{show(act)}` so that it never outlives its owner",
                )
            mod = module_for(act, comment)
            key = (mod.name, c.name)
            if key not in carrier_ids:
                car = Carrier(c.name, f"{c.name}Ext_{mod.name[2:]}", [])
                carrier_ids[key] = car
                mod.carriers.append(car)
            carrier_ids[key].feats.append(f)
        c.feats = keep
    fam.modules = [modules[k] for k in module_order]

    # informative: conditions of supertypes and reference types not implied by the element's activation
    def act_of_class(n: str) -> Expr:
        cl = fam.classifier(n)
        return cl.cond if cl.cond is not None else Const(True)

    for c in fam.all_classes():
        if c.kind != "EClass":
            continue
        for s in c.supertypes:
            if not fm_implies(fm, act_of_class(c.name), act_of_class(s)):
                fam.dev("note", f"supertype `{s}` of `{c.name}` may be absent when `{c.name}` is present (source presence conditions kept as is)")
    for m in [None, *fam.modules]:
        pairs: list[tuple[Expr, str, EFeat]] = []
        if m is None:
            pairs = [(act_of_class(c.name), c.name, f) for c in fam.all_classes() if c.kind == "EClass" for f in c.feats]
        else:
            pairs = [(m.activation, car.target, f) for car in m.carriers for f in car.feats]
        for act, owner, f in pairs:
            if f.type_local and fam.classifier(f.type_local).kind == "EClass":
                if not fm_implies(fm, act, act_of_class(f.type_local)):
                    fam.dev("note", f"type `{f.type_local}` of `{owner}.{f.name}` may be absent when the feature is present (source presence conditions kept as is)")

    fam.unchanged = [
        "feature model structure, feature names, and cross-tree constraints",
        "classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel",
        "presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): "
        "unconditional elements form the base, each distinct condition one module",
    ]
    check_runtime_state(fam)
    add_names(fam)
    return fam


# ----------------------------------------------------------------------------------------------
# Emission
# ----------------------------------------------------------------------------------------------


def _ref(fam: Family, name: str, from_file: str) -> str:
    target = fam.classifier(name)
    if target.home == from_file:
        return f"#//{name}"
    return f"ecore:E{target.kind[1:] if target.kind.startswith('E') else target.kind} {target.home}#//{name}"


def _sup_ref(fam: Family, name: str, from_file: str) -> str:
    target = fam.classifier(name)
    return f"#//{name}" if target.home == from_file else f"{target.home}#//{name}"


def _feature_el(fam: Family, f: EFeat, from_file: str) -> ET.Element:
    el = ET.Element("eStructuralFeatures")
    et = f.type_external if f.type_local is None else _ref(fam, f.type_local, from_file)
    assert et is not None
    for k, v in f.el.attrib.items():  # source attribute order; eOpposite dropped, eType rewritten
        if k != "eOpposite":
            el.set(k, et if k == "eType" else v)
    el.set("eType", et)  # no-op if the source had an eType attribute; else after the others
    return el


def _classifier_el(fam: Family, c: EClassifierIR, from_file: str) -> ET.Element:
    el = ET.Element("eClassifiers")
    for k, v in c.el.attrib.items():
        if k == "eSuperTypes":
            el.set(k, " ".join(_sup_ref(fam, s, from_file) for s in c.supertypes))
        else:
            el.set(k, v)
    if c.kind == "EEnum":
        for lit in c.el.findall("eLiterals"):
            ET.SubElement(el, "eLiterals", dict(lit.attrib))
        return el
    if c.kind != "EClass":
        return el
    for f in c.feats:
        el.append(_feature_el(fam, f, from_file))
    return el


def _package(attrs: dict[str, str]) -> ET.Element:
    r = ET.Element(f"{{{ECORE}}}EPackage")
    r.set(f"{{{XMI}}}version", "2.0")
    for k in ("name", "nsURI", "nsPrefix"):
        r.set(k, attrs[k])
    return r


def _xml_text(root: ET.Element) -> str:
    ET.indent(root, space="  ")
    body = ET.tostring(root, encoding="unicode")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + body + "\n"


def emit(fam: Family) -> None:
    """Write the family directory (replacing an existing one)."""
    out = family_dir(fam.spec)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for name, text in render(fam).items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")


def render(fam: Family) -> dict[str, str]:
    """File name -> content of the generated family directory."""
    files: dict[str, str] = {}
    header = f"Generated by scripts/port_corpus.py from upstream/{fam.fm_path.relative_to(upstream_dir(fam.spec.source)).as_posix()}; do not edit."
    files["family.uvl"] = to_uvl(fam.fm, header)

    base_pkg = _package(fam.pkg_attrs)
    for c in fam.base:
        base_pkg.append(_classifier_el(fam, c, "base.ecore"))
    files["base.ecore"] = _xml_text(base_pkg)

    ns = fam.pkg_attrs["nsURI"].rstrip("/")
    for m in fam.modules:
        if not m.has_ext:
            continue
        pkg = _package(
            {"name": f"{fam.pkg_attrs['name']}_{m.name}", "nsURI": f"{ns}/{m.name}", "nsPrefix": f"{fam.pkg_attrs['nsPrefix']}_{m.name}"}
        )
        for c in m.new_classes:
            pkg.append(_classifier_el(fam, c, m.ext_file))
        for car in m.carriers:
            el = ET.SubElement(pkg, "eClassifiers", {f"{{{XSI}}}type": "ecore:EClass", "name": car.name})
            for f in car.feats:
                el.append(_feature_el(fam, f, m.ext_file))
        files[m.ext_file] = _xml_text(pkg)

    lines = [
        f"// {header}",
        f"// {SOURCES[fam.spec.source].label} {fam.spec.label}: abstract syntax and feature model only (phase 1).",
        f"family {fam.spec.family_id}",
        'metamodel "base.ecore"',
        'features "family.uvl"',
    ]
    for m in fam.modules:
        lines.append("")
        lines.append(f"// {m.comment}")
        items: list[str] = []
        if m.has_ext:
            names = [c.name for c in m.new_classes if c.kind == "EClass"] or [car.name for car in m.carriers]
            if not names:
                names = [c.name for c in m.new_classes]
            items.append(f'import classifiers {", ".join(names)} from "{m.ext_file}"')
        for car in m.carriers:
            items.append(f"extend {car.target} from {', '.join(f'{car.name}.{f.name}' for f in car.feats)}")
        if items:
            lines.append(f"module {m.name} {{")
            lines += [f"  {i}" for i in items]
            lines.append("}")
        else:
            lines.append(f"module {m.name} {{ }}")
    if fam.modules:
        lines.append("")
    for m in fam.modules:
        lines.append(f"activate {m.name} when {show(m.activation)}")
    files["family.hlpl"] = "\n".join(lines) + "\n"
    files["PROVENANCE.md"] = provenance(fam)
    return files


DEV_TITLES = {
    "ocl": "OCL invariants dropped",
    "operation": "Operations dropped",
    "opposite": "eOpposite dropped",
    "lower-bound": "Lower bounds above 1 kept",
    "added-name": "Naming attributes added",
    "pulled-name": "Naming attributes pulled up",
    "container-opposite": "Container side of containment opposites dropped",
    "runtime-state": "Simulator runtime state removed",
    "abstract-change": "Abstract-flag changes not expressible",
    "supertype-change": "Supertype changes not expressible",
    "redefinition": "Feature redefinitions not expressible",
    "duplicate-class": "Classes introduced by several modules",
    "cardinality-modifier": "Cardinality modifiers emulated by exclusive declarations",
    "modifier": "Inheritance modifiers kept at the source default",
    "enum-condition": "Presence conditions of data types dropped",
    "condition-conjunction": "Activation conjoined with the owner's condition",
    "condition": "Presence conditions not translated",
    "derived": "Derived/transient features",
    "structure": "Structure",
    "note": "Notes (presence-condition consistency of the source, not changed)",
}


def provenance(fam: Family) -> str:
    src = SOURCES[fam.spec.source]
    n_cfg = count_configurations(fam.fm)
    lines = [
        f"# {fam.spec.label} ({src.label}) — provenance",
        "",
        f"- **Source:** {src.paper}",
        f"- **URL:** {src.url}",
        f"- **License:** {src.license}",
        f"- **Upstream copy:** `corpus/upstream/{fam.spec.rel}/`",
        f"- **Files used:** {', '.join(f'`{p.relative_to(upstream_dir(fam.spec.source) / fam.spec.rel).as_posix()}`' for p in fam.sources)}",
        f"- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)",
        f"- **Feature model:** {len(fam.fm.names())} features, {len(fam.fm.constraints)} cross-tree constraints, {n_cfg} valid configurations (same count as the source model)",
        f"- **Status:** {fam.status}",
        "",
        "## Taken unchanged",
        "",
    ]
    lines += [f"- {u}" for u in fam.unchanged]
    dts = datatypes_used(fam)
    if dts:
        lines.append(f"- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): {', '.join(dts)}")
    lines += [
        "- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)",
        "",
        "## Deviations",
        "",
        "- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, "
        "`OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. "
        "Henshin rules, `.odesign` diagrams, and simulators are ignored.",
    ]
    for kind, title in DEV_TITLES.items():
        items = [d.text for d in fam.deviations if d.kind == kind]
        if not items:
            continue
        lines.append("")
        lines.append(f"### {title} ({len(items)})")
        lines.append("")
        lines += [f"- {t}" for t in items]
    lines += ["", "## Modules", ""]
    if not fam.modules:
        lines.append("- none (no optional element)")
    for m in fam.modules:
        content = [c.name for c in m.new_classes] + [f"{car.target}+({', '.join(f.name for f in car.feats)})" for car in m.carriers]
        lines.append(f"- `{m.name}` when `{show(m.activation)}`: {', '.join(content) if content else 'no additions'}")
    for note in fam.fm.notes:
        lines.append(f"- feature model: {note}")
    return "\n".join(lines) + "\n"


def summary_row(fam: Family) -> dict[str, object]:
    kinds: dict[str, int] = {}
    for d in fam.deviations:
        if d.kind == "note":
            continue
        kinds[d.kind] = kinds.get(d.kind, 0) + 1
    return {
        "source": SOURCES[fam.spec.source].label,
        "family": fam.spec.label,
        "path": f"{SOURCE_DIRS[fam.spec.source]}/{fam.spec.label}/port",
        "features": len(fam.fm.names()),
        "classes": len([c for c in fam.all_classes() if c.kind == "EClass"]),
        "modules": len(fam.modules),
        "configurations": count_configurations(fam.fm),
        "deviations": ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())) or "none",
        "status": fam.status,
    }


def write_readme(rows: list[dict[str, object]]) -> None:
    lines = [
        "# Published language product lines in HLPL format (corpus phase 1)",
        "",
        "The 28 published language product lines (Capone-CS, Capone-pl, MERLIN, Merlin-A), ported to the",
        "prototype's specification format: `family.hlpl` (modules and activations), `family.uvl` (feature model),",
        "`base.ecore` (unconditional abstract syntax with `urn:hlpl:domain` annotations), and one",
        "`ext_<module>.ecore` per module that adds classes or features. Phase 1 contains no notations and no",
        "intentions. Each family's `PROVENANCE.md` lists the source, license, what was taken unchanged, and every",
        "deviation with its reason.",
        "",
        "Regenerate (deterministic) from the upstream copies in `<dataset>/upstream/`:",
        "",
        "```",
        "uv run python -m scripts.port_corpus  # from hybridlpl/analyzer",
        "```",
        "",
        "Checked by `tests/test_corpus_port.py` (every family loads, lifts, and its UVL model has the",
        "source model's number of configurations).",
        "",
        "Deviation kinds: `ocl` OCL invariants dropped; `operation` operations dropped; `opposite` eOpposite dropped;",
        "`container-opposite` container side of a containment opposite dropped (e.g., `Place.net`);",
        "`runtime-state` simulator runtime state removed (e.g., `Automaton.current`, `TokenChanger`);",
        "`lower-bound` lower bound above 1 kept; `added-name` `name : EString [1..1]` added to a reference target;",
        "`pulled-name` optional subclass names pulled up to a reference target, kept optional `[0..1]`;",
        "`abstract-change`/`supertype-change`/`redefinition` module changes that HLPL cannot express (origin kept);",
        "`cardinality-modifier` MERLIN cardinality modifier emulated by two mutually exclusive declarations of the",
        "same feature; `modifier` MERLIN inheritance modifier not expressible (the source default is kept);",
        "`enum-condition` data-type presence condition dropped;",
        "`condition-conjunction` feature activation conjoined with its owner's condition; `derived` derived flags kept.",
        "",
        "| Source | Family | Features | Classes | Modules | Configurations | Deviations | Status |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['source']} | [{r['family']}]({r['path']}/PROVENANCE.md) | {r['features']} | {r['classes']} | "
            f"{r['modules']} | {r['configurations']} | {r['deviations']} | {r['status']} |"
        )
    (DATASETS / "PORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def convert(spec: FamilySpec) -> Family:
    return convert_capone(spec) if spec.kind == "modular" else convert_150(spec)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    ap.parse_args()
    rows: list[dict[str, object]] = []
    for spec in FAMILIES:
        fam = convert(spec)
        emit(fam)
        rows.append(summary_row(fam))
        print(f"{spec.source}/{spec.label}: {rows[-1]['configurations']} configurations, {len(fam.modules)} modules")
    write_readme(rows)


if __name__ == "__main__":
    main()
