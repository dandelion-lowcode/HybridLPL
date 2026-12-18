"""RQ1: specification reuse of modular language families against separately specified products.

Implements ``results/rq1/counting_policy.md``. Counts are taken over the Ecore models: authored
modules for the modular side and derived product languages for the separate side. Run: ``uv run rq1``.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from analysis.ecore_product_analyzer import analyze_product_ecore
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.canonical_language import canonical_signature
from composition.direct_derive import (
    composition_errors,
    derive_product_direct,
    make_feature_configuration,
)
from flamapy.metamodels.fm_metamodel.transformations import UVLReader
from models.ecore_registry import families_released
from models.ecore_utils import resolve_ecore
from models.paths import RESULTS, family_dir

from evaluation import cli

OUT = RESULTS / "rq1"
FAMILIES = [
    "sm_example", "statemachine_extended", "project_workloads", "guarded_workflows",
    "guarded_workflows_modular", "statemachine_no_unique", "statemachine_nested", "statemachine_guarded",
]  # fmt: skip
CATEGORIES = [
    "AS1", "AS2", "AS3", "AS4", "GR1", "GR2", "GR3", "GR4", "GR5",
    "TX1", "TX2", "TX3", "TX4", "TX5", "TX6", "IN1", "IN2", "IN3",
]  # fmt: skip
OVERHEAD = ["VO1", "VO2", "VO3", "VO4", "VO5", "VO6"]
SUMMARY_COLUMNS = [
    "family", "valid", "composed", "compatible", "distinct", "modular_relevant", "modular_full",
    "separate", "separate_configs", "overhead", "modular_intentions", "separate_intentions", "reduction_direct",
    "reduction_with_overhead", "reduction_with_overhead_and_intentions", "reduction_configs",
    "reduction_full", "modular_relevant_keys", "modular_full_keys",
]  # fmt: skip


def main(argv: list[str] | None = None) -> None:
    cli.parser(__doc__).parse_args(argv)
    results = []
    for family in cli.bar(FAMILIES, "rq1", unit="families"):
        with families_released():
            results.append(measure(family))
    mismatches = [m for r in results for m in r["cross_check_mismatches"]]
    if mismatches:
        raise SystemExit("Counting rules are not symmetric:\n" + "\n".join(mismatches[:20]))
    write_summary(results)
    write_breakdown(results)
    write_product_equivalence(results)
    for r in results:
        print(json.dumps({k: r[k] for k in SUMMARY_COLUMNS}))


def measure(name: str, hlpl: Path | None = None) -> dict[str, Any]:
    """RQ1 measurements of family ``name`` (``hlpl`` overrides the location of its specification)."""
    reg, family, _ = load_hlpl_family(hlpl or family_dir(name) / "family.hlpl")
    uvl = Path(family.featureModel.uvlPath)
    _, configurations = enumerate_uvl_configurations(uvl)
    all_modules = [family.baseModule, *[m for m in family.modules if m is not family.baseModule]]
    survey = survey_products(name, reg, family, configurations)
    relevant_modules = list(survey.relevant_modules.values())
    relevant, full = module_units(family, relevant_modules), module_units(family, all_modules)
    modular_relevant, modular_full = authored_size(family, relevant_modules), authored_size(family, all_modules)
    modular_intentions = len(set().union(*(UnitKeys(family).intentions(m.intentions) for m in all_modules)))
    separate = sum(p["ld_units"] for p in survey.products.values())
    separate_intentions = sum(p["intentions"] for p in survey.products.values())
    separate_counts = {c: sum(p["counts"][c] for p in survey.products.values()) for c in CATEGORIES}
    overhead_breakdown = overhead(family, uvl)
    overhead_total = sum(overhead_breakdown.values())
    return dict(
        family=name, valid=len(configurations), composed=survey.composed, compatible=survey.compatible,
        distinct=len(survey.products),
        modular_relevant=modular_relevant, modular_full=modular_full, separate=separate,
        modular_relevant_keys=relevant.total(), modular_full_keys=full.total(),
        reduction_full=reduction(modular_full, separate),
        separate_configs=survey.units_per_configuration, overhead=overhead_total,
        overhead_breakdown=overhead_breakdown,
        modular_intentions=modular_intentions, separate_intentions=separate_intentions,
        reduction_direct=reduction(modular_relevant, separate),
        reduction_with_overhead=reduction(modular_relevant + overhead_total, separate),
        reduction_with_overhead_and_intentions=reduction(modular_relevant + overhead_total + modular_intentions,
                                                         separate + separate_intentions),
        reduction_configs=reduction(modular_relevant, survey.units_per_configuration),
        breakdown={c: dict(modular_relevant=relevant.counts()[c], modular_full=full.counts()[c],
                           separate_distinct=separate_counts[c]) for c in CATEGORIES},
        products=list(survey.products.values()), relevant_modules=sorted(survey.relevant_modules),
        cross_check_mismatches=survey.mismatches,
    )  # fmt: skip


def reduction(modular: int, separate: int) -> float | None:
    return None if separate <= 0 else round(1 - modular / separate, 4)


# --- the separate side: compatible products ---------------------------------------------------------------


@dataclass
class ProductSurvey:
    """The compatible products of a family, one entry per canonically distinct product."""

    relevant_modules: dict[str, Any]
    composed: int = 0
    compatible: int = 0
    products: dict[str, dict[str, Any]] = field(default_factory=dict)
    product_keys: dict[str, dict[str, set[Any]]] = field(default_factory=dict)
    units_per_configuration: int = 0  # units of every compatible configuration's product, without intentions
    mismatches: list[str] = field(default_factory=list)


def survey_products(name: str, reg: Any, family: Any, configurations: list[dict[str, bool]]) -> ProductSurvey:
    survey = ProductSurvey(relevant_modules={family.baseModule.name: family.baseModule})
    for i, cfg in enumerate(cli.bar(configurations, name, unit="configurations", leave=False)):
        fcfg = make_feature_configuration(reg, family.featureModel, cfg, cfg_id=f"c{i}")
        product, context = derive_product_direct(reg, family, fcfg)
        if composition_errors(product):
            continue
        survey.composed += 1
        if analyze_product_ecore(reg, family, product, context)["outcome"] != "COMPATIBLE":
            continue
        survey.compatible += 1
        record_compatible_product(survey, f"{name}/c{i}", family, fcfg.id, product, context["active_mods"])
    return survey


def record_compatible_product(survey: ProductSurvey, label: str, family: Any, configuration_id: str,
                              product: Any, active: list[Any]) -> None:  # fmt: skip
    units = product_units(family, product)
    survey.mismatches += cross_check(label, units, module_units(family, active))
    survey.relevant_modules.update((m.name, m) for m in active)
    intentions = len(UnitKeys(family).intentions(product.intentions))
    survey.units_per_configuration += units.total()
    # product equivalence: canonical form of the complete derived language definition (not counting keys)
    signature = canonical_signature(product)
    entry = survey.products.setdefault(signature, dict(
        signature=signature, configurations=[], active_modules=sorted(m.name for m in active),
        ld_units=units.total(), intentions=intentions, counts=units.counts()))  # fmt: skip
    entry["configurations"].append(configuration_id)
    if survey.product_keys.setdefault(signature, units.sorted_keys()) != units.sorted_keys():
        survey.mismatches.append(f"{label}: canonically equal products with different counting keys")


def cross_check(label: str, product: DefinitionUnits, modules: DefinitionUnits) -> list[str]:
    """The counting rules are symmetric (policy section 4): a product's units are those of its active
    modules, except that the modules may name terminals the product does not use."""
    mismatches = []
    for category in CATEGORIES:
        a, b = product.keys.get(category, set()), modules.keys.get(category, set())
        if (category != "TX6" and a != b) or (category == "TX6" and not a <= b):
            mismatches.append(f"{label}/{category}: product-only={sorted(map(repr, a - b))} "
                              f"modules-only={sorted(map(repr, b - a))}")  # fmt: skip
    return mismatches


# --- outputs ----------------------------------------------------------------------------------------------


def write_summary(results: list[dict[str, Any]]) -> None:
    with (OUT / "specification_reuse.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=SUMMARY_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(results)


def write_breakdown(results: list[dict[str, Any]]) -> None:
    with (OUT / "specification_reuse_breakdown.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["family", "category", "modular_relevant", "modular_full", "separate_distinct"])
        for r in results:
            for c in CATEGORIES:
                b = r["breakdown"][c]
                writer.writerow([r["family"], c, b["modular_relevant"], b["modular_full"], b["separate_distinct"]])
            for c in OVERHEAD:
                writer.writerow([r["family"], c, r["overhead_breakdown"][c], r["overhead_breakdown"][c], 0])


def write_product_equivalence(results: list[dict[str, Any]]) -> None:
    families = {r["family"]: dict(relevant_modules=r["relevant_modules"], distinct_products=r["products"],
                                  cross_check_mismatches=r["cross_check_mismatches"]) for r in results}  # fmt: skip
    (OUT / "product_equivalence.json").write_text(json.dumps(dict(families=families), indent=2), encoding="utf-8")


# --- language-definition units ----------------------------------------------------------------------------


class DefinitionUnits:
    """Sets of semantic keys per category (a key counts once per language)."""

    def __init__(self) -> None:
        self.keys: dict[str, set[Any]] = defaultdict(set)

    def add(self, category: str, key: Any) -> None:
        self.keys[category].add(key)

    def counts(self) -> dict[str, int]:
        return {c: len(self.keys.get(c, ())) for c in CATEGORIES}

    def total(self) -> int:
        return sum(self.counts().values())

    def sorted_keys(self) -> dict[str, list[str]]:
        return {c: sorted(map(repr, self.keys.get(c, ()))) for c in CATEGORIES}


def module_units(family: Any, modules: list[Any], site_productions: dict | None = None) -> DefinitionUnits:
    """Units of authored modules (modular side), deduplicated by key. ``site_productions`` resolves the
    reference sites of scopes whose site lies in a module outside ``modules``."""
    collector = UnitCollector(family, site_productions)
    for m in modules:
        collector.add_module(m)
    for m in modules:  # after every module's sites are known
        collector.add_integration(m.integrationFragments)
    return collector.units


def product_units(family: Any, product: Any) -> DefinitionUnits:
    """Units of a derived product language (separate side)."""
    collector = UnitCollector(family)
    collector.add_classifiers(product.productPackage.eClassifiers)
    collector.add_constraints(product.semanticConstraints)
    collector.add_graphical(product.graphicalFragments)
    collector.add_textual(product.grammarFragments)
    collector.add_integration(product.integrationFragments)
    return collector.units


def per_module_units(family: Any, modules: list[Any]) -> dict[str, DefinitionUnits]:
    """Units of each module on its own: an element written independently in two modules counts in both."""
    sites = UnitCollector(family)
    sites.add_textual([tf for m in modules for tf in m.textualFragments])
    return {m.name: module_units(family, [m], sites.site_productions) for m in modules}


def authored_size(family: Any, modules: list[Any]) -> int:
    """Authored occurrences: each module's own units, summed over modules (nothing authored is deduplicated)."""
    return sum(units.total() for units in per_module_units(family, modules).values())


def overhead(family: Any, uvl: Path) -> dict[str, int]:
    feature_model = UVLReader(str(uvl)).transform()
    return {
        "VO1": len(feature_model.get_features()) - 1,
        "VO2": len(feature_model.get_constraints()),
        # the base module's implicit always-true activation is not authored
        "VO3": sum(1 for a in family.activations if resolve_ecore(a.module) is not family.baseModule),
        "VO4": sum(len(m.requires) for m in family.modules),
        # each refinement object stems from one authored statement; `restrict C.a to D` counts as AS4
        "VO5": sum(len({(r.eClass.name, r.id) for r in m.refinements if r.eClass.name != "RestrictLexicalDomain"})
                   for m in family.modules),
        "VO6": sum(1 for m in family.modules for ac in m.abstractContributions if ac.eClass.name == "ExtendClass"),
    }  # fmt: skip


class UnitKeys:
    """Semantic keys shared by the modular and the product side."""

    def __init__(self, family: Any) -> None:
        # features of an extension carrier belong to the extended class
        self.carrier: dict[Any, str] = {
            resolve_ecore(f): resolve_ecore(ac.target).name
            for m in family.modules for ac in m.abstractContributions if ac.eClass.name == "ExtendClass"
            for f in ac.features
        }  # fmt: skip

    def feature(self, f: Any) -> str:
        f = resolve_ecore(f)
        return f"{self.carrier.get(f, f.eContainingClass.name)}.{f.name}"

    def mapping(self, m: Any) -> tuple:
        m = resolve_ecore(m)
        if m.eClass.name == "ReferenceEdgeMapping":  # counted with the edge mappings (GR2)
            return ("refedge", resolve_ecore(m.domainClass).name, self.feature(m.reference),
                    self.mapping(m.sourceNode), self.mapping(m.targetNode))  # fmt: skip
        base = (resolve_ecore(m.domainClass).name, self.feature(m.containment), m.style)
        if m.eClass.name == "EdgeMapping":
            return ("edge", *base, self.feature(m.sourceFeature), self.feature(m.targetFeature))
        return ("node", *base)

    def attachment(self, a: Any) -> tuple:
        # a top-level attachment (models are forests) has neither owner type nor containment
        owner = resolve_ecore(a.ownerType).name if a.ownerType is not None else None
        containment = self.feature(a.containment) if a.containment is not None else None
        return (owner, containment, resolve_ecore(a.entryProduction).name)

    def tool(self, t: Any) -> tuple:
        kind = t.eClass.name
        edited = (self.feature(t.attribute),) if kind == "EditAttribute" else (
            (self.feature(t.reference),) if kind == "EditReference" else ())  # fmt: skip
        return (kind, self.mapping(t.mapping), *edited)

    def intentions(self, intentions: Any) -> set[tuple[str, str | None]]:
        return {self.intention(i) for i in intentions}

    def intention(self, i: Any) -> tuple[str, str | None]:
        kind = i.eClass.name
        if kind == "RepresentationRequirement":
            element = resolve_ecore(i.element)
            return kind, element.name if element.eClass.name == "EClass" else self.feature(i.element)
        if kind == "ConstructionRequirement":
            return kind, resolve_ecore(i.domainClass).name
        if kind == "AddressabilityRequirement":
            return kind, self.feature(i.reference)
        if kind == "VisibilityOverride":
            return kind, getattr(resolve_ecore(i.element), "name", None)
        raise ValueError(f"Unknown intention kind {kind}")


class UnitCollector:
    """Adds the units of language-definition elements of one family to ``units``."""

    def __init__(self, family: Any, site_productions: dict | None = None) -> None:
        self.keys = UnitKeys(family)
        self.units = DefinitionUnits()
        self.site_productions: dict[Any, tuple[str, str]] = dict(site_productions or {})

    def add_module(self, module: Any) -> None:
        for contribution in module.abstractContributions:
            if contribution.eClass.name == "ClassifierContribution":
                self.add_classifiers(contribution.classifiers)
            elif contribution.eClass.name == "ExtendClass":
                target = resolve_ecore(contribution.target).name
                for f in contribution.features:
                    self.add_structural_feature(target, resolve_ecore(f))
        self.add_constraints(module.constraints)
        self.add_refinements(module.refinements)
        self.add_graphical(module.graphicalFragments)
        self.add_textual(module.textualFragments)

    def add_classifiers(self, classifiers: Any) -> None:
        for cls in map(resolve_ecore, classifiers):
            self.units.add("AS1", cls.name)
            for f in cls.eStructuralFeatures:
                self.add_structural_feature(cls.name, f)

    def add_structural_feature(self, owner: str, f: Any) -> None:
        self.units.add("AS3" if f.eClass.name == "EReference" else "AS2", f"{owner}.{f.name}")

    def add_constraints(self, constraints: Any) -> None:
        for c in constraints:
            kind = c.eClass.name
            if kind == "PresenceConstraint":
                self.units.add("AS4", ("presence", c.owner.name, tuple(self.keys.feature(a) for a in c.attributes)))
            else:
                self.units.add("AS4", ("unique" if kind == "UniqueNameConstraint" else "lexical",
                                       self.keys.feature(c.attribute)))  # fmt: skip

    def add_refinements(self, refinements: Any) -> None:
        for r in refinements:
            kind = r.eClass.name
            if kind == "SetAssignmentTerminals":
                for t in r.terminals:
                    self.units.add("TX6", t.name)
            elif kind == "SetReferenceTerminal":
                self.units.add("TX6", r.terminal.name)
            elif kind == "RestrictLexicalDomain":
                # `restrict C.a to D` is the authored source of the product's lexical-domain invariant,
                # exactly as `lexical C.a is D`: an AS4 unit, not VO5
                self.units.add("AS4", ("lexical", self.keys.feature(r.target)))

    def add_graphical(self, fragments: Any) -> None:
        for fragment in fragments:
            for m in fragment.mappings:
                key = self.keys.mapping(m)
                self.units.add("GR2" if key[0] in ("edge", "refedge") else "GR1", key)
                for label in m.labels:
                    self.units.add("GR3", (key, self.keys.feature(label.attribute)))
            for t in fragment.tools:
                tool = self.keys.tool(t)
                self.units.add("GR4", tool)
                for initialization in getattr(t, "initializations", []):
                    self.units.add("GR5", (tool, self.keys.feature(initialization.feature)))

    def add_textual(self, fragments: Any) -> None:
        for fragment in fragments:
            for p in fragment.productions:
                self.add_production(p)

    def add_production(self, p: Any) -> None:
        self.units.add("TX1", (p.name, resolve_ecore(p.semanticType).name))
        keyword_index = 0
        for node in [p.body, *p.body.eAllContents()] if p.body is not None else []:
            kind = node.eClass.name
            if kind == "AttributeAssignment":
                self.units.add("TX2", (p.name, self.keys.feature(node.feature)))
                for t in node.terminals:
                    self.units.add("TX6", t.name)
            elif kind == "ReferenceSite":
                self.units.add("TX3", (p.name, self.keys.feature(node.feature), resolve_ecore(node.targetType).name))
                self.site_productions[node] = (p.name, self.keys.feature(node.feature))
                if node.terminal is not None:
                    self.units.add("TX6", node.terminal.name)
            elif kind == "RuleCall":
                self.units.add("TX4", (p.name, resolve_ecore(node.target).name))
            elif kind == "ContainmentAssignment":
                self.units.add("TX4", (p.name, resolve_ecore(node.productionCall).name))
            elif kind == "Keyword":
                self.units.add("TX5", (p.name, node.value, keyword_index))
                keyword_index += 1

    def add_integration(self, fragments: Any) -> None:
        for fragment in fragments:
            for a in fragment.attachments:
                self.units.add("IN1", self.keys.attachment(a))
            for s in fragment.scopes:
                site = self.site_productions.get(resolve_ecore(s.site), (None, None))
                self.units.add("IN2", (site, self.keys.feature(s.namingAttribute)))
            for b in fragment.presentations:
                self.units.add("IN3", (self.keys.mapping(b.mapping), self.keys.attachment(b.attachment)))
