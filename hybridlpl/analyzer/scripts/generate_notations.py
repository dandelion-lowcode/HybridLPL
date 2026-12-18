"""Generate default notations, notation features, and design intentions for the ported corpus (phase 2).

For every phase-1 family under ``datasets/<dataset>/<family>/port/`` (written by ``scripts/port_corpus.py``),
this script writes a self-contained phase-2 family under ``datasets/<dataset>/<family>/family/``: the phase-1
files, a feature model extended with the global notation features, graphical and textual modules, the two
lexical notation modules, the default design intentions, and ``NOTATIONS.md`` (which rule generated what).
``datasets/NOTATIONS.md`` lists the generator rules with the variants each DSL needs.

Run: ``uv run python -m scripts.generate_notations`` (from ``hybridlpl/analyzer``; deterministic). With
``--check``, it also analyzes a sample of configurations of every generated family with both analyzers and
prints their agreement (the same check as ``tests/test_generated_notations.py``).
"""

from __future__ import annotations

import argparse
import json
import random
import re
import shutil
from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path
from typing import Any, Callable

import z3
from pyecore.ecore import EClass, EEnum, EReference

from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import bexpr_to_z3, enumerate_uvl_configurations
from models.ecore_utils import resolve_ecore
from models.paths import DATASETS, SOURCE_DIRS, published_dir
from scripts.port_corpus import FAMILIES, SOURCES, FamilySpec, family_dir

# Hand-adapted notations (DATASET D11): `corpus-adapted/<source>/<family>/` holds `notations.hlpl` (the phase-2
# modules, intentions, and activations), its `.langium` grammars, and `ADAPTED.md` (provenance); the phase-2
# family is the phase-1 family plus these files instead of the generated notations.

# Global notation features (Q17)
NOTATION = "Notation"
GRAPHICAL = "GraphicalCore"
TEXTUAL = "TextualCore"
IDENTIFIERS = "IdentifierNames"
QUOTED = "QuotedReferences"
NOTATION_FEATURES = (NOTATION, GRAPHICAL, TEXTUAL, IDENTIFIERS, QUOTED)
NOTATION_FACTOR = 10  # {G}, {T}, {G,T} x QuotedReferences only with T (5 choices) x IdentifierNames (2)

# Kinds of generated modules, in output order: prefix, activating notation feature, description
KINDS: dict[str, tuple[str | None, str]] = {
    "gra": (GRAPHICAL, "graphical"),
    "cre": (GRAPHICAL, "creation tool"),
    "txt": (TEXTUAL, "textual"),
    "ids": (IDENTIFIERS, "identifier names"),
    "quo": (QUOTED, "quoted references"),
    "int": (None, "intentions"),
}

# A class whose required attributes are added by k extension modules gets one creation tool per subset of them
# (2^k tools, each active exactly when its subset is); above this k, the tool initializes the base ones only
MAX_EXTENSION_SETS = 4
NAME_LIKE = ("name", "id", "identifier")  # naming attribute, in order of preference (as in phase 1)
SAMPLE_SIZE = 200
SAMPLE_SEED = 2027

# Terminals of the generated grammars: the three lexical ones are always declared; datatypes other than
# EString and EInt are opaque to the analysis and are written with one terminal per datatype kind.
BASE_TERMINALS = (
    "hidden terminal WS: /\\s+/;",
    "terminal ID: /[_a-zA-Z][\\w_]*/;",
    'terminal STRING: /"(\\\\.|[^"\\\\])*"/;',
    "terminal INT returns number: /[0-9]+/;",
)
COMMENT_TERMINAL = "hidden terminal SL_COMMENT: /\\/\\/[^\\n\\r]*/;"
NUMERIC = {
    "EDouble", "EFloat", "EBigDecimal", "ELong", "EShort", "EByte", "EBigInteger", "EDoubleObject",
    "EFloatObject", "ELongObject", "EShortObject", "EByteObject", "EIntegerObject",
}  # fmt: skip
INPUT_DOMAINS = {"EString": "STRING", "EInt": "INT", "EBoolean": "BOOLEAN"}  # graphical input domains


# ----------------------------------------------------------------------------------------------
# Domain model of a phase-1 family
# ----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Feat:
    """A structural feature as the family declares it: ``owner`` is the declaring class (the extended class
    for a feature added by ``extend``), ``module`` the module that contributes it (None: base)."""

    name: str
    owner: str
    module: str | None
    kind: str  # "attr", "ref" (non-containment reference), or "cont" (containment)
    type: str  # class name or datatype name
    lower: int
    upper: int  # -1: unbounded
    literals: tuple[str, ...] = ()  # enumeration literals (attributes of an EEnum type)
    is_enum: bool = False

    @property
    def many(self) -> bool:
        return self.upper != 1

    @property
    def qual(self) -> str:
        return f"{self.owner}.{self.name}"


@dataclass
class Cls:
    name: str
    abstract: bool
    module: str | None
    ancestors: list[str]  # transitive supertypes, most general first
    own: list[Feat] = field(default_factory=list)  # declared and extension features


@dataclass
class Domain:
    family_id: str
    classes: dict[str, Cls]
    modules: list[str]  # domain modules in declaration order (base excluded)
    activation: dict[str, str]  # module -> activation expression text
    features: list[str]  # feature names of the domain feature model
    fm: Any  # Z3 formula of the domain feature model
    act_z3: dict[str, Any]

    def lineage(self, c: str) -> list[str]:
        return [*self.classes[c].ancestors, c]

    def conforms(self, c: str, d: str) -> bool:
        return d in self.lineage(c)

    def feats(self, c: str) -> list[Feat]:
        """Effective features of a class: inherited first, then its own (declaration order)."""
        return [f for a in self.lineage(c) for f in self.classes[a].own]

    def concrete(self) -> list[str]:
        return [n for n, c in self.classes.items() if not c.abstract]

    def subclasses(self, d: str) -> list[str]:
        """Concrete classes conforming to ``d`` (``d`` included if concrete), in declaration order."""
        return [n for n in self.concrete() if self.conforms(n, d)]

    def naming(self, c: str) -> Feat | None:
        attrs = [f for f in self.feats(c) if f.kind == "attr" and not f.many]
        for key in NAME_LIKE:
            for f in attrs:
                if f.name.lower() == key:
                    return f
        return None

    def class_mods(self, c: str) -> set[str | None]:
        return {self.classes[a].module for a in self.lineage(c)}

    def req(self, f: Feat) -> set[str | None]:
        """Modules that must be active for a feature to exist with its type."""
        out = {f.module} | self.class_mods(f.owner)
        if f.kind in ("ref", "cont"):
            out |= self.class_mods(f.type)
        return out

    def all_feats(self) -> list[Feat]:
        return [f for c in self.classes.values() for f in c.own]

    def is_ext(self, f: Feat) -> bool:
        """The feature is added to its owner by another module (`extend`)."""
        return f.module != self.classes[f.owner].module

    def holders(self, c: str) -> list[Feat]:
        """Containments of the family that can hold an instance of ``c``, one per (owner, name, type), as the
        loader counts them when it infers an attachment (none: top level; one: that containment)."""
        out: list[Feat] = []
        for f in self.all_feats():
            if f.kind == "cont" and self.conforms(c, f.type) and not any(
                (g.owner, g.name, g.type) == (f.owner, f.name, f.type) for g in out
            ):
                out.append(f)
        return out


def _attr(g: Feat) -> bool:
    return g.kind == "attr"


def _xref(g: Feat) -> bool:
    return g.kind == "ref"


def _cont_of(dom: Domain, c: str) -> Callable[[Feat], bool]:
    return lambda g: g.kind == "cont" and dom.conforms(c, g.type)


def _ancestors(c: Any) -> list[str]:
    out: list[str] = []

    def walk(k: Any) -> None:
        for s in k.eSuperTypes:
            s = resolve_ecore(s)
            walk(s)
            if s.name not in out:
                out.append(s.name)

    walk(c)
    return out


def _feat(sf: Any, owner: str, module: str | None) -> Feat:
    t = resolve_ecore(sf.eType)
    lower, upper = int(sf.lower), int(sf.upper)
    if isinstance(sf, EReference):
        return Feat(sf.name, owner, module, "cont" if sf.containment else "ref", t.name, lower, upper)
    lits = tuple(lit.name for lit in t.eLiterals) if isinstance(t, EEnum) else ()
    return Feat(sf.name, owner, module, "attr", t.name, lower, upper, lits, isinstance(t, EEnum))


def read_domain(path: Path) -> Domain:
    reg, lfam, meta = load_hlpl_family(path / "family.hlpl")
    del reg
    classes: dict[str, Cls] = {}
    extensions: list[tuple[str, str, list[Any]]] = []
    modules: list[str] = []
    for m in lfam.modules:
        mod = None if m.name == "Base" else m.name
        if mod is not None:
            modules.append(mod)
        for ac in m.abstractContributions:
            if ac.eClass.name == "ClassifierContribution":
                for c in ac.classifiers:
                    if isinstance(c, EClass):
                        classes[c.name] = Cls(c.name, bool(c.abstract or c.interface), mod, _ancestors(c))
                        classes[c.name].own.extend(_feat(sf, c.name, mod) for sf in c.eStructuralFeatures)
            elif ac.eClass.name == "ExtendClass":
                extensions.append((ac.target.name, m.name, list(ac.features)))
    for target, mod, sfs in extensions:
        classes[target].own.extend(_feat(sf, target, mod) for sf in sfs)

    text = (path / "family.hlpl").read_text(encoding="utf-8")
    activation = {m: e.strip() for m, e in re.findall(r"^activate (\w+) when (.+)$", text, re.M)}
    sym: dict[str, Any] = {}
    act_z3 = {
        a.module.name: bexpr_to_z3(a.condition, sym) for a in lfam.activations if a.module.name != "Base"
    }
    return Domain(
        family_id=lfam.name,
        classes=classes,
        modules=modules,
        activation=activation,
        features=sorted(meta["feature_map"]),
        fm=meta["fm_z3"],
        act_z3=act_z3,
    )


# ----------------------------------------------------------------------------------------------
# Feature-model reasoning over module activations
# ----------------------------------------------------------------------------------------------

Mods = tuple[str, ...]  # a minimal conjunction of domain modules, in declaration order
Dnf = tuple[Mods, ...]  # a disjunction of such conjunctions: ((),) is always true, () never
TRUE: Dnf = ((),)


class Logic:
    """Implication and satisfiability of module activations under the domain feature model."""

    def __init__(self, dom: Domain) -> None:
        self.dom = dom
        self.solver = z3.Solver()
        self.solver.add(dom.fm)
        self.order = {m: i for i, m in enumerate(dom.modules)}
        self._cache: dict[tuple[Mods, str | None], bool] = {}
        self._sat_cache: dict[Mods, bool] = {}

    def _sat(self, lits: list[Any]) -> bool:
        return self.solver.check(*lits) == z3.sat

    def sat(self, mods: Mods) -> bool:
        if mods not in self._sat_cache:
            self._sat_cache[mods] = self._sat([self.dom.act_z3[m] for m in mods])
        return self._sat_cache[mods]

    def dnf_z3(self, dnf: Dnf) -> Any:
        return z3.Or(*[z3.And(*[self.dom.act_z3[m] for m in c]) for c in dnf]) if dnf else z3.BoolVal(False)

    def sat_without(self, dnf: Dnf, held: Dnf) -> bool:
        """Some valid configuration satisfies ``dnf`` and not ``held``."""
        return self._sat([self.dnf_z3(dnf), z3.Not(self.dnf_z3(held))])

    def implies(self, mods: Mods, m: str | None) -> bool:
        """FM and every activation of ``mods`` entail the activation of ``m`` (None: the base)."""
        if m is None or m in mods:
            return True
        key = (mods, m)
        if key not in self._cache:
            self._cache[key] = not self._sat([*(self.dom.act_z3[k] for k in mods), z3.Not(self.dom.act_z3[m])])
        return self._cache[key]

    def minimize(self, mods: set[str | None] | Mods) -> Mods:
        """Drop the base and every module entailed by the others (earlier modules are kept)."""
        cur = sorted({m for m in mods if m is not None}, key=lambda m: self.order[m])
        for m in list(reversed(cur)):
            rest = tuple(k for k in cur if k != m)
            if self.implies(rest, m):
                cur.remove(m)
        return tuple(cur)

    def covers(self, mods: Mods, f_req: set[str | None]) -> bool:
        return all(self.implies(mods, m) for m in f_req)

    def covers_all(self, dnf: Dnf, f_req: set[str | None]) -> bool:
        return all(self.covers(c, f_req) for c in dnf)

    def prune(self, conjs: Any) -> Dnf:
        """Canonical disjunction: satisfiable conjunctions, none entailing another one that is kept."""
        cs = sorted({c for c in conjs if self.sat(c)}, key=lambda c: (len(c), [self.order[m] for m in c]))
        out: list[Mods] = []
        for i, c in enumerate(cs):
            if not any(j != i and self.covers(c, set(d)) and (j < i or not self.covers(d, set(c)))
                       for j, d in enumerate(cs)):  # fmt: skip
                out.append(c)
        return tuple(out)

    def and_(self, dnf: Dnf, *extra: set[str | None]) -> Dnf:
        more: set[str | None] = set().union(*extra)
        return self.prune(self.minimize(set(c) | more) for c in dnf)

    def or_(self, *dnfs: Dnf) -> Dnf:
        return self.prune(c for d in dnfs for c in d)

    def product(self, a: Dnf, b: Dnf, *extra: set[str | None]) -> Dnf:
        more: set[str | None] = set().union(*extra)
        return self.prune(self.minimize(set(x) | set(y) | more) for x in a for y in b)


# ----------------------------------------------------------------------------------------------
# Generated notation modules
# ----------------------------------------------------------------------------------------------


def dnf_text(dnf: Dnf) -> str:
    return " | ".join(" & ".join(c) or "base" for c in dnf) if dnf else "never"


@dataclass
class Group:
    kind: str
    dnf: Dnf
    index: int
    name: str
    lines: list[str] = field(default_factory=list)
    rules: list[str] = field(default_factory=list)  # Langium parser rules (textual modules)
    terminals: list[str] = field(default_factory=list)  # extra terminal declarations
    attached: set[str] = field(default_factory=set)  # productions attached in this module
    unless: Dnf = ()  # also requires that this condition does not hold (top-level attachments, DATASET D1)


@dataclass
class Rule:
    name: str  # production name
    cls: str
    mods: Mods  # the conjunction whose features the rule assigns
    feats: list[Feat]
    variant: bool
    dnf: Dnf = ()  # activation (without TextualCore): some attachment of the rule is active
    atts: list[tuple[Feat | None, Dnf]] = field(default_factory=list)  # (containment or None: top level, activation)


@dataclass
class Mapping:
    id: str
    kind: str  # "node" or "edge"
    cls: str
    cont: Feat
    dnf: Dnf
    labels: list[Feat]
    main: bool
    ends: tuple[Feat, Feat] | None = None


class Generator:
    def __init__(self, dom: Domain) -> None:
        self.dom = dom
        self.logic = Logic(dom)
        self.groups: dict[tuple[str, Dnf, int, Dnf], Group] = {}
        # (class, rule modules) -> when a containment can hold the class: its top-level attachment requires the
        # negation (models are forests: an object that no containment holds is top-level; DATASET D1)
        self.top_unless: dict[tuple[str, frozenset[str | None]], Dnf] = {}
        self.log: dict[str, list[str]] = {}  # rule -> generated items (NOTATIONS.md)
        self.notes: list[str] = []  # variants and limitations of this family
        self.mappings: list[Mapping] = []
        self.rules: list[Rule] = []
        self.refedges: list[tuple[str, Feat, Mapping, Mapping, Dnf]] = []
        self.intentions: list[tuple[str, Dnf]] = []
        # what the generated notations cannot do (limits.json): the evaluation matches coverage and
        # initialization findings against these entries (class, feature or None, kind)
        self.limits: list[dict[str, str | None]] = []
        self.cond = self.representability()

    # -- helpers --------------------------------------------------------------------------------

    def group(self, kind: str, dnf: Dnf, index: int = 0, unless: Dnf = ()) -> Group:
        key = (kind, dnf, index, unless)
        if key not in self.groups:
            suffix = "_or_".join("_".join(c) or "Base" for c in dnf)
            if len(suffix) > 60:
                suffix = f"alt{sum(1 for k in self.groups if k[0] == kind)}"
            marker = ("_only" if kind == "cre" else "_top") if unless else ""  # cre: excludes other extensions
            name = f"{kind}_{suffix}" + marker + (f"_{index + 1}" if index else "")
            taken = {g.name for g in self.groups.values()}
            base, n = name, 2
            while name in taken:  # top-level attachments with the same condition and different negations
                name, n = f"{base}{n}", n + 1
            self.groups[key] = Group(kind, dnf, index, name, unless=unless)
        return self.groups[key]

    def limit(self, cls: str, feature: str | None, kind: str) -> None:
        entry = dict(cls=cls, feature=feature, kind=kind)
        if entry not in self.limits:
            self.limits.append(entry)

    def coverage_limits(self) -> None:
        """Classes without a graphical mapping and attributes that no graphical mapping labels: their coverage
        rests on the textual notation (Q21 rules: nodes, two-reference edges, labels of single-valued attributes);
        and classes mapped only inside a containment that are also top-level objects in some products."""
        dom = self.dom
        mapped = {m.cls for m in self.mappings}
        labelled = {(a.owner, a.name) for m in self.mappings for a in m.labels}
        diagrams = self.diagrams()
        tops = {c for c, _ in self.top_unless} | {c for c in self.representable() if not dom.holders(c)}
        for c in dom.concrete():
            if c not in mapped:
                self.limit(c, None, "no_graphical_mapping")
            elif c in tops and c not in diagrams:  # node mappings need a containment: none at top level
                self.limit(c, None, "top_level_object")
            for a in dom.feats(c):
                if a.kind == "attr" and (a.owner, a.name) not in labelled:
                    self.limit(c, a.name, "unlabeled_attribute")

    def note(self, rule: str, item: str) -> None:
        self.log.setdefault(rule, []).append(item)

    def mods_of(self, *sets: set[str | None]) -> Mods | None:
        """Minimal module conjunction of the union of ``sets``; None if it is dead under the FM."""
        mods = self.logic.minimize(set().union(*sets))
        return mods if self.logic.sat(mods) else None

    def present(self, c: str) -> Dnf:
        """When class ``c`` is present (its modules are active)."""
        return self.logic.prune([self.logic.minimize(self.dom.class_mods(c))])

    def resolvable(self, cname: str, f: Feat, want: Callable[[Feat], bool] | None = None) -> bool:
        """HLPL statements and grammars name a feature as `Class.name`. The loader finds a feature the class
        declares or inherits, and otherwise one added by `extend` to the class or a supertype; among
        same-named features added by different modules (DATASET D3, D12), it keeps those whose kind and type
        fit the statement (``want``) and takes the first whose declaring module is active wherever the
        statement's module is, else the first (generated modules add no features, so the loader's preference
        for the statement's own module never applies). Every generated statement on ``f`` lies in a module
        whose activation entails ``f``'s module, which this check takes as the statement's condition."""
        dom = self.dom
        declared = [g for g in dom.feats(cname) if g.name == f.name and not dom.is_ext(g)]
        if declared:
            return declared == [f]
        order = [cname, *reversed(dom.classes[cname].ancestors)]
        cands = [g for o in order for g in dom.classes[o].own if g.name == f.name and dom.is_ext(g)]
        fitting = [g for g in cands if want is None or want(g)] or cands
        if not fitting:
            return False
        stmt: Mods = () if f.module is None else (f.module,)
        entailed = [g for g in fitting if g.module is not None and self.logic.implies(stmt, g.module)]
        return (entailed or fitting)[0] == f

    def ambiguous(self, cname: str, f: Feat) -> None:
        others = sorted({g.module or "base" for g in self.dom.feats(cname) if g.name == f.name and g != f})
        msg = (f"`{f.qual}` ({f.module or 'base'}): another feature of that name and kind is declared or added by "
               f"{', '.join(others) or 'another module'}, and HLPL statements resolve `{cname}.{f.name}` to that "
               "one, so statements on this one are omitted")  # fmt: skip
        if msg not in self.notes:
            self.notes.append(msg)

    # -- structure ------------------------------------------------------------------------------

    def containments(self) -> list[Feat]:
        return [f for f in self.dom.all_feats() if f.kind == "cont"]

    def owner_cond(self, f: Feat) -> Dnf:
        """When an owner of containment ``f`` is present: some concrete class conforming to its owner is."""
        return self.logic.or_(*(self.present(x) for x in self.dom.concrete() if self.dom.conforms(x, f.owner)))

    def placements(self, c: str, k: set[str | None] | Mods) -> list[tuple[Feat | None, Dnf]]:
        """Attachments of a rule for class ``c`` with the features of ``k`` (models are forests): one per
        containment that can hold the class, active when the rule's features, the containment, and an owner are
        present; at top level (None) in the products where no containment can hold the class (DATASET D1: such
        objects are top-level). When some containment can hold it in other products, the top-level attachment
        also requires that none can (``top_unless``)."""
        dom = self.dom
        out: list[tuple[Feat | None, Dnf]] = []
        for f in dom.holders(c):
            if not self.resolvable(f.owner, f, _cont_of(dom, c)):
                self.ambiguous(f.owner, f)
                continue
            adn = self.logic.and_(self.owner_cond(f), set(k), dom.req(f))
            if adn:
                out.append((f, adn))
        top = self.logic.and_(TRUE, set(k))
        if not out:
            if top:
                out.append((None, top))
        elif top:
            held = self.logic.or_(*(a for _, a in out))
            if self.logic.sat_without(top, held):
                out.append((None, top))
                self.top_unless[(c, frozenset(k))] = held
        return out

    def representability(self) -> dict[str, Dnf]:
        """Per concrete class, when a rule for it is attached: a containment that can hold it and an owner are
        present, or, for a class that no containment can hold, the class is (a top-level object)."""
        out: dict[str, Dnf] = {}
        for c in self.dom.concrete():
            base = self.mods_of(self.dom.class_mods(c))
            out[c] = self.logic.or_(*(a for _, a in self.placements(c, base))) if base is not None else ()
        return out

    def representable(self) -> list[str]:
        """Concrete classes that some product can attach."""
        return [c for c in self.dom.concrete() if self.cond[c]]

    def diagrams(self) -> list[str]:
        """Top-level classes that hold others: no containment can hold them, and they have a containment. Such
        an object is the diagram of its contents and the document of their textual blocks (as the root was)."""
        return [c for c in self.representable()
                if not self.dom.holders(c) and any(f.kind == "cont" for f in self.dom.feats(c))]  # fmt: skip

    def is_edge(self, c: str) -> bool:
        fs = self.dom.feats(c)
        refs = [f for f in fs if f.kind == "ref"]
        return len(refs) == 2 and not any(f.many for f in refs) and not any(f.kind == "cont" for f in fs)

    # -- graphical (Q21) ------------------------------------------------------------------------

    def graphical(self) -> None:
        dom = self.dom
        # (class, containment, node|edge), 150% view: every concrete class in every containment that can hold it
        pairs = [(c, f, "edge" if self.is_edge(c) else "node") for f in self.containments() for c in dom.subclasses(f.type)]

        ends_of: dict[str, tuple[Feat, Feat]] = {}
        usable: list[tuple[str, Feat, str]] = []
        for c, f, kind in pairs:
            if not self.resolvable(f.owner, f, _cont_of(dom, c)):
                self.ambiguous(f.owner, f)
                continue
            if kind == "edge":
                r1, r2 = [x for x in dom.feats(c) if x.kind == "ref"]
                if not (self.resolvable(c, r1, _xref) and self.resolvable(c, r2, _xref)):
                    msg = (f"edge class `{c}`: its references `{r1.qual}`, `{r2.qual}` cannot both be named from `{c}` "
                           "in HLPL statements; no edge mapping")  # fmt: skip
                    if msg not in self.notes:
                        self.notes.append(msg)
                    continue
                ends_of[c] = (r1, r2)
            usable.append((c, f, kind))

        # activation of each mapping: its class, containment, owner, and edge references are present
        dnf: dict[tuple[str, Feat, str], Dnf] = {}
        for p in usable:
            c, f, kind = p
            extra = [dom.req(e) for e in ends_of[c]] if kind == "edge" else []
            dnf[p] = self.logic.and_(self.owner_cond(f), dom.class_mods(c), dom.req(f), *extra)

        per_class = Counter((c, k) for c, _, k in usable)
        main: list[Mapping] = []
        for p in usable:
            c, f, kind = p
            if not dnf[p]:
                self.notes.append(f"`{c}` in `{f.qual}`: never drawable under the feature model; no {kind} mapping")
                continue
            base_id = f"{c}_{kind}" if per_class[(c, kind)] == 1 else f"{c}_in_{f.owner}_{f.name}_{kind}"
            attrs = [a for a in dom.feats(c) if a.kind == "attr"]
            labels = [a for a in attrs if self.resolvable(c, a, _attr) and self.logic.covers_all(dnf[p], dom.req(a))]
            for a in attrs:
                if not self.resolvable(c, a, _attr):
                    self.ambiguous(c, a)
            main.append(Mapping(base_id, kind, c, f, dnf[p], labels, True, ends_of.get(c)))
        self.mappings += main

        # Attributes added by `extend` that a main mapping does not label (its activation does not entail the
        # extending module): labels of an extension mapping in the same containment (G6), of the extending
        # module's class when it conforms to the containment's type, else of the mapped class.
        ext: dict[tuple[str, Feat, str, Dnf, tuple[Feat, Feat] | None], list[Feat]] = {}
        for mp in main:
            for o in dom.lineage(mp.cls):
                holder = o if dom.conforms(o, mp.cont.type) else mp.cls
                for a in dom.classes[o].own:
                    if a.kind != "attr" or not dom.is_ext(a) or a in mp.labels or any(
                        a in m.labels for m in main if m.cls == holder and m.cont == mp.cont
                    ):
                        continue
                    if not self.resolvable(holder, a, _attr):
                        self.ambiguous(holder, a)
                        continue
                    if mp.ends is not None and not all(self.resolvable(holder, e, _xref) for e in mp.ends):
                        msg = (f"`{a.qual}`: attribute of a supertype of edge class `{mp.cls}` that does not declare "
                               "the edge's references; no label")  # fmt: skip
                        if msg not in self.notes:
                            self.notes.append(msg)
                        continue
                    extra = [dom.req(e) for e in mp.ends] if mp.ends else []
                    edn = self.logic.and_(self.owner_cond(mp.cont), dom.class_mods(holder), dom.req(mp.cont),
                                          dom.req(a), *extra)  # fmt: skip
                    if not edn:
                        continue
                    key = (holder, mp.cont, mp.kind, edn, mp.ends)
                    if a not in ext.setdefault(key, []):
                        ext[key].append(a)
        for (o, cont, kind, edn, ends), labels in ext.items():
            suffix = "_or_".join("_".join(c) or "Base" for c in edn)
            eid = f"{o}_in_{cont.owner}_{cont.name}_{kind}_ext_{suffix if len(suffix) <= 60 else len(self.mappings)}"
            while any(m.id == eid for m in self.mappings):
                eid += "_"
            self.mappings.append(Mapping(eid, kind, o, cont, edn, labels, False, ends))

        drawn = {m.cls for m in self.mappings if m.kind == "node"}
        for mp in self.mappings:
            self.emit_mapping(mp, nested=any(dom.conforms(x, mp.cont.owner) for x in drawn))
        self.reference_edges()

    def emit_mapping(self, mp: Mapping, nested: bool) -> None:
        dom = self.dom
        g = self.group("gra", mp.dnf)
        props = [f"    label .{a.name}" for a in mp.labels]
        if mp.kind == "node":
            head = [f"  node {mp.id} for {mp.cls} in {mp.cont.qual} {{", "    shape rounded", *props]
            if mp.main:
                head.append("    endpoint")
        else:
            assert mp.ends is not None
            head = [f"  edge {mp.id} for {mp.cls} in {mp.cont.qual} {{",
                    f"    .{mp.ends[0].name} -> .{mp.ends[1].name}", *props]  # fmt: skip
        g.lines += [*head, "  }"]
        where = f"nested in `{mp.cont.owner}`" if nested else f"in the diagram of `{mp.cont.owner}`"
        rule = ("G3 edge class" if mp.kind == "edge" else "G2 nested node" if nested
                else "G1 diagram node") if mp.main else "G6 extension mapping"  # fmt: skip
        self.note(rule, f"`{mp.id}`: {mp.kind} for `{mp.cls}` in `{mp.cont.qual}` ({where}); labels "
                  f"{', '.join(f'`{a.name}`' for a in mp.labels) or 'none'}; module `{g.name}`")  # fmt: skip
        tools: list[str] = []
        if mp.main:
            tools += self.creation_tools(mp, g)
            missing = [r.name for r in dom.feats(mp.cls) if r.kind == "ref" and r.lower >= 1
                       and (mp.ends is None or r not in mp.ends)]  # fmt: skip
            for r in missing:
                self.limit(mp.cls, r, "mandatory_reference")
            if missing:
                self.notes.append(
                    f"`{mp.id}`: the creation tool cannot initialize the mandatory reference(s) "
                    f"{', '.join(f'`{r}`' for r in missing)} (the DSL initializes references only from edge endpoints)"
                )
        for a in mp.labels:
            if a.type in INPUT_DOMAINS and not a.many:
                g.lines.append(f"  edit {mp.id}.{a.name} from input {INPUT_DOMAINS[a.type]}")
                tools.append(f"edit `{a.name}`")
        if mp.main:
            g.lines.append(f"  delete {mp.id}")
            tools.append("delete")
        if tools:
            self.note("G5 tools", f"`{mp.id}`: {', '.join(tools)}")

    def creation_tools(self, mp: Mapping, g: Group) -> list[str]:
        """Creation tools of a main mapping (Q18, G5): the edge's endpoints, the naming attribute, and every
        required single-valued attribute with an input domain. A required attribute added by an extension module
        that the mapping's activation does not entail is initialized by a tool active exactly when that module
        is: one tool per subset of such modules (mutually exclusive, as the running example's guarded edge tool)."""
        dom = self.dom
        base: list[str] = []
        if mp.ends is not None:
            base.append(f".{mp.ends[0].name} -> .{mp.ends[1].name}")
        nm = dom.naming(mp.cls)
        named = nm is not None and nm in mp.labels and nm.type in ("EString", "EInt")
        if named:
            base.append(f".{nm.name} from input {INPUT_DOMAINS[nm.type]}")
        ext: dict[frozenset[str | None], list[str]] = {}
        no_input: list[str] = []
        for a in dom.feats(mp.cls):
            if a.kind != "attr" or a.lower < 1 or (named and a is nm):
                continue
            if a.type not in INPUT_DOMAINS or a.many:
                no_input.append(a.name)
                continue
            if not self.resolvable(mp.cls, a, _attr):
                continue
            init = f".{a.name} from input {INPUT_DOMAINS[a.type]}"
            if self.logic.covers_all(mp.dnf, dom.req(a)):
                base.append(init)
            else:
                ext.setdefault(frozenset(dom.req(a)), []).append(init)
        for n in no_input:
            self.limit(mp.cls, n, "no_input_domain")
        if no_input:
            self.notes.append(f"`{mp.id}`: the creation tool cannot initialize the required attribute(s) "
                              f"{', '.join(f'`{n}`' for n in no_input)} (no input domain)")  # fmt: skip
        if len(ext) > MAX_EXTENSION_SETS:
            for inits in ext.values():
                for i in inits:
                    self.limit(mp.cls, i.split()[0].lstrip("."), "too_many_extensions")
            self.notes.append(f"`{mp.id}`: required attributes of {len(ext)} extension modules; the creation tool "
                              "initializes only those of the mapping's own modules")  # fmt: skip
            ext = {}

        def emit(group: Group, inits: list[str]) -> str:
            body = " ".join(inits)
            group.lines.append(f"  create {mp.id}" + (f" {{ {body} }}" if body else ""))
            return "create" + (f" ({', '.join(inits)})" if inits else "")

        if not ext:
            return [emit(g, base)]
        tools: list[str] = []
        sets = sorted(ext, key=lambda k: sorted(str(m) for m in k))
        for size in range(len(sets) + 1):
            for chosen in combinations(sets, size):
                dnf = self.logic.and_(mp.dnf, *chosen)
                others = tuple(self.logic.minimize(set(k)) for k in sets if k not in chosen)
                if not dnf or (others and not self.logic.sat_without(dnf, others)):
                    continue  # never active: the chosen modules exclude the mapping, or entail another extension
                group = self.group("cre", dnf, unless=others)
                inits = base + [i for k in chosen for i in ext[k]]
                tools.append(emit(group, inits) + f" in `{group.name}`")
        return tools

    def reference_edges(self) -> None:
        dom = self.dom
        nodes = [m for m in self.mappings if m.kind == "node" and m.main]
        for src in nodes:
            for f in dom.feats(src.cls):
                if f.kind != "ref":
                    continue
                targets = [t for t in nodes if dom.conforms(t.cls, f.type)]
                for tgt in targets:
                    if not self.resolvable(f.owner, f, lambda g, t=tgt.cls: g.kind == "ref" and dom.conforms(t, g.type)):
                        self.ambiguous(f.owner, f)
                        continue
                    dnf = self.logic.product(src.dnf, tgt.dnf, dom.req(f))
                    if not dnf:
                        continue
                    rid = f"{src.id}_{f.name}" + (f"_to_{tgt.id}" if len(targets) > 1 else "")
                    g = self.group("gra", dnf)
                    g.lines += [f"  refedge {rid} for {f.qual} {{", f"    {src.id} -> {tgt.id}",
                                "  }", f"  connect {rid}", f"  disconnect {rid}"]  # fmt: skip
                    self.refedges.append((rid, f, src, tgt, dnf))
                    self.note("G4 reference edge", f"`{rid}`: `{f.qual}` from `{src.id}` to `{tgt.id}`, connect and "
                              f"disconnect tools; module `{g.name}`")  # fmt: skip

    # -- textual (Q21) --------------------------------------------------------------------------

    def textual(self) -> None:
        dom = self.dom
        taken = set(dom.classes)
        for c in self.representable():
            base = self.mods_of(dom.class_mods(c))
            if base is None:
                continue
            fs = [f for f in dom.feats(c) if f.kind != "cont"]
            keys: list[Mods] = [base]
            for f in fs:
                if not self.logic.covers(base, dom.req(f)):
                    k = self.mods_of(set(base), dom.req(f))
                    if k is not None and k not in keys:
                        keys.append(k)
            keys += self.combined_keys(c, base, keys[1:], fs)
            for k in keys:
                variant = k != base
                name = c
                if variant:
                    name = f"{c}_{'_'.join(m for m in k if m not in base)}"
                    while name in taken:
                        name += "_"
                    taken.add(name)
                feats = [f for f in fs if self.logic.covers(k, dom.req(f))]
                rule = Rule(name, c, k, feats, variant)
                rule.atts = self.placements(c, k)
                rule.dnf = self.logic.or_(*(a[1] for a in rule.atts))
                if not rule.dnf:
                    self.notes.append(f"rule for `{c}` with the features of {', '.join(k) or 'the base'}: no "
                                      "containment can hold it there; omitted")  # fmt: skip
                    continue
                self.rules.append(rule)
        for r in self.rules:
            self.emit_rule(r)

    def combined_keys(self, c: str, base: Mods, singles: list[Mods], fs: list[Feat]) -> list[Mods]:
        """Rules for combinations of extension modules (T2): a rule per extension key sets only that key's
        features, so when two or more keys each add a required feature, no rule would initialize all of them in
        the products where these keys are active together. One more rule per such combination (as the creation
        tools, up to MAX_EXTENSION_SETS keys; a limit beyond)."""
        dom = self.dom
        required = [k for k in singles
                    if any(f.lower >= 1 and self.logic.covers(k, dom.req(f)) and not self.logic.covers(base, dom.req(f))
                           for f in fs)]  # fmt: skip
        if len(required) < 2:
            return []
        if len(required) > MAX_EXTENSION_SETS:
            for k in required:
                for f in fs:
                    if f.lower >= 1 and self.logic.covers(k, dom.req(f)) and not self.logic.covers(base, dom.req(f)):
                        self.limit(c, f.name, "too_many_extensions")
            self.notes.append(f"`{c}`: required features of {len(required)} extension modules; no textual rule "
                              "for their combinations")  # fmt: skip
            return []
        out: list[Mods] = []
        for size in range(2, len(required) + 1):
            for chosen in combinations(required, size):
                k = self.mods_of(*(set(x) for x in chosen))
                if k is not None and k not in singles and k not in out:
                    out.append(k)
        return out

    def terminal(self, f: Feat) -> tuple[str, str | None]:
        if f.type == "EString":
            return "STRING", None
        if f.type in ("EInt", "EInteger"):
            return "INT", None
        if f.type in ("EBoolean", "EBooleanObject"):
            return "BOOLEAN", "terminal BOOLEAN returns boolean: /(true|false)/;"
        if f.type in NUMERIC:
            return "NUMBER", "terminal NUMBER returns number: /-?[0-9]+(\\.[0-9]+)?/;"
        if f.type in ("EChar", "ECharacterObject"):
            return "CHAR", "terminal CHAR: /'[^']'/;"
        if f.type == "EDate":
            return "DATE", "terminal DATE: /[0-9]{4}-[0-9]{2}-[0-9]{2}/;"
        if f.is_enum and f.literals:
            name = f"{f.type.upper()}_LITERAL"
            return name, f"terminal {name}: /({'|'.join(f.literals)})/;"
        return "VALUE", "terminal VALUE: /[^\\s{},;]+/;"

    def emit_rule(self, r: Rule) -> None:
        dom = self.dom
        g = self.group("txt", r.dnf)
        nm = dom.naming(r.cls)
        kw = r.name[0].lower() + r.name[1:]
        parts = [f"'{kw}'"]
        if nm is not None and nm in r.feats:
            tname, decl = ("ID", None) if nm.type == "EString" else self.terminal(nm)
            parts.append(f"{nm.name}={tname}")
            if decl and decl not in g.terminals:
                g.terminals.append(decl)
        parts.append("'{'")
        sites: list[Feat] = []
        for f in r.feats:
            if f is nm:
                continue
            if f.kind == "ref":
                one = f"[{f.type}:ID]"
                item = (f"'{f.name}' {f.name}+={one} (',' {f.name}+={one})*" if f.many
                        else f"'{f.name}' {f.name}={one}")  # fmt: skip
                sites.append(f)
            else:
                tname, decl = self.terminal(f)
                if decl and decl not in g.terminals:
                    g.terminals.append(decl)
                item = (f"'{f.name}' {f.name}+={tname} (',' {f.name}+={tname})*" if f.many
                        else f"'{f.name}' {f.name}={tname}")  # fmt: skip
            parts.append(item if f.lower >= 1 else f"({item})?")
        parts.append("'}'")
        g.rules.append(f"{r.name} returns {r.cls}: {' '.join(parts)};")
        self.note("T2 extension rule" if r.variant else "T1 rule",
                  f"`{r.name}` for `{r.cls}` in `{g.name}.langium`: "
                  f"{', '.join(f'`{f.name}`' for f in r.feats) or 'no features'}")  # fmt: skip

        # attachments: inferred by the loader when it is the only one and matches the containments of the family
        # that can hold the class (none: top level; one: that containment); explicit otherwise
        holders = dom.holders(r.cls)
        (f0, _), *more = r.atts
        if not more and ((f0 is None and not holders) or (f0 is not None and holders == [f0])):
            where = "at top level" if f0 is None else f"to `{f0.qual}`"
            self.note("T3 attachment", f"`{r.name}` {where}, inferred; module `{g.name}`")
        else:
            for f, adn in r.atts:
                unless = self.top_unless.get((r.cls, frozenset(r.mods)), ()) if f is None else ()
                idx = 0
                while r.name in self.group("txt", adn, idx, unless).attached:
                    idx += 1
                ag = self.group("txt", adn, idx, unless)
                ag.attached.add(r.name)
                ag.lines.append(f"  attach {r.name} " + ("at top level" if f is None else f"to {f.qual}"))
                where = "at top level" if f is None else f"to `{f.qual}`"
                if unless:
                    where += " where no containment can hold it"
                self.note("T3 attachment", f"`{r.name}` {where}, explicit ({len(holders)} containments can hold "
                          f"`{r.cls}`); module `{ag.name}`")  # fmt: skip

        # scopes of the textual cross-references (global), named by the target's naming attribute: implicit for
        # an attribute `name` the target declares or inherits, explicit otherwise
        for f in sites:
            tn = dom.naming(f.type)
            if tn is None:
                self.notes.append(f"`{r.name}.{f.name}`: target `{f.type}` has no naming attribute; no scope binding")
                continue
            if not self.resolvable(tn.owner, tn, _attr):
                self.ambiguous(tn.owner, tn)
                continue
            if tn.name == "name" and not dom.is_ext(tn):
                self.note("T4 cross-reference", f"`{r.name}.{f.name}` = `[{f.type}:ID]`"
                          f"{' (separated list)' if f.many else ''}, implicit scope named by `{tn.qual}`")  # fmt: skip
            else:
                sdn = self.logic.and_(r.dnf, dom.req(tn))
                if not sdn:
                    continue
                sg = self.group("txt", sdn)
                sg.lines.append(f"  scope {r.name}.{f.name} named by {tn.qual}")
                self.note("T4 cross-reference", f"`{r.name}.{f.name}` = `[{f.type}:ID]`"
                          f"{' (separated list)' if f.many else ''}, explicit scope named by `{tn.qual}`; "
                          f"module `{sg.name}`")  # fmt: skip
            qg = self.group("quo", r.dnf)
            qg.lines.append(f"  replace terminal {r.name}.{f.name} with STRING")
            self.note("L2 quoted references", f"`{r.name}.{f.name}` with `STRING`; module `{qg.name}`")

    # -- lexical refinement and intentions (Q17, Q18) -------------------------------------------

    def identifier_names(self) -> None:
        seen: list[Feat] = []
        for c in self.dom.concrete():
            nm = self.dom.naming(c)
            if nm is None or nm.type != "EString" or nm in seen:
                continue
            seen.append(nm)
            if not self.resolvable(nm.owner, nm, _attr):
                self.ambiguous(nm.owner, nm)
                continue
            mods = self.mods_of(self.dom.req(nm))
            if mods is None:
                continue
            g = self.group("ids", (mods,))
            g.lines.append(f"  lexical {nm.qual} is ID")
            self.note("L1 identifier names", f"`lexical {nm.qual} is ID`; module `{g.name}`")

    def intents(self) -> None:
        dom = self.dom
        diagrams = self.diagrams()
        for c in self.representable():
            if c not in diagrams:
                self.add_intention(f"represent {c}", self.cond[c], "I1 coverage")
        refs: list[Feat] = []
        for r in self.rules:
            for f in r.feats:
                if f.kind == "ref" and f not in refs:
                    refs.append(f)
        for f in refs:
            if not self.resolvable(f.owner, f, _xref):
                self.ambiguous(f.owner, f)
                continue
            mods = self.mods_of(dom.req(f))  # the reference and its target class are present
            if mods is not None:
                self.add_intention(f"address {f.qual} at every site", (mods,), "I2 addressability")
        # one intention per class and activation of its creation tools (where a creation tool exists)
        created: list[tuple[str, Dnf]] = []
        for mp in self.mappings:
            if mp.main and (mp.cls, mp.dnf) not in created:
                created.append((mp.cls, mp.dnf))
                self.add_intention(f"initialize {mp.cls} by at least one operation", mp.dnf, "I3 initialization")

    def add_intention(self, stmt: str, dnf: Dnf, rule: str) -> None:
        self.intentions.append((stmt, dnf))
        where = "top level" if dnf == TRUE else f"module `{self.group('int', dnf).name}`"
        self.note(rule, f"`{stmt}` ({where})")

    # -- output ---------------------------------------------------------------------------------

    def run(self) -> None:
        self.graphical()
        self.coverage_limits()
        self.textual()
        self.identifier_names()
        self.intents()
        for stmt, dnf in self.intentions:
            if dnf != TRUE:
                self.group("int", dnf).lines.append(f"  {stmt}")
        dom = self.dom
        diagrams = self.diagrams()
        if diagrams:
            self.notes.append(
                f"diagram classes {', '.join(f'`{c}`' for c in diagrams)}: no containment can hold them and they hold "
                "others, so they are top-level objects (models are forests), the diagram of their contents, and "
                "textual blocks attached at top level; no graphical mapping and no coverage intention (their "
                "attributes and references are represented textually only)"
            )
        top = [c for c in self.representable() if not dom.holders(c) and c not in diagrams]
        if top:
            self.notes.append(
                f"no containment can hold {', '.join(f'`{c}`' for c in top)}: top-level objects only (models are "
                "forests), so textual rules attached at top level, no graphical mapping (node mappings need a "
                "containment), and a coverage intention that graphical-only products fail"
            )
        excluded = [c for c in dom.concrete() if c not in self.representable()]
        if excluded:
            self.notes.append(
                f"never attachable: {', '.join(f'`{c}`' for c in excluded)}; no notation and no coverage intention"
            )
        partial = [f"`{c}` ({dnf_text(self.cond[c])})" for c in self.representable()
                   if self.cond[c] != self.present(c)]  # fmt: skip
        if partial:
            self.notes.append(
                "present in more products than a containment can hold it in (it could be a top-level object there, "
                "but the generated rules attach it only to its containments); its notations and coverage intention "
                f"are active only where a containment can hold it: {', '.join(partial)}"
            )
        drawn = {m.cls for m in self.mappings}
        undrawn = [c for c in self.representable() if dom.holders(c) and c not in drawn]
        if undrawn:
            self.notes.append(f"no graphical mapping: {', '.join(f'`{c}`' for c in undrawn)}")

    def sorted_groups(self) -> list[Group]:
        order = list(KINDS)
        return sorted(self.groups.values(), key=lambda g: order.index(g.kind))

    def activation(self, g: Group) -> str:
        core = KINDS[g.kind][0]

        def conj(c: Mods) -> str:
            acts = [a if re.fullmatch(r"\w+", a) else f"({a})" for a in (self.dom.activation[m] for m in c)]
            return " & ".join(acts)

        def disj(dnf: Dnf) -> str:
            alts = [conj(c) for c in dnf]
            return alts[0] if len(alts) == 1 else "(" + " | ".join(f"({a})" if " " in a else a for a in alts) + ")"

        terms = [core] if core else []
        if g.dnf != TRUE:
            terms.append(disj(g.dnf))
        if g.unless:
            inner = disj(g.unless)
            terms.append(f"!{inner}" if len(g.unless) > 1 or re.fullmatch(r"\w+", inner) else f"!({inner})")
        return " & ".join(terms) if terms else "true"


# ----------------------------------------------------------------------------------------------
# Rendering
# ----------------------------------------------------------------------------------------------


def extend_uvl(text: str, domain_features: list[str]) -> str:
    clash = [f for f in NOTATION_FEATURES if f in domain_features]
    if clash:
        raise ValueError(f"notation feature names clash with domain features: {clash}")
    lines = text.rstrip("\n").split("\n")
    head = ["// Phase 2 (scripts/generate_notations.py): the phase-1 feature model plus the global notation features."]
    cut = next((i for i, ln in enumerate(lines) if ln.strip() == "constraints"), len(lines))
    tree, rest = lines[:cut], lines[cut:]
    while tree and not tree[-1].strip():
        tree.pop()
    notation = [
        "        mandatory",
        f"            {NOTATION} {{abstract}}",
        "                or",
        f"                    {GRAPHICAL}",
        f"                    {TEXTUAL}",
        "                optional",
        f"                    {IDENTIFIERS}",
        f"                    {QUOTED}",
    ]
    constraint = f"    {QUOTED} => {TEXTUAL}"
    if rest:
        rest = [*rest, constraint]
    else:
        rest = ["constraints", constraint]
    return "\n".join([*head, *tree, *notation, "", *rest]) + "\n"


def render_grammar(dom: Domain, g: Group) -> str:
    lines = [f"grammar {dom.family_id}_{g.name}", *g.rules, *BASE_TERMINALS, *g.terminals, COMMENT_TERMINAL]
    return "\n".join(lines) + "\n"


def render_hlpl(phase1: str, gen: Generator) -> dict[str, str]:
    files: dict[str, str] = {}
    out = [
        "// Phase 2, generated by scripts/generate_notations.py; do not edit. The phase-1 family (below, unchanged)",
        "// plus default notations and design intentions (rules: NOTATIONS.md).",
        phase1.rstrip("\n"),
        "",
        "// ---- phase 2: default design intentions of the base (Q18) ----",
    ]
    out += [stmt for stmt, dnf in gen.intentions if dnf == TRUE]
    acts: list[str] = []
    for g in gen.sorted_groups():
        if not g.lines and not g.rules:
            continue
        out += ["", f"// {KINDS[g.kind][1]} module (domain modules: {dnf_text(g.dnf)})", f"module {g.name} {{"]
        if g.rules:
            gfile = f"{g.name}.langium"
            files[gfile] = render_grammar(gen.dom, g)
            out.append(f'  grammar "{gfile}"')
        out += g.lines
        out.append("}")
        acts.append(f"activate {g.name} when {gen.activation(g)}")
    out += ["", *acts]
    files["family.hlpl"] = "\n".join(out) + "\n"
    return files


RULES_TEXT = {
    "N1": "Notation features (Q17): abstract `Notation` under the feature model's root, or-group {`GraphicalCore`, `TextualCore`}, "
    "optional `IdentifierNames` and `QuotedReferences`, constraint `QuotedReferences => TextualCore`.",
    "G1 diagram node": "Q21 for forests: a concrete class that is not an edge class is a node in every containment that can "
    "hold it (labels: every attribute present whenever the mapping is; `endpoint`); here the containment's owner is not "
    "drawn, so its diagram shows the node.",
    "G2 nested node": "Q21: as G1, for a containment whose owner is drawn as a node.",
    "G3 edge class": "Q21: a concrete class with exactly two cross-references, both single-valued, and no containment is "
    "an edge (source: first reference, target: second) in every containment that can hold it.",
    "G4 reference edge": "Q21: every cross-reference from a node class to a node class is a reference edge, with connect "
    "and disconnect tools; a reference edge joins two node mappings, so there is one per pair of node mappings whose "
    "classes conform to the reference's owner and target.",
    "G5 tools": "Q21: node and edge creation tools initialize the naming attribute from input and the edge's two references "
    "from the endpoints; edit tools for every label with an input domain; delete tools.",
    "G6 extension mapping": "Variant (no DSL construct adds labels to another module's mapping): attributes contributed by a "
    "module that the mapping's activation does not entail are labels of an extra mapping of the same class and "
    "containment in that module (edit tools only).",
    "T1 rule": "Q21: one rule `'keyword' name=ID '{' ... '}'` per concrete class that some product can attach: attributes "
    "`'a' a=TERMINAL`, single references `'r' r=[T:ID]`, multi-valued `'r' r+=[T:ID] (',' r+=[T:ID])*`, optional "
    "items in `(...)?`; opaque datatypes use terminal rules.",
    "T2 extension rule": "Variant (a production is all-or-nothing): features contributed by a module that the class's "
    "activation does not entail yield one more rule for the class in that module, with every feature present "
    "whenever that module is active.",
    "T3 attachment": "Variant of nested blocks (the analyzers reach productions only through attachments): every rule is "
    "attached to each containment that can hold its class, and at top level in the products where none can (models "
    "are forests: such an object is top-level, DATASET D1; when a containment can hold the class in other products, "
    "the top-level attachment's module also requires that none can, `..._top`). The "
    "loader infers the attachment when exactly one containment of the family, or none, can hold the class, so the "
    "statement is written only otherwise (`attach C to Owner.cont`, `attach C at top level`; a second attachment of "
    "the same rule with the same activation goes to a module suffixed `_2`, since the loader names attachments by "
    "module and rule).",
    "T4 cross-reference": "Q21: every textual cross-reference is scoped globally and named by the target's naming "
    "attribute: implicitly for an attribute `name` that the target declares or inherits, by `scope R.f named by T.a` "
    "otherwise.",
    "L1 identifier names": "Q17: `IdentifierNames` restricts every string naming attribute to identifiers; the "
    "restriction also narrows the inputs of the tools that set the attribute (creation and edit tools read identifiers).",
    "L2 quoted references": "Q17: `QuotedReferences` writes every textual cross-reference as a quoted string.",
    "I1 coverage": "Q18: every concrete class is represented wherever a rule for it is attached, except diagram "
    "classes (top-level classes that hold others, the former root's role).",
    "I2 addressability": "Q18: every textual cross-reference is addressable at every site (`at every site`).",
    "I3 initialization": "Q18: every class with a creation tool can be constructed with its mandatory features "
    "(`by at least one operation`).",
}


def render_notations_md(spec: FamilySpec, gen: Generator, domain_configs: int) -> str:
    src = SOURCES[spec.source]
    dom = gen.dom
    counts = Counter(g.kind for g in gen.groups.values() if g.lines or g.rules)
    out = [
        f"# {src.label} {spec.label}: generated notations (corpus phase 2)",
        "",
        "Generated by `scripts/generate_notations.py` from the phase-1 family "
        f"`corpus/{spec.source}/{spec.label}/` (copied unchanged: `base.ecore`, `ext_*.ecore`, `PROVENANCE.md`; "
        "`family.hlpl` and `family.uvl` extended). Rules: `corpus-notations/README.md`; decisions Q17, Q18, Q21.",
        "",
        f"- Domain modules: {len(dom.modules)}; configurations: {domain_configs} (domain) x "
        f"{NOTATION_FACTOR} (notation) = {domain_configs * NOTATION_FACTOR}.",
        f"- Generated modules: {counts['gra']} graphical, {counts['txt']} textual, {counts['ids']} identifier-names, "
        f"{counts['quo']} quoted-references, {counts['int']} intention modules "
        f"(+ {sum(1 for _, d in gen.intentions if d == TRUE)} top-level intentions).",
        f"- Graphical: {sum(1 for m in gen.mappings if m.main and m.kind == 'node')} node mappings, "
        f"{sum(1 for m in gen.mappings if m.main and m.kind == 'edge')} edge mappings, "
        f"{sum(1 for m in gen.mappings if not m.main)} extension mappings, {len(gen.refedges)} reference edges.",
        f"- Textual: {sum(1 for r in gen.rules if not r.variant)} rules, {sum(1 for r in gen.rules if r.variant)} "
        "extension rules.",
        "- A generated module is active when its notation feature is selected and its domain condition holds "
        "(see the README: the classes and features it uses are present and, for containment-dependent elements, "
        "a containment can hold the class); intention modules depend on the domain only.",
        "",
        "## Notation features",
        "",
        RULES_TEXT["N1"],
    ]
    for rule in RULES_TEXT:
        if rule == "N1":
            continue
        items = gen.log.get(rule, [])
        out += ["", f"## {rule}", "", RULES_TEXT[rule], ""]
        out += [f"- {i}" for i in items] if items else ["- none"]
    out += ["", "## Variants and limitations of this family", ""]
    out += [f"- {n}" for n in gen.notes] if gen.notes else ["- none"]
    return "\n".join(out) + "\n"


def domain_configurations(spec: FamilySpec) -> int:
    readme = (DATASETS / "PORT.md").read_text(encoding="utf-8")
    src = SOURCES[spec.source].label
    for line in readme.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 6 and cells[0] == src and cells[1].startswith(f"[{spec.label}]"):
            return int(cells[5])
    raise ValueError(f"no configuration count for {spec.source}/{spec.label} in datasets/PORT.md")


def out_dir(spec: FamilySpec) -> Path:
    return published_dir(spec.source, spec.label) / "family"


def adapted_dir(spec: FamilySpec) -> Path:
    return published_dir(spec.source, spec.label) / "adapted"


def is_adapted(spec: FamilySpec) -> bool:
    return (adapted_dir(spec) / "notations.hlpl").is_file()


def generate_adapted(spec: FamilySpec) -> tuple[dict[str, str], Domain, int]:
    """Phase-2 family with the hand-adapted notations of ``<dataset>/<family>/adapted/`` (DATASET D11)."""
    src, ad = family_dir(spec), adapted_dir(spec)
    dom = read_domain(src)
    phase1 = (src / "family.hlpl").read_text(encoding="utf-8")
    notations = (ad / "notations.hlpl").read_text(encoding="utf-8")
    files = {
        "family.hlpl": "\n".join([
            "// Phase 2, written by scripts/generate_notations.py; do not edit. The phase-1 family (below, unchanged)",
            f"// plus the hand-adapted notations and design intentions of corpus-adapted/{spec.source}/{spec.label}/",
            "// (provenance: NOTATIONS.md).",
            phase1.rstrip("\n"),
            "",
            "// ---- phase 2: hand-adapted notations (corpus-adapted/.../notations.hlpl) ----",
            notations.rstrip("\n"),
        ]) + "\n",
        "family.uvl": extend_uvl((src / "family.uvl").read_text(encoding="utf-8"), dom.features),
    }
    for p in sorted(src.iterdir()):
        if p.suffix == ".ecore" or p.name == "PROVENANCE.md":
            files[p.name] = p.read_text(encoding="utf-8")
    for p in sorted(ad.glob("*.langium")):
        files[p.name] = p.read_text(encoding="utf-8")
    n = domain_configurations(spec)
    files["NOTATIONS.md"] = (ad / "ADAPTED.md").read_text(encoding="utf-8")
    files["limits.json"] = (ad / "limits.json").read_text(encoding="utf-8")  # adaptation deviations, by hand
    return files, dom, n


def generate(spec: FamilySpec) -> tuple[dict[str, str], Generator, int]:
    src = family_dir(spec)
    gen = Generator(read_domain(src))
    gen.run()
    files = render_hlpl((src / "family.hlpl").read_text(encoding="utf-8"), gen)
    files["family.uvl"] = extend_uvl((src / "family.uvl").read_text(encoding="utf-8"), gen.dom.features)
    for p in sorted(src.iterdir()):
        if p.suffix == ".ecore" or p.name == "PROVENANCE.md":
            files[p.name] = p.read_text(encoding="utf-8")
    n = domain_configurations(spec)
    files["NOTATIONS.md"] = render_notations_md(spec, gen, n)
    files["limits.json"] = json.dumps([{"class": e["cls"], "feature": e["feature"], "kind": e["kind"]} for e in gen.limits],
                                      indent=1) + "\n"
    return files, gen, n


def write_family(spec: FamilySpec, files: dict[str, str]) -> None:
    d = out_dir(spec)
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    for name, text in files.items():
        (d / name).write_text(text, encoding="utf-8", newline="\n")


README_HEAD = """# Published language product lines with generated notations (corpus phase 2)

The 28 published families of `datasets/D1`–`D5` (phase 1: abstract syntax, feature model, modules), each extended
with global notation features, default graphical and textual notations, the lexical notation modules, and
default design intentions, all produced by fixed rules (decisions Q17, Q18, Q21; listed below). Each family directory is self-contained: the phase-1 files
(`base.ecore`, `ext_*.ecore`, `PROVENANCE.md` unchanged; `family.hlpl` and `family.uvl` extended), one
`.langium` grammar per textual module, and `NOTATIONS.md`, which lists what every rule generated and the
family's variants and limitations.

Regenerate (deterministic) from the `port/` folders:

```
uv run python -m scripts.generate_notations          # from hybridlpl/analyzer
uv run python -m scripts.generate_notations --check  # also compare both analyzers on a sample
```

Checked by `tests/test_generated_notations.py`: every family is in sync with the generator, loads,
lifts, derives products, and the product and symbolic analyses agree on every configuration (when there
are at most 200) or on a fixed seeded sample of 200 configurations.

## Rules

Module activation: every generated element depends on the domain modules that declare the classes and
features it uses. Its module is active when its notation feature (`GraphicalCore`, `TextualCore`,
`IdentifierNames`, `QuotedReferences`) is selected and its domain condition holds: the conjunction of those
modules' activations (modules entailed by others under the feature model are dropped) and, for mappings,
rules, attachments, scopes, quoted references, and coverage intentions, the condition under which the
class can be attached: the disjunction, over the containments that can hold it, of the containment's
modules and the presence of a class conforming to its owner; for a class that no containment can hold,
its presence (models are forests: it is a top-level object). Without this condition, a rule would be
active in products where its attachment is ill-typed (a structural error), and a class present in a
product without a rule for it would still be required to be represented. Intention modules depend on the
domain only; intentions that always apply are top-level statements. Elements with the same condition share a
module, named after the condition (`alt<n>` when the name would be too long).

Five families use hand-adapted notations instead (DATASET D11): Capone-CS PetriNets, StateMachines,
Networking, and Factories, and Merlin-A ProcessModelling. Their notation modules, grammars, and intentions are
written by hand in `corpus-adapted/<source>/<family>/` (based on the published or public notations listed in
each family's `NOTATIONS.md`, which records their provenance) and copied here unchanged; the notation
features and the intention rules I1-I3 are the same as for the generated families.

"""

README_DEVIATIONS = """
## Rules not expressible as stated, and the variants used

- **Nested containment blocks (Q21).** The grammar importer turns `children+=Child` into a containment
  assignment, but both analyzers reach productions only from attachments and rule calls, so a nested rule
  would be unreachable (a structural error). Every rule is instead attached to each containment that can
  hold its class, or at top level when none can; the statement is inferred when unambiguous (T3).
- **Datatype rules (Q21).** Langium datatype rules (parser rules returning a primitive) are rejected by the
  grammar importer, which requires every parser rule to return a domain class. Attributes of datatypes
  other than `EString` and `EInt` therefore use terminal rules (`BOOLEAN`, `NUMBER`, `CHAR`, `DATE`, one
  `<ENUM>_LITERAL` per enumeration, `VALUE` otherwise); the analysis treats both alike (an opaque datatype
  accepts any terminal).
- **Features added by modules.** A production and a mapping belong to one module, and the DSL cannot add
  assignments or labels to another module's production or mapping. Features contributed by a module whose
  activation the class's activation does not entail therefore yield an extension rule for the class in
  that module (T2: a complete rule, with every feature present whenever that module is), and an extension
  mapping that labels them (G6).
- **Mandatory references of nodes (Q21).** Creation tools initialize references only from edge endpoints,
  so node creation tools initialize only the naming attribute; each such case is listed in the family's
  `NOTATIONS.md`.
- **Top-level classes (Q18).** Models are forests: a class that no containment can hold is a top-level
  object, with a textual rule attached at top level (inferred) and no graphical mapping, since node
  mappings need a containment. A top-level class that holds others is a diagram class (the role of the
  former root: the diagram of its contents) and has no coverage intention. Several published metamodels
  keep their elements as resource contents referenced by non-containment references (e.g., Capone-pl and
  MERLIN Automata, MERLIN GPL, ComponentLang); these classes are now represented textually, and their
  coverage intentions fail in graphical-only products. A class that a containment holds only in some products
  (e.g., Automata `State` and `Transition`, held by `HierarchicalState` only with `Hierarchical`) is top-level
  in the others: its rule is also attached at top level, in a module (`..._top`) whose activation requires
  that no containment can hold it (DATASET D1).

## Prototype and analyzer limitations hit (recorded, not fixed)

Observed with the prototype as of 2026-12-10; `scripts.generate_notations --check` reports the current state.

- **Naming features in HLPL statements.** `Class.feature` finds a feature added by `extend` to the class or
  a supertype; among same-named features added by alternative modules (DATASET D12: Capone-CS Factories
  `Machine.inps`, PetriNets `Place.tokens`, `Transition.inPlaces`/`outPlaces`; DATASET D3: the exclusive
  declarations that emulate MERLIN cardinality modifiers, e.g., `Transition.ins`), the statement's kind and
  type select one (containment of the mapped class, attribute, cross-reference to the target class), and then
  the one whose declaring module is active wherever the statement's module is, so both modules get their
  notation. A statement that cannot tell two such features apart (same kind and type, and no declaring
  module entailed) names the first; the generator omits statements on the other one (listed per family).
- **Domain inconsistencies of the sources.** In MERLIN GPL (`Edge` whose supertype `Neighbor` is absent) and
  Merlin-A ClassDiagrams (`Association.methods` whose target `Method` is absent), both analyses report a
  structural error on the affected configurations (the generated notations do not use these elements).
  In MERLIN RoleBasedModelling, `RoleType` and `RoleGroup` inherit two `name` attributes (`NamedElement.name`
  and the `AbstractRole.name` added in phase 1), so no statement can name either one, and their coverage and
  initialization intentions fail in every product.

## Families

`G` node/edge/extension mappings and reference edges; `T` rules/extension rules; modules: graphical,
textual, identifier-names, quoted-references, intention modules; intentions: represent/addressability/
initialization.

| Source | Family | Domain configs | Configs | Modules (G/T/L/Q/I) | G | T | Intentions | Notes |
|---|---|---|---|---|---|---|---|---|
"""


def readme_row(spec: FamilySpec, gen: Generator, n: int) -> str:
    counts = Counter(g.kind for g in gen.groups.values() if g.lines or g.rules)
    nodes = sum(1 for m in gen.mappings if m.main and m.kind == "node")
    edges = sum(1 for m in gen.mappings if m.main and m.kind == "edge")
    ext = sum(1 for m in gen.mappings if not m.main)
    rules = sum(1 for r in gen.rules if not r.variant)
    variants = sum(1 for r in gen.rules if r.variant)
    kinds = Counter(s.split()[0] for s, _ in gen.intentions)
    return (
        f"| {SOURCES[spec.source].label} | [{spec.label}]({SOURCE_DIRS[spec.source]}/{spec.label}/family/NOTATIONS.md) | {n} | "
        f"{n * NOTATION_FACTOR} | {counts['gra']}/{counts['txt']}/{counts['ids']}/{counts['quo']}/{counts['int']} | "
        f"{nodes}/{edges}/{ext}, {len(gen.refedges)} | {rules}/{variants} | "
        f"{kinds['represent']}/{kinds['address']}/{kinds['initialize']} | {len(gen.notes)} |"
    )


def render_readme(rows: list[str]) -> str:
    rules = "\n".join(f"- **{k}.** {v}" for k, v in RULES_TEXT.items())
    return README_HEAD + rules + "\n" + README_DEVIATIONS + "\n".join(rows) + "\n\n`Notes`: number of variants and " \
        "limitations listed in the family's `NOTATIONS.md`; `adapted`: hand-adapted notations (DATASET D11; " \
        "`<dataset>/<family>/adapted/`, provenance in the family's `NOTATIONS.md`), counted from the statements " \
        "(`-`: no extension mappings or rules are distinguished).\n"


def adapted_row(spec: FamilySpec, files: dict[str, str], n: int) -> str:
    """README row of a hand-adapted family, counted from its notation statements and grammars."""
    text = files["family.hlpl"].split("// ---- phase 2: hand-adapted notations", 1)[1]
    mods = Counter(m[:3] for m in re.findall(r"^module (\w+)", text, re.M))
    nodes, edges = len(re.findall(r"^\s*node \w+", text, re.M)), len(re.findall(r"^\s*edge \w+", text, re.M))
    refedges = len(re.findall(r"^\s*refedge \w+", text, re.M))
    rules = sum(len(re.findall(r"^\w+ returns \w+", v, re.M)) for k, v in files.items() if k.endswith(".langium"))
    kinds = Counter(m for m in re.findall(r"^\s*(represent|address|initialize)\b", text, re.M))
    return (
        f"| {SOURCES[spec.source].label} | [{spec.label}]({SOURCE_DIRS[spec.source]}/{spec.label}/family/NOTATIONS.md) | {n} | "
        f"{n * NOTATION_FACTOR} | {mods['gra']}/{mods['txt']}/{mods['ids']}/{mods['quo']}/{mods['int']} | "
        f"{nodes}/{edges}/-, {refedges} | {rules}/- | "
        f"{kinds['represent']}/{kinds['address']}/{kinds['initialize']} | adapted |"
    )


def generate_all(write: bool = True) -> dict[tuple[str, str], dict[str, str]]:
    out: dict[tuple[str, str], dict[str, str]] = {}
    rows: list[str] = []
    for spec in FAMILIES:
        if is_adapted(spec):
            files, _, n = generate_adapted(spec)
            out[(spec.source, spec.label)] = files
            rows.append(adapted_row(spec, files, n))
            if write:
                write_family(spec, files)
            continue
        files, gen, n = generate(spec)
        out[(spec.source, spec.label)] = files
        rows.append(readme_row(spec, gen, n))
        if write:
            write_family(spec, files)
    readme = render_readme(rows)
    out[("", "README")] = {"README.md": readme}
    if write:
        (DATASETS / "NOTATIONS.md").write_text(readme, encoding="utf-8", newline="\n")
    return out


# ----------------------------------------------------------------------------------------------
# Analyzer agreement on a sample of configurations
# ----------------------------------------------------------------------------------------------


def sample_configurations(path: Path, fm: Any, features: list[str], n: int = SAMPLE_SIZE,
                          seed: int = SAMPLE_SEED) -> tuple[list[dict[str, bool]], bool]:  # fmt: skip
    """All configurations when there are at most ``n``; otherwise ``n`` distinct ones by a seeded random walk
    (features in a random order, each fixed to a random value when the feature model allows it)."""
    s = z3.Solver()
    s.add(fm)
    syms = {f: z3.Bool(f) for f in features}
    probe = z3.Solver()
    probe.add(fm)
    count = 0
    while count <= n and probe.check() == z3.sat:
        mdl = probe.model()
        probe.add(z3.Or(*[syms[f] != mdl.eval(syms[f], model_completion=True) for f in features]))
        count += 1
    if count <= n:
        _, cfgs = enumerate_uvl_configurations(path / "family.uvl")
        return cfgs, True
    rng = random.Random(seed)
    seen: set[tuple[bool, ...]] = set()
    out: list[dict[str, bool]] = []
    attempts = 0
    while len(out) < n and attempts < 20 * n:
        attempts += 1
        order = features[:]
        rng.shuffle(order)
        fixed: list[Any] = []
        cfg: dict[str, bool] = {}
        for f in order:
            v = rng.random() < 0.5
            lit = syms[f] if v else z3.Not(syms[f])
            if s.check(*fixed, lit) != z3.sat:
                v = not v
                lit = syms[f] if v else z3.Not(syms[f])
            fixed.append(lit)
            cfg[f] = v
        key = tuple(cfg[f] for f in features)
        if key not in seen:
            seen.add(key)
            out.append({f: cfg[f] for f in features})
    return out, False


def analyze_sample(path: Path, n: int = SAMPLE_SIZE) -> dict[str, Any]:
    """Load, lift, and analyze a sample of configurations of a generated family with both analyzers; the family
    is released afterwards (callers analyze many families in one process)."""
    from models.ecore_registry import families_released

    with families_released():
        return _analyze_sample(path, n)


def _analyze_sample(path: Path, n: int) -> dict[str, Any]:
    from analysis.ecore_capabilities import derive_guarded_capabilities
    from analysis.ecore_product_analyzer import analyze_product_ecore
    from analysis.ecore_symbolic_analyzer import derive_obligations, evaluate_compat_outcome
    from composition.direct_derive import derive_product_direct, make_feature_configuration
    from composition.lifted_ir import lift_family

    reg, fam, meta = load_hlpl_family(path / "family.hlpl")
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    cfgs, exhaustive = sample_configurations(path, meta["fm_z3"], sorted(meta["feature_map"]), n)
    outcomes: Counter[str] = Counter()
    disagreements: list[tuple[dict[str, bool], str, str]] = []
    findings: Counter[str] = Counter()
    for i, cfg in reg.released(enumerate(cfgs)):  # release each product (models/ecore_registry.py)
        dlang, ctx = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg, cfg_id=f"s{i}"))
        rep = analyze_product_ecore(reg, fam, dlang, ctx)
        sym = evaluate_compat_outcome(cmod, cfg)
        outcomes[rep["outcome"]] += 1
        if rep["outcome"] != sym:
            disagreements.append((cfg, rep["outcome"], sym))
        for cat in ("structural", "coverage", "initialization", "addressability", "unsupported", "undetermined"):
            for msg in rep.get(cat, []) or []:
                findings[f"{cat}: {re.sub(r'[0-9]+', '#', str(msg))}"] += 1
    return dict(configurations=len(cfgs), exhaustive=exhaustive, outcomes=dict(outcomes),
                disagreements=disagreements, findings=findings)  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="analyze a sample of every family with both analyzers")
    ap.add_argument("--only", help="restrict --check to families whose 'source/label' contains this text")
    args = ap.parse_args()
    generate_all(write=True)
    print(f"wrote {len(FAMILIES)} families under {DATASETS}")
    if not args.check:
        return
    for spec in FAMILIES:
        key = f"{spec.source}/{spec.label}"
        if args.only and args.only not in key:
            continue
        res = analyze_sample(out_dir(spec))
        print(json.dumps({
            "family": key, "configurations": res["configurations"], "exhaustive": res["exhaustive"],
            "outcomes": res["outcomes"], "disagreements": len(res["disagreements"]),
            "top_findings": res["findings"].most_common(6),
        }), flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
