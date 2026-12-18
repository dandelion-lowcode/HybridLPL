"""Project the constructed families' products to the mathematical core and audit them.

The generated Lean source invokes the core checkers, and the JSON retains configurations, translation
limits, and prototype diagnostics. The translation is an explicit experimental adapter, not an
implementation proof. Run as the first step of ``uv run rq2``.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

from analysis.ecore_capabilities import (
    _collect_prod_semantics,
    _collect_unsupported_nodes,
    _definite_init_features,
)
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.supported_fragment import (
    feature_outside_abstraction,
    key_unsupported,
    terminal_kind,
    visibility_unsupported,
)
from analysis.witness_validator import (
    language_digest,
    materialize_witness,
    validate_witness_dir,
)
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.canonical_language import canonical_language
from composition.direct_derive import derive_product_direct, make_feature_configuration
from models.ecore_registry import families_released
from models.ecore_utils import resolve_ecore
from models.paths import PROOFS, RESULTS, family_dir
from pyecore.ecore import EAttribute, EClass, EReference

from evaluation import cli

FAMILIES = ["sm_example", "statemachine_extended", "project_workloads",
            "guarded_workflows", "guarded_workflows_modular", "statemachine_no_unique",
            "statemachine_nested", "statemachine_guarded"]  # fmt: skip
EXPECTED_PRODUCTS = 470  # every configuration of FAMILIES
CONSTANT_PATTERNS = {"ID": r"[_a-zA-Z][\w_]*", "STRING": r"(?s).*", "EString": r"(?s).*",
                     "INT": r"-?[0-9]+", "EInt": r"-?[0-9]+"}  # fmt: skip
OUTPUT = RESULTS / "rq2" / "semantic_fragment"
EVIDENCE = RESULTS / "rq2"
LEAN_SUPPORT = Path(__file__).with_name("corpus_evaluator.lean")

# What the projection to the mathematical abstraction preserves, abstracts, or refuses.
PROJECTION_POLICY = {
    "preserved": [
        "class identities, concreteness (no root class: models are forests)", "attribute identities, owners, domains, requiredness, defaults",
        "reference identities, owners, targets, containment, requiredness, upper bound one",
        "lexical domain restrictions and global keys (Ecore iD)", "graphical node/edge mappings and label bindings",
        "creation-tool footprints (input-bound attributes and endpoint references)",
        "productions, assignments, production calls, reference sites and their terminals",
        "document attachments, global scope and naming bindings", "representation, construction and addressability intentions",
    ],
    "abstracted_with_justification": [
        "unused auxiliary terminals are erased (they supply no assignment and no reference site)",
        "graphical rendering and non-creation tools (edit, delete) are omitted: they affect neither representation, "
        "initialization nor addressability as defined",
    ],
    "unsupported_raises_translation_error": [
        "non-class classifiers", "multi-valued attributes and attribute lower bounds above 1",
        "opposites", "non-global key constraints or scopes", "custom terminals", "optional or alternative constructor footprints",
        "non-input attribute initializers", "visibility overrides and any untranslated constraint or intention kind",
    ],
}  # fmt: skip

# Until the Lean syntax has reference edges, they are erased from the projection; their tools
# (connect, disconnect) are non-creation tools and omitted like edit and delete tools.
REFERENCE_EDGE_LIMIT = "reference edges are not projected (no effect on the analyzed properties)"
ADDRESSABILITY_MODES = {"EVERY_ACTIVE_SITE": ".everyActiveSite",
                        "SOME_ACTIVE_SITE_ALL_TARGETS": ".someActiveSiteAllTargets",
                        "EVERY_TARGET_SOME_SITE": ".everyTargetSomeSite"}  # fmt: skip
# a graphical BOOLEAN input reads the EBoolean datatype (opaque, like every other datatype)
KNOWN_DOMAINS = {"ID": ".id", "STRING": ".estring", "EString": ".estring", "INT": ".eint", "EInt": ".eint",
                 "EInteger": ".eint", "BOOLEAN": '.other "EBoolean"'}  # fmt: skip


def main(argv: list[str] | None = None) -> None:
    cli.parser(__doc__).parse_args(argv)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    records, retained = derive_and_project()
    evaluate_with_lean(records)
    assert len(records) == EXPECTED_PRODUCTS
    summary = [summarize_family(family, [r for r in records if r["family"] == family]) for family in FAMILIES]
    emit_evidence(retained)
    (OUTPUT / "products.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


def derive_and_project() -> tuple[list[dict[str, Any]], list[tuple]]:
    """One record per configuration: prototype outcome and projection (or translation error)."""
    records, retained = [], []
    for family in cli.bar(FAMILIES, "audit", unit="families"):
        with families_released():  # the products are kept (retained) and only read afterwards
            derive_family(family, records, retained)
    return records, retained


def derive_family(family: str, records: list[dict[str, Any]], retained: list[tuple]) -> None:
    reg, fam, _ = load_hlpl_family(family_dir(family) / "family.hlpl")
    _, configurations = enumerate_uvl_configurations(Path(fam.featureModel.uvlPath))
    for config in cli.bar(sorted(configurations, key=lambda x: json.dumps(x, sort_keys=True)), family,
                          unit="configurations", leave=False):  # fmt: skip
        fcfg = make_feature_configuration(reg, fam.featureModel, config)
        product, context = derive_product_direct(reg, fam, fcfg)
        record = dict(family=family, configuration=config, configuration_id=fcfg.id,
                      prototype=analyze_product_ecore(reg, fam, product, context))  # fmt: skip
        catalog = site_catalog(product, context)
        try:
            record["language"], record["translation_limits"] = project(product, context)
        except ValueError as error:
            record["translation_error"] = str(error)
        records.append(record)
        retained.append((record, product.productPackage, catalog, canonical_language(product)))


def evaluate_with_lean(records: list[dict[str, Any]]) -> None:
    """Add the reference semantics' result (``core``) to every projected record and check its witnesses."""
    projected = [i for i, r in enumerate(records) if "language" in r]
    program = lean_program([render(records[i]["language"]) for i in projected], indices=projected)
    for result in run_lean_program(OUTPUT / "Corpus.lean", program, OUTPUT / "execution.log"):
        records[result.pop("index")]["core"] = result
    for record in records:
        for witness in record.get("core", {}).get("witnesses", []):
            validate_witness(record["language"], witness)


def lean_program(cases: list[str], first_index: int = 0, indices: list[int] | None = None) -> str:
    """Lean source that reports the reference semantics of each case, numbered from ``first_index`` (or by
    ``indices``)."""
    numbers = indices if indices is not None else [first_index + i for i in range(len(cases))]
    declarations = [f"def case{i} : HybridLanguage := {c}\n" for i, c in enumerate(cases)]
    reports = [f"  report {n} case{i}" for i, n in enumerate(numbers)]
    support = LEAN_SUPPORT.read_text(encoding="utf-8")
    return support + "\n".join(declarations) + "\ndef main : IO Unit := do\n" + "\n".join(reports) + "\n"


def run_lean_program(source: Path, program: str, log: Path) -> list[dict[str, Any]]:
    """Run ``program`` with the formal project's Lean; one JSON result per reported case."""
    source.write_text(program, encoding="utf-8")
    result = subprocess.run(["lake", "env", "lean", "--run", str(source)], cwd=PROOFS,
                            capture_output=True, text=True, encoding="utf-8", check=False)  # fmt: skip
    log.write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]


def summarize_family(family: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    counts: Counter[str] = Counter()
    witnesses = []
    for r in records:
        if "core" not in r:
            counts["untranslated"] += 1
            continue
        core = r["core"]
        for flag in ["realizable", "wellFormed", "exact"]:
            counts[flag] += int(core[flag])
        # Structural well-formedness is compared directly (prototype: no structural diagnostic), in both
        # directions and whatever the prototype outcome (an INCOMPATIBLE prototype outcome can come from a
        # semantic failure of a structurally well-formed product).
        prototype_well_formed = not r["prototype"]["structural"]
        counts["structural_disagreements"] += bool(core["wellFormed"]) != prototype_well_formed
        if core["wellFormed"]:
            counts[core["outcome"]] += 1
            counts["disagreements"] += prototype_well_formed and core["outcome"].upper() != r["prototype"]["outcome"]
        else:
            counts["illFormed"] += 1
        witnesses.extend(core["witnesses"])
    return dict(family=family, configurations=len(records), counts=dict(counts),
                witness_sizes=sorted({w["size"] for w in witnesses}), witnesses=len(witnesses))


# --- the projection ---------------------------------------------------------------------------------------


class Expr(str):
    """A typed constructor expression in generated source."""


NONE = Expr("none")


def some(value: Any) -> Expr:
    return Expr("(some " + render(value) + ")")


def render(value: Any) -> str:
    if isinstance(value, Expr):
        return str(value)
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, dict):
        return "{ " + ", ".join(f"{k} := {render(v)}" for k, v in value.items()) + " }"
    if isinstance(value, tuple):
        return "(" + ", ".join(map(render, value)) + ")"
    if isinstance(value, list):
        return "[" + ", ".join(map(render, value)) + "]"
    raise TypeError(value)


def domain(name: str) -> Expr:
    return Expr(KNOWN_DOMAINS.get(name) or f".other {json.dumps(name)}")  # any other datatype is opaque


class ProductNames:
    """Product-side names of family elements (the derivation maps source classes and features)."""

    def __init__(self, context: dict[str, Any]) -> None:
        self.context = context

    def mapped(self, obj: Any) -> Any:
        obj = resolve_ecore(obj)
        for key in ("src_to_prod_cls", "src_to_prod_feat"):
            obj = self.context.get(key, {}).get(obj, obj)
        return resolve_ecore(obj)

    def feature(self, obj: Any) -> str:
        obj = self.mapped(obj)
        return f"{obj.eContainingClass.name}.{obj.name}"

    def cls(self, obj: Any) -> str:
        return self.mapped(obj).name


def project(product: Any, context: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """The product as a Lean ``HybridLanguage`` value, and the translation limits applied. Raises ValueError
    for a product outside the abstraction."""
    return Projection(product, context).language()


class Projection:
    def __init__(self, product: Any, context: dict[str, Any]) -> None:
        self.product = product
        self.names = ProductNames(context)
        self.limits: set[str] = set()
        self.unique: set[str] = set()
        self.lexical: dict[str, Expr] = {}  # restricted attribute -> its domain
        self.lexical_names: dict[str, str] = {}  # restricted attribute -> the name of its domain
        self.invariants: list[dict[str, Any]] = []

    def language(self) -> tuple[dict[str, Any], list[str]]:
        self.read_constraints()
        abstract = self.abstract_syntax()
        graph = self.graphical()
        text = self.textual()
        integration = self.integration()
        intentions = self.intentions(abstract)
        return dict(abs=abstract, graph=graph, text=text, integ=integration, intents=intentions), sorted(self.limits)

    def read_constraints(self) -> None:
        for constraint in self.product.semanticConstraints:
            kind = constraint.eClass.name
            if kind == "PresenceConstraint":
                self.invariants.append(dict(cls=self.names.cls(constraint.owner),
                                            attrs=[self.names.feature(a) for a in constraint.attributes]))  # fmt: skip
            elif kind == "UniqueNameConstraint":
                if key_unsupported(constraint):
                    raise ValueError("Non-global key constraint")
                self.unique.add(self.names.feature(constraint.attribute))
            elif kind == "LexicalDomainConstraint":
                self.restrict(self.names.feature(constraint.attribute), constraint.domain.name)
            else:
                raise ValueError(f"Untranslated constraint {kind}")

    def restrict(self, attribute: str, name: str) -> None:
        if self.lexical_names.get(attribute) == "ID":
            return  # several restrictions intersect: ID is contained in STRING, so ID prevails
        if attribute in self.lexical_names and name != self.lexical_names[attribute] and name != "ID":
            raise ValueError(f"Incomparable lexical restrictions on {attribute}")
        self.lexical[attribute] = domain(name)
        self.lexical_names[attribute] = name

    def attribute_domain(self, f: Any) -> Expr:
        return self.lexical.get(self.names.feature(f), domain(f.eType.name))

    def abstract_syntax(self) -> dict[str, Any]:
        classes = list(self.product.productPackage.eClassifiers)
        if any(not isinstance(c, EClass) for c in classes):
            raise ValueError("Non-class classifier")
        features = [f for c in classes for f in c.eStructuralFeatures]
        for f in features:
            outside = feature_outside_abstraction(f)  # the boundary shared with both analyzers
            if outside:
                raise ValueError(f"Outside the abstraction: {outside}")
        fid = self.names.feature
        return dict(
            classes=[dict(id=c.name, isAbstract=bool(c.abstract),
                          supers=[s.name for s in c.eAllSuperTypes()] + self.dropped_supers(c, classes))
                     for c in classes],
            attrs=[dict(id=fid(f), owner=f.eContainingClass.name, domain=self.attribute_domain(f),
                        required=f.lower >= 1, hasDefault=f.defaultValueLiteral is not None, isUnique=fid(f) in self.unique)
                   for f in features if isinstance(f, EAttribute)],
            refs=[dict(id=fid(f), owner=f.eContainingClass.name, target=f.eType.name, isContainment=bool(f.containment),
                       required=f.lower >= 1, upperBoundOne=f.upper == 1)
                  for f in features if isinstance(f, EReference)] + self.dropped_references(classes),
            disjAttrInvs=self.invariants)  # fmt: skip

    def dropped_supers(self, c: Any, classes: list[Any]) -> list[str]:
        """Supertypes of ``c`` or of its ancestors that are inactive. The derivation reports them (ERROR) and leaves
        them out of the product; the formal composition keeps them, so that its well-formedness rejects the
        product (DeclaredSupers: the supertype is not declared)."""
        present = {k.name for k in classes}
        names = {c.name} | {s.name for s in c.eAllSuperTypes()}
        return [sup for owner, sup in self.names.context.get("dropped_supers", []) if owner in names and sup not in present]

    def dropped_references(self, classes: list[Any]) -> list[dict[str, Any]]:
        """References of active classes whose target class is inactive. The derivation reports them (ERROR) and
        leaves them out of the product; the composition of the formal semantics keeps them, so that its
        well-formedness rejects the product (the target class is absent)."""
        present = {c.name for c in classes}
        dropped = []
        for owner, ref in self.names.context.get("dropped_refs", []):
            target = resolve_ecore(ref.eType).name if ref.eType is not None else "<None>"
            if owner in present and target not in present:
                dropped.append(dict(id=f"{owner}.{ref.name}", owner=owner, target=target,
                                    isContainment=bool(ref.containment), required=ref.lower >= 1,
                                    upperBoundOne=ref.upper == 1))  # fmt: skip
        return dropped

    def graphical(self) -> dict[str, Any]:
        nodes, edges, tools = [], [], []
        for fragment in self.product.graphicalFragments:
            for m in fragment.mappings:
                if m.eClass.name == "ReferenceEdgeMapping":  # not in the Lean syntax yet
                    self.limits.add(REFERENCE_EDGE_LIMIT)
                    continue
                data = dict(id=m.id, domainClass=self.names.cls(m.domainClass), containment=self.names.feature(m.containment),
                            labels=[self.names.feature(x.attribute) for x in m.labels])  # fmt: skip
                if m.eClass.name == "NodeMapping":
                    nodes.append(data | dict(isEndpoint=bool(m.isEndpointEligible)))
                else:
                    edges.append(data | dict(sourceRef=self.names.feature(m.sourceFeature),
                                             targetRef=self.names.feature(m.targetFeature)))  # fmt: skip
            tools += [self.creation_tool(t) for t in fragment.tools if t.eClass.name in {"CreateNode", "CreateEdge"}]
        return dict(nodeMappings=nodes, edgeMappings=edges, tools=tools)

    def creation_tool(self, tool: Any) -> dict[str, Any]:
        attrs, refs = [], []
        for binding in tool.initializations:
            f = self.names.mapped(binding.feature)
            if not isinstance(f, EAttribute):
                refs.append(self.names.feature(f))
            elif binding.inputBinding is None:
                attrs.append((self.names.feature(f), self.constant_initialization(f, binding.constantValue)))
            else:  # the product already carries the narrowed input domain (Lean `applyToolRefinements`)
                attrs.append((self.names.feature(f), domain(binding.inputBinding.domain.name)))
        return dict(id=tool.id, mappingId=tool.mapping.id, domainClass=self.names.cls(tool.mapping.domainClass),
                    inits=attrs, refInits=refs)  # fmt: skip

    def constant_initialization(self, f: Any, constant: str | None) -> Expr:
        """The reference semantics records which attributes a constructor initializes, with the attribute's
        own domain; a constant is admitted only if it lies in that domain."""
        if constant is None:
            raise ValueError("Attribute initializer without input or constant")
        name = self.lexical_names.get(self.names.feature(f), f.eType.name)
        if not re.fullmatch(CONSTANT_PATTERNS[name], constant):
            raise ValueError(f"Constant {constant!r} outside domain {name}")
        self.limits.add("constant initializers recorded as initialized attributes")
        return self.attribute_domain(f)

    def textual(self) -> dict[str, Any]:
        productions, terminals = [], []
        for fragment in self.product.grammarFragments:
            for t in fragment.terminals:  # recognized by pattern plus decoding (terminal_kind)
                kind = terminal_kind(t)
                if kind is not None:
                    terminals.append(domain(kind))
                elif not t.hidden:
                    self.limits.add("unused auxiliary terminals erased")
            productions += [self.production(p) for p in fragment.productions]
        return dict(predefinedTerminals=list(dict.fromkeys(terminals)), productions=productions)

    def production(self, p: Any) -> dict[str, Any]:
        unsupported: list[Any] = []
        _collect_unsupported_nodes(p.body, unsupported)
        if unsupported:
            raise ValueError("Unsupported grammar construct")
        assigns, sites, calls = [], [], []
        _collect_prod_semantics(p.body, assigns, sites, calls)
        fid = self.names.feature
        if {fid(f) for f in _definite_init_features(p.body)} != {fid(x.feature) for x in assigns + sites}:
            raise ValueError("Optional or alternative constructor footprint")
        return dict(
            id=p.id, semanticType=self.names.cls(p.semanticType), calls=[x.target.id for x in calls],
            assigns=[dict(attr=fid(x.feature), terminals=[domain(known_terminal(t)) for t in x.terminals if terminal_kind(t)])
                     for x in assigns],
            sites=[dict(id=x.id, ref=fid(x.feature), targetClass=self.names.cls(x.targetType),
                        terminals=[domain(known_terminal(x.terminal))]) for x in sites])  # fmt: skip

    def integration(self) -> dict[str, Any]:
        attachments, scopes = [], []
        for fragment in self.product.integrationFragments:
            for a in fragment.attachments:
                # A top-level document creates top-level objects (no owner and containment); Lean still
                # requires a declared owner class, the entry production's semantic type.
                top = a.kind.name == "TOP_LEVEL"
                attachments.append(dict(id=a.id, entryProd=a.entryProduction.id,
                                        ownerClass=self.names.cls(a.entryProduction.semanticType if top else a.ownerType),
                                        containment="" if top else self.names.feature(a.containment),
                                        isTopLevel=top))  # fmt: skip
            for s in fragment.scopes:
                if s.scopeExpr.kind.name != "GLOBAL":
                    raise ValueError("Non-global scope")
                scopes.append(dict(id=s.id, siteId=s.site.id, scope=Expr(".global"),
                                   namingAttr=self.names.feature(s.namingAttribute)))  # fmt: skip
        return dict(attachments=attachments, scopes=scopes)

    def intentions(self, abstract: dict[str, Any]) -> dict[str, Any]:
        reps, constructors, addresses, internal = [], [], [], []
        for intent in self.product.intentions:
            kind = intent.eClass.name
            if kind == "RepresentationRequirement":
                if intent.required:
                    reps.append(self.representation(self.names.mapped(intent.element)))
            elif kind == "ConstructionRequirement":
                at_least_one = intent.mode is not None and intent.mode.name == "AT_LEAST_ONE"
                constructors.append(dict(classId=self.names.cls(intent.domainClass),
                                         mode=Expr(".atLeastOne" if at_least_one else ".everyEnabled")))  # fmt: skip
            elif kind == "AddressabilityRequirement":
                addresses.append(dict(refId=self.names.feature(intent.reference),
                                      mode=Expr(ADDRESSABILITY_MODES[intent.mode.name]),
                                      requireSite=bool(intent.requireSite)))  # fmt: skip
            elif kind == "VisibilityOverride":
                if visibility_unsupported(intent):
                    raise ValueError("Visibility override on a class")
                if intent.visibility.name != "PUBLIC":
                    internal.append(self.names.feature(intent.element))
            else:
                raise ValueError(f"Untranslated intention {kind}")
        reps += implied_representations(reps, constructors, abstract["attrs"], internal)
        return dict(repReqs=reps, constrReqs=constructors, addrReqs=addresses, internalAttrs=internal)

    def representation(self, element: Any) -> dict[str, Any]:
        if isinstance(element, EClass):
            return dict(classId=element.name, attrOpt=NONE)
        return dict(classId=element.eContainingClass.name, attrOpt=some(self.names.feature(element)))


def known_terminal(t: Any) -> str:
    kind = terminal_kind(t)
    if kind is None:
        raise ValueError(f"Unrecognized terminal '{t.name}'")
    return kind


def implied_representations(reps: list[dict[str, Any]], constructors: list[dict[str, Any]],
                            attrs: list[dict[str, Any]], internal: list[str]) -> list[dict[str, Any]]:  # fmt: skip
    """Intention shorthand: a class required to be constructed or represented must be represented, and so
    must each of its attributes in this product (the prototype's `initialize C`); E_c lists them explicitly."""
    required = {c["classId"] for c in constructors} | {r["classId"] for r in reps if r["attrOpt"] == NONE}
    listed = {(r["classId"], r["attrOpt"]) for r in reps}
    implied = []
    for cid in sorted(required):
        options = [NONE] + [some(a["id"]) for a in attrs if a["owner"] == cid and a["id"] not in internal]
        for option in options:
            if (cid, option) not in listed:
                listed.add((cid, option))
                implied.append(dict(classId=cid, attrOpt=option))
    return implied


def site_catalog(product: Any, context: dict[str, Any]) -> dict[str, Any]:
    """Site/binding/key descriptors read directly from the product Ecore (not from the projection)."""
    names = ProductNames(context)
    unique, id_restricted = [], []
    for c in product.semanticConstraints:
        if c.eClass.name == "UniqueNameConstraint":
            unique.append(names.feature(c.attribute))
        elif c.eClass.name == "LexicalDomainConstraint" and c.domain.name == "ID":
            id_restricted.append(names.feature(c.attribute))
    scopes: dict[str, list[dict[str, Any]]] = {}
    for fragment in product.integrationFragments:
        for s in fragment.scopes:
            scopes.setdefault(s.site.id, []).append(
                dict(id=s.id, naming_attr=names.feature(s.namingAttribute), scope_kind=s.scopeExpr.kind.name))
    sites = {}
    for fragment in product.grammarFragments:
        for p in fragment.productions:
            found: list[Any] = []
            _collect_prod_semantics(p.body, [], found, [])
            for x in found:
                sites[x.id] = dict(production=p.name, reference=names.feature(x.feature),
                                   target_class=names.cls(x.targetType),
                                   site_terminals=[dict(name=x.terminal.name, pattern=x.terminal.pattern)])  # fmt: skip
    return dict(sites=sites, scopes=scopes, unique_attrs=sorted(unique), id_restricted_attrs=sorted(id_restricted))


# --- independent witness check -------------------------------------------------------------------------------


def validate_witness(language: dict[str, Any], witness: dict[str, Any]) -> None:
    """Independently check the emitted finite graph and its resolution failure."""
    schema = language["abs"]
    objects = witness["objects"]
    by_id = {o["oid"]: o for o in objects}
    classes = {c["id"]: c for c in schema["classes"]}
    attrs = {a["id"]: a for a in schema["attrs"]}
    refs = {r["id"]: r for r in schema["refs"]}
    assert len(by_id) == len(objects) == witness["size"] <= witness["bound"]
    assert objects and any(o["parent"] is None for o in objects)  # a forest: some top-level object
    values = {o["oid"]: {k: witness_value(v) for k, v in o["attributes"].items()} for o in objects}
    for o in objects:
        assert o["class"] in classes and not classes[o["class"]]["isAbstract"]
        if o["parent"] is not None:  # contained below a top-level object (nested containment)
            check_containment(o, by_id, refs)
        check_attributes(o, objects, attrs, values)
        check_references(o, objects, by_id, refs)
    check_resolution_failure(language, witness, by_id, refs, objects, values)


def witness_value(text: str) -> tuple | None:
    if text == "none":
        return None
    opaque = re.fullmatch(r'some \(HybridPLCore.SemVal\.opaqueVal (".*") (\d+)\)', text)
    if opaque:
        return "opaqueVal", json.loads(opaque[1]), int(opaque[2])
    match = re.fullmatch(r"some \(HybridPLCore.SemVal\.(idVal|freeStr|intVal) (-?\d+)\)", text)
    assert match, text
    return match[1], int(match[2])


def typed(domain_text: str, value: tuple) -> bool:
    if domain_text.startswith(".other "):
        return value[0] == "opaqueVal" and value[1] == json.loads(domain_text[len(".other "):])
    return value[0] in {".id": {"idVal"}, ".estring": {"idVal", "freeStr"}, ".eint": {"intVal"}}[domain_text]


def check_containment(o: dict[str, Any], by_id: dict, refs: dict) -> None:
    parent_id, role_id = o["parent"]
    role = refs[role_id]
    assert role["isContainment"] and by_id[parent_id]["class"] == role["owner"]
    assert role["target"] == o["class"]
    ancestors, current = set(), o
    while current["parent"] is not None:
        assert current["oid"] not in ancestors
        ancestors.add(current["oid"])
        current = by_id[current["parent"][0]]


def check_attributes(o: dict[str, Any], objects: list, attrs: dict, values: dict) -> None:
    for key in o["attributes"]:
        assert attrs[key]["owner"] == o["class"]
    for a in attrs.values():
        if a["owner"] != o["class"]:
            continue
        value = values[o["oid"]].get(a["id"])
        assert value is not None or not (a["required"] and not a["hasDefault"])
        assert value is None or typed(a["domain"], value)
        if a["isUnique"] and value is not None:
            assert sum(values[y["oid"]].get(a["id"]) == value for y in objects if y["class"] == o["class"]) == 1


def check_references(o: dict[str, Any], objects: list, by_id: dict, refs: dict) -> None:
    for key, targets in o["references"].items():
        assert key in refs and refs[key]["owner"] == o["class"] and not refs[key]["isContainment"]
        assert not refs[key]["upperBoundOne"] or len(targets) <= 1
        for target in targets:
            assert by_id[target]["class"] == refs[key]["target"]
    for r in refs.values():
        if r["owner"] != o["class"]:
            continue
        if r["isContainment"]:
            children = [y for y in objects if y["parent"] == [o["oid"], r["id"]]]
            assert not r["required"] or children
            assert not r["upperBoundOne"] or len(children) <= 1
        else:
            assert not r["required"] or o["references"].get(r["id"])


def check_resolution_failure(language: dict, witness: dict, by_id: dict, refs: dict, objects: list,
                             values: dict) -> None:  # fmt: skip
    sites = [s for p in language["text"]["productions"] for s in p["sites"]]
    site = next(s for s in sites if s["id"] == witness["site"])
    binding = next(b for b in language["integ"]["scopes"] if b["id"] == witness["binding"])
    target, context = by_id[witness["target"]], by_id[witness["context"]]
    assert target["class"] == site["targetClass"] and context["class"] == refs[site["ref"]]["owner"]
    assert binding["scope"] == ".global"
    name = values[target["oid"]].get(binding["namingAttr"])
    for terminal in site["terminals"]:
        if name is not None and typed(terminal, name):
            competitors = [y for y in objects if y["class"] == target["class"]
                           and values[y["oid"]].get(binding["namingAttr"]) == name]  # fmt: skip
            assert len(competitors) > 1


# --- evidence ----------------------------------------------------------------------------------------------------


def emit_evidence(retained: list[tuple]) -> None:
    """Per-configuration status, witness artifacts (XMI), independent validation, and manifest."""
    if (EVIDENCE / "witnesses").exists():
        shutil.rmtree(EVIDENCE / "witnesses")
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    statuses, manifest = [], []
    for record, package, catalog, language in retained:
        status = projection_status(record)
        statuses.append(status)
        if "core" in record:
            for entry in emit_witnesses(record, package, catalog, language):
                status["witness_ids"].append(entry["id"])
                manifest.append(entry)
    (EVIDENCE / "witness_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (EVIDENCE / "semantic_projection.json").write_text(
        json.dumps(dict(policy=PROJECTION_POLICY, products=statuses), indent=2), encoding="utf-8")


def projection_status(record: dict[str, Any]) -> dict[str, Any]:
    core, prototype = record.get("core"), record["prototype"]
    projected = core is not None
    warnings = sorted(record.get("translation_limits", [])) + (["non-creation graphical tools omitted"] if projected else [])
    return dict(
        family=record["family"], configuration_id=record["configuration_id"],
        selected_features=sorted(k for k, v in record["configuration"].items() if v),
        projection_status="projected" if projected else "unsupported",
        projection_warnings=warnings,
        unsupported_constructs=[] if projected else [record["translation_error"]],
        realizable_schema_status=core.get("realizable") if projected else None,
        exact_fragment_status=bool(core["exact"]) if projected else None,
        exact_fragment_failure_reasons=prototype["exact_fragment_failure_reasons"],
        prototype_outcome=prototype["outcome"], semantic_reference_outcome=core["outcome"].upper() if projected else None,
        structural_well_formed=bool(core["wellFormed"]) if projected else None,
        witness_ids=[])  # fmt: skip


def emit_witnesses(record: dict[str, Any], package: Any, catalog: dict[str, Any], language: Any) -> list[dict[str, Any]]:
    """Materialize and independently validate the witnesses of one projected product; their manifest entries."""
    core = record["core"]
    digest = language_digest(language)
    if core["witnesses"]:
        config_dir = EVIDENCE / "witnesses" / record["family"] / record["configuration_id"]
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "language.json").write_text(json.dumps(language, sort_keys=True, indent=1), encoding="utf-8")
    entries = []
    for index, w in enumerate(core["witnesses"]):
        wid = f"{record['family']}/{record['configuration_id']}/w{index}_{w['kind']}"
        site = catalog["sites"][w["site"]]
        # the claim: which product, site, and binding; the language facts are read from language.json
        meta = dict(family=record["family"], configuration_id=record["configuration_id"], product_digest=digest,
                    site=w["site"], production=site["production"], reference=site["reference"], binding=w["binding"])
        result = validate_witness_dir(materialize_witness(package, w, meta, EVIDENCE / "witnesses" / wid))
        if not result["valid"]:
            raise RuntimeError(f"Witness {wid} failed independent validation: {result['checks']}")
        entries.append(dict(
            id=wid, family=record["family"], configuration=record["configuration_id"],
            reference=site["reference"], site=w["site"], binding=w["binding"],
            violation_kind=result["violation_kind"], context_id=w["context"], target_id=w["target"],
            object_count=result["object_count"], containment_role_count=result["containment_role_count"],
            theoretical_size_bound=result["theoretical_size_bound"],
            admissibility_result=result["admissibility_result"],
            addressability_violation_result=result["checks"]["addressability_violated"],
            independently_validated=result["valid"], artifact=f"witnesses/{wid}/model.xmi",
            product_digest=digest, exact_fragment=bool(core["exact"]),
            structurally_well_formed=bool(core["wellFormed"])))  # fmt: skip
    return entries


if __name__ == "__main__":
    main()
