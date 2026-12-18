"""Corpus evaluation (RQ1, RQ2): the 28 published language product lines and the constructed families.

Sources: D1 Capone-CS, D2 Capone-pl, D3 MERLIN examples (Guerra 2018), D4 MERLIN-TSE, D5 Merlin-A (the
families of ``datasets/D1``–``D5`` (``<family>/family/``: phase-1 port plus generated or hand-adapted notations), and D6, the eight
constructed families of ``datasets/D6-constructed/`` (its own row, outside every total).

Every configuration is evaluated, except for MERLIN-TSE RoleBasedModelling (320,993,280 configurations):
symbolic analysis and export, plus agreement on a fixed-seed sample (``RBM_SAMPLE``). A derived product
depends on the configuration only through its set of active modules (``group_by_active_modules``), so one
product is derived and analyzed per group; the symbolic outcome is evaluated on every configuration.
The configurations of a published family are the source configurations (phase-1 feature model) times
the ten notation choices (the notation subtree is independent: ``generate_notations.extend_uvl``).

Run all corpus steps with ``uv run corpus`` (``evaluation.corpus``): this module (all families, ``--jobs``
worker processes, ``--no-aggregate``), then ``evaluation.corpus_reference`` (reference semantics),
``evaluation.upstream_findings``, and this module again with ``--aggregate`` (tables). ``--summary-only`` rewrites
the tables from the stored records, ``reference.json``, and ``grammar_compilation.json``, without evaluating a
family or compiling a grammar. Outputs in ``results/corpus/``.
"""

from __future__ import annotations

import csv
import gzip
import json
import random
import re
import shutil
import subprocess
import statistics
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any

from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import (
    derive_compatibility_model,
    evaluate_compat_outcome,
    export_uvl_constraints,
    solve_compatibility,
)
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.canonical_language import canonical_signature
from composition.direct_derive import (
    composition_errors,
    derive_product_direct,
    group_by_active_modules,
    make_feature_configuration,
)
from flamapy.metamodels.fm_metamodel.transformations import UVLReader
from generators.ecore_product_generator import (
    _build_langium_grammar,
    build_product_descriptor,
)
from models.paths import ANALYZER, RESULTS, WORKBENCH
from models.paths import family_dir as local_family_dir
from scripts.generate_notations import (
    GRAPHICAL,
    IDENTIFIERS,
    KINDS,
    NAME_LIKE,
    NOTATION,
    NOTATION_FACTOR,
    NOTATION_FEATURES,
    QUOTED,
    TEXTUAL,
    domain_configurations,
    is_adapted,
    out_dir,
    sample_configurations,
)
from scripts.port_corpus import DEV_TITLES, FAMILIES, family_dir

from evaluation import cli
from evaluation.rq1_specification_reuse import (
    CATEGORIES,
    UnitKeys,
    module_units,
    overhead,
    per_module_units,
    product_units,
    reduction,
)

OUT = RESULTS / "corpus"
FAMILY_OUT = OUT / "families"
GRAMMARS = ANALYZER / "out" / "corpus_grammars"  # distinct generated grammars (large, not evidence)
SOURCES = {
    "capone-cs": ("D1", "Capone-CS"),
    "capone-pl": ("D2", "Capone-pl"),
    "merlin-examples": ("D3", "MERLIN examples (Guerra 2018)"),
    "merlin-tse": ("D4", "MERLIN-TSE"),
    "merlin-a": ("D5", "Merlin-A"),
    "constructed": ("D6", "Constructed families"),
}
CONSTRUCTED = ["sm_example", "statemachine_extended", "project_workloads", "guarded_workflows",
               "guarded_workflows_modular", "statemachine_no_unique", "statemachine_nested",
               "statemachine_guarded"]  # fmt: skip
DISPLAY = {"sm_example": "Running example"}
SAMPLED = {("merlin-tse", "RoleBasedModelling")}
RBM_SAMPLE, RBM_SEED = 2000, 2027
PROPS = ("coverage", "initialization", "addressability")
AS_CATS = ("AS1", "AS2", "AS3", "AS4")
NOTATION_CATS = tuple(c for c in CATEGORIES if c not in AS_CATS)
OUTCOMES = ("COMPATIBLE", "INCOMPATIBLE", "UNDETERMINED", "UNSUPPORTED")
ADDRESSABILITY_KINDS = ("lexical", "missing_name", "ambiguity", "unbound", "other")
CLAUSE_ORIGINS = ("port_only", "source_and_port", "source_only", "contradiction", "constructed")
# Cause of an exported clause of a published family (first that applies, in this order): a limit of the notations
# (generator or DSL limit, or a deviation of a hand adaptation: limits.json), the lexical features the port adds, or
# the sources (everything else, e.g. names that are optional or not unique, a published notation)
CLAUSE_CAUSES = ("limit", "port", "source")
LIMIT_KINDS = ("mandatory_reference", "no_input_domain", "too_many_extensions", "no_graphical_mapping",
               "top_level_object", "unlabeled_attribute")  # limits.json of a generated notation
COVERAGE_INIT_KINDS = {
    "class": {"no_graphical_mapping", "top_level_object", "adaptation"},
    "feature": {"no_graphical_mapping", "top_level_object", "unlabeled_attribute", "adaptation"},
    "init": {"mandatory_reference", "no_input_domain", "too_many_extensions", "no_graphical_mapping", "top_level_object", "adaptation"},
}
LANGIUM_SAMPLE_SEED = 2027
EXAMPLES_KEPT = 20  # disagreement examples kept per family


def main(argv: list[str] | None = None) -> None:
    parser = cli.parser(__doc__)
    parser.add_argument("--family", help="evaluate one family (source/label or constructed/<name>) and write its record")
    parser.add_argument("--jobs", type=int, default=4, help="worker processes for the family evaluations")
    parser.add_argument("--only", help="evaluate only families whose key contains this text")
    parser.add_argument("--aggregate", action="store_true", help="compile grammars and write the tables only")
    parser.add_argument("--no-aggregate", action="store_true", help="evaluate the families only (run the reference next)")
    parser.add_argument("--summary-only", action="store_true",
                        help="rewrite the tables from the stored records, reference.json, and grammar_compilation.json "
                             "(no family evaluation, no grammar compilation)")
    cli.add_resume(parser)
    args = parser.parse_args(argv)
    FAMILY_OUT.mkdir(parents=True, exist_ok=True)
    if args.summary_only:
        write_summary()
        return
    if args.family:
        evaluate_and_write(args.family)
        return
    if not args.aggregate:
        evaluate_in_workers([k for k in all_keys() if not args.only or args.only in k], args.jobs, args.resume)
        if args.only or args.no_aggregate:
            return
    write_tables()


def evaluate_and_write(key: str) -> None:
    record = evaluate(key)
    write_family_record(key, record)
    print(json.dumps({k: record[k] for k in ("key", "valid_configurations", "module_sets", "outcomes", "seconds")}))


def evaluate_in_workers(keys: list[str], jobs: int, resume: bool = False) -> None:
    """One process per family, the longest families (by their previous run) first. Each finished family is
    recorded in ``logs/corpus_families_progress.json``; with ``resume`` the recorded families are skipped. A
    failed family does not stop the others; the run fails at the end, naming them."""
    progress = cli.Steps("corpus_families", resume)

    def previous_seconds(key: str) -> float:
        path = family_path(key)
        return read_record(path).get("seconds", 0) if path.exists() else 0

    def run(key: str) -> str:
        proc = subprocess.run([sys.executable, "-m", "evaluation.corpus_evaluation", "--family", key], cwd=ANALYZER,
                              capture_output=True, text=True, encoding="utf-8", check=False)  # fmt: skip
        lines = proc.stdout.strip().splitlines()
        if proc.returncode != 0 or not lines:
            return f"FAILED {key}: {(proc.stderr.strip().splitlines() or ['no output'])[-3:]}"
        return lines[-1]

    pending = sorted((k for k in keys if k not in progress.done), key=lambda k: -previous_seconds(k))
    for key in sorted(set(keys) - set(pending)):
        cli.say(f"[resume] {key}: finished at {progress.done[key]['finished']}: skipped")
    failed = []
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for key, line in cli.bar(zip(pending, pool.map(run, pending)), "families", len(pending), "families"):
            cli.say(line)
            if line.startswith("FAILED"):
                failed.append(key)
            else:
                progress.mark(key)
    if failed:
        raise SystemExit(f"{len(failed)} families failed: {failed}; fix and rerun with --resume")


def write_tables() -> None:
    compiled = compile_grammars(all_keys())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "grammar_compilation.json").write_text(json.dumps(dict(
        method="workbench/runtime/check_grammars.ts (Langium grammar front end); langium generate on a fixed-seed sample",
        seed=LANGIUM_SAMPLE_SEED, crosscheck=langium_generate_crosscheck(compiled), results=compiled), indent=1),
        encoding="utf-8")  # fmt: skip
    write_summary()


def write_summary() -> None:
    """The tables, from the stored family records, reference.json, and grammar_compilation.json."""
    tables = aggregate()
    write_csv(OUT / "per_source.csv", tables["sources"])
    write_csv(OUT / "per_family.csv", tables["families"])
    summary = dict(sources=tables["sources"], families=tables["families"])
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    (OUT / "provenance_summary.json").write_text(json.dumps(provenance_summary(), indent=1), encoding="utf-8")
    for row in tables["sources"]:
        print(json.dumps(row))


def all_keys() -> list[str]:
    return [f"{s.source}/{s.label}" for s in FAMILIES] + [f"constructed/{c}" for c in CONSTRUCTED]


# GitHub rejects files over 100 MB: a family record over this size is stored gzip-compressed (``.json.gz``,
# written with a fixed timestamp so that equal records give equal bytes); readers accept either form
GZIP_RECORD_BYTES = 50 * 1024 * 1024


def family_path(key: str) -> Path:
    """The stored record of ``key``: its ``.json.gz`` file if there is one, otherwise its ``.json`` path."""
    plain = FAMILY_OUT / f"{key.replace('/', '__')}.json"
    packed = plain.with_name(plain.name + ".gz")
    return packed if packed.exists() else plain


def read_record(path: Path) -> dict[str, Any]:
    """A family record from its ``.json`` or ``.json.gz`` file."""
    data = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
    return json.loads(data.decode("utf-8"))


def read_family_record(key: str) -> dict[str, Any]:
    return read_record(family_path(key))


def write_family_record(key: str, record: dict[str, Any]) -> None:
    plain = FAMILY_OUT / f"{key.replace('/', '__')}.json"
    packed = plain.with_name(plain.name + ".gz")
    text = json.dumps(record, indent=1).encode("utf-8")
    keep, drop = (packed, plain) if len(text) > GZIP_RECORD_BYTES else (plain, packed)
    keep.write_bytes(gzip.compress(text, mtime=0) if keep is packed else text)
    drop.unlink(missing_ok=True)


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = list(dict.fromkeys(f for r in rows for f in r))
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


# --- one family -------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class CorpusFamily:
    """A family of the corpus by key: ``source/label`` (published) or ``constructed/<name>``."""

    key: str

    @property
    def source(self) -> str:
        return self.key.split("/")[0]

    @property
    def label(self) -> str:
        return self.key.split("/")[1]

    @cached_property
    def spec(self) -> Any:
        """The port specification of a published family; None for a constructed family."""
        return next((s for s in FAMILIES if s.source == self.source and s.label == self.label), None)

    @property
    def published(self) -> bool:
        return self.spec is not None

    @property
    def sampled(self) -> bool:
        return (self.source, self.label) in SAMPLED

    @property
    def hlpl(self) -> Path:
        """The evaluated family: with generated notations if published."""
        return out_dir(self.spec) / "family.hlpl" if self.published else local_family_dir(self.label) / "family.hlpl"

    @property
    def source_hlpl(self) -> Path:
        """The family without generated notations (the phase-1 port if published)."""
        return family_dir(self.spec) / "family.hlpl" if self.published else self.hlpl


def evaluate(key: str) -> dict[str, Any]:
    """Evaluate family ``key`` (``source/label`` or ``constructed/<name>``)."""
    started = time.perf_counter()
    family = CorpusFamily(key)
    reg, fam, meta = load_hlpl_family(family.hlpl)
    record: dict[str, Any] = dict(key=key, source=family.source, sid=SOURCES[family.source][0], label=family.label,
                                  display=DISPLAY.get(family.label, family.label), sampled=family.sampled,
                                  adapted=family.published and is_adapted(family.spec))  # fmt: skip
    source_uvl = family_dir(family.spec) / "family.uvl" if family.published else Path(fam.featureModel.uvlPath)
    record["source_features"] = len(UVLReader(str(source_uvl)).transform().get_features()) - 1  # without the root
    record["classes"] = module_units(fam, list(fam.modules)).counts()["AS1"]
    symbolic, model = symbolic_analysis(reg, fam, meta, family.published)
    record.update(symbolic)
    configurations, domain_cfgs, counts = family_configurations(family, fam, meta, source_uvl)
    record.update(counts)
    groups = group_by_active_modules(fam, configurations)
    record["module_sets"] = len(groups)
    limits = json.loads((family.hlpl.parent / "limits.json").read_text(encoding="utf-8")) if family.published else None
    clauses = [c for cs in record["clauses"]["items"].values() for c in cs] if family.published else []
    tally = GroupTally(fam, model, enumerated=not family.sampled, grammar_dir=fresh_grammar_dir(key), limits=limits,
                       adapted=bool(record["adapted"]), clauses=clauses)  # fmt: skip
    for index, (modules, members) in reg.released(enumerate(groups.items())):
        fcfg = make_feature_configuration(reg, fam.featureModel, members[0], cfg_id=f"g{index}")
        product, context = derive_product_direct(reg, fam, fcfg)
        tally.add(index, sorted(modules), members, product, context, analyze_product_ecore(reg, fam, product, context))
    record.update(tally.fields())
    if family.published:
        record["clauses"].update(clause_causes(clauses, tally.rows))
    if not family.sampled:
        record["rq1"] = reuse(fam, tally, domain_side(family.source_hlpl, domain_cfgs))
        record["distinct_products"] = {s: {k: v for k, v in p.items() if k != "counts"} for s, p in tally.distinct.items()}
    record["groups"] = tally.rows
    record["seconds"] = round(time.perf_counter() - started, 1)
    return record


def symbolic_analysis(reg: Any, fam: Any, meta: dict[str, Any], published: bool) -> tuple[dict[str, Any], Any]:
    """Family-level compatibility model, its solution, and the exported clauses by origin."""
    started = time.perf_counter()
    model = derive_compatibility_model(reg, fam)
    solution = solve_compatibility(model, meta["fm_z3"])
    symbolic_seconds = round(time.perf_counter() - started, 2)
    started = time.perf_counter()
    exported = export_uvl_constraints(reg, model, meta["fm_z3"], solution, Path(fam.featureModel.uvlPath))
    clauses = [str(c) for c in exported]
    export_seconds = round(time.perf_counter() - started, 2)
    by_origin: dict[str, list[str]] = {}
    for clause in clauses:
        by_origin.setdefault(clause_origin(clause, published), []).append(clause)
    return dict(symbolic_seconds=symbolic_seconds, symbolic_satisfiable=solution["sat"], export_seconds=export_seconds,
                clauses=dict(total=len(clauses), by_origin={o: len(c) for o, c in by_origin.items()},
                             items=by_origin)), model  # fmt: skip


def clause_origin(clause: str, published: bool) -> str:
    """Which features an exported clause constrains: the notation port's, the source's, or both."""
    if not published:
        return "constructed"
    names = set(re.findall(r"[A-Za-z_][\w]*", clause))
    port = names & set(NOTATION_FEATURES)
    if " & " in clause:
        return "contradiction"
    if names <= port:
        return "port_only"
    return "source_and_port" if port else "source_only"


def family_configurations(family: CorpusFamily, fam: Any, meta: dict[str, Any], source_uvl: Path,
                          ) -> tuple[list[dict[str, bool]], list[dict[str, bool]], dict[str, Any]]:  # fmt: skip
    """Evaluated configurations, the source's own configurations (for the domain reduction), and their counts."""
    if family.sampled:
        features = sorted(meta["feature_map"])
        configurations, _ = sample_configurations(out_dir(family.spec), meta["fm_z3"], features, n=RBM_SAMPLE, seed=RBM_SEED)
        counts = dict(valid_configurations=domain_configurations(family.spec) * NOTATION_FACTOR,
                      sample=dict(seed=RBM_SEED, size=len(configurations), method="generate_notations.sample_configurations"))
        return configurations, [], counts | dict(evaluated_configurations=len(configurations))
    if family.published:
        _, domain_cfgs = enumerate_uvl_configurations(source_uvl)
        assert len(domain_cfgs) == domain_configurations(family.spec), family.key
        configurations = [{**d, **n} for d in domain_cfgs for n in notation_choices()]
    else:
        _, configurations = enumerate_uvl_configurations(Path(fam.featureModel.uvlPath))
        domain_cfgs = configurations
    return configurations, domain_cfgs, dict(valid_configurations=len(configurations),
                                             evaluated_configurations=len(configurations))


def notation_choices() -> list[dict[str, bool]]:
    """The ten valid assignments of the notation subtree (Notation mandatory, or-group, Quoted => Textual)."""
    choices = []
    for graphical, textual in ((True, False), (False, True), (True, True)):
        for quoted in (False, True) if textual else (False,):
            for identifiers in (False, True):
                choices.append({NOTATION: True, GRAPHICAL: graphical, TEXTUAL: textual, QUOTED: quoted,
                                IDENTIFIERS: identifiers})  # fmt: skip
    assert len(choices) == NOTATION_FACTOR
    return choices


def fresh_grammar_dir(key: str) -> Path:
    directory = GRAMMARS / key.replace("/", "__")
    directory.mkdir(parents=True, exist_ok=True)
    for old in directory.glob("*.langium"):
        old.unlink()
    return directory


def selected(cfg: dict[str, bool]) -> list[str]:
    return sorted(f for f, on in cfg.items() if on)


@dataclass
class GroupTally:
    """Counts over the active module sets of one family, each weighted by its number of configurations."""

    fam: Any
    model: Any  # the family's compatibility model (symbolic outcome per configuration)
    enumerated: bool  # every configuration evaluated (not a sample): the RQ1 counts are taken
    grammar_dir: Path
    outcomes: Counter[str] = field(default_factory=Counter)
    outcome_sets: Counter[str] = field(default_factory=Counter)
    symbolic_disagreements: int = 0
    disagreement_examples: list[dict[str, Any]] = field(default_factory=list)
    ill_formed: int = 0
    well_formed: int = 0
    exact: int = 0
    exact_outside_reasons: Counter[str] = field(default_factory=Counter)
    failing_properties: Counter[str] = field(default_factory=Counter)
    addressability_kinds: Counter[str] = field(default_factory=Counter)
    addressability_kinds_undetermined: Counter[str] = field(default_factory=Counter)
    addressability_examples: dict[str, dict[str, Any]] = field(default_factory=dict)
    structural_messages: Counter[str] = field(default_factory=Counter)
    structural_examples: dict[str, list[str]] = field(default_factory=dict)
    distinct: dict[str, dict[str, Any]] = field(default_factory=dict)  # distinct compatible products by signature
    relevant: set[str] = field(default_factory=set)  # modules active in some compatible product
    all_valid_units: int = 0
    all_valid_intentions: int = 0
    grammar_names: dict[str, str] = field(default_factory=dict)  # grammar body -> file name
    rows: list[dict[str, Any]] = field(default_factory=list)
    limits: list[dict[str, Any]] | None = None  # limits.json of a published family (None: constructed family)
    adapted: bool = False
    unmatched_findings: Counter[str] = field(default_factory=Counter)  # coverage/initialization outside limits.json
    unbound_named_targets: Counter[str] = field(default_factory=Counter)  # unbound sites whose target has a name
    clauses: list[str] = field(default_factory=list)  # exported clauses of a published family

    def add(self, index: int, modules: list[str], members: list[dict[str, bool]], product: Any, context: dict[str, Any],
            report: dict[str, Any]) -> None:  # fmt: skip
        n, outcome = len(members), report["outcome"]
        structural = sorted(set(composition_errors(product)) | set(report["structural"]))
        representative = selected(members[0])
        row: dict[str, Any] = dict(group=index, modules=modules, configurations=n, representative=representative,
                                   outcome=outcome, well_formed=not structural, exact=bool(report["exact_fragment"]))  # fmt: skip
        self.outcomes[outcome] += n
        self.outcome_sets[outcome] += 1
        self.compare_with_symbolic(members, outcome)
        self.count_exact(report, structural, n)
        if structural:
            self.count_structural(structural, representative, n)
        else:
            self.count_properties(report, modules, representative, n)
        if self.enumerated:
            self.count_units(product, row, n)
            if outcome == "COMPATIBLE":
                self.record_compatible(product, context, row, n)
        if self.limits is not None and outcome != "COMPATIBLE":
            row["causes"] = self.causes(product, report, structural, n)
            # clauses that some member falsifies (members share the active modules, not the source features)
            chosen = [set(selected(m)) for m in members] if self.clauses else []
            row["falsifies"] = [i for i, c in enumerate(self.clauses) if any(not clause_holds(c, s) for s in chosen)]
        self.rows.append(row)

    def causes(self, product: Any, report: dict[str, Any], structural: list[str], n: int) -> list[str]:
        """Causes of the established findings of a published product (CLAUSE_CAUSES)."""
        out: set[str] = {"source"} if structural else set()
        for prop in ("coverage", "initialization"):
            for message in report[prop]:
                if self.within_limits(message):
                    out.add("limit")
                elif self.adapted:
                    out.add("source")  # the published notation
                else:
                    self.unmatched_findings[normalize(message)] += n
                    out.add("limit")  # a generated notation: counted as unmatched, never as a source finding
        for message in report["addressability"]:
            kind = addressability_kind(message)
            out.add("port" if kind == "lexical" else "source")
            if kind == "unbound" and unbound_target_named(product, message):
                self.unbound_named_targets[normalize(message)] += n
        return sorted(out)

    def within_limits(self, message: str) -> bool:
        """A coverage or initialization finding that limits.json explains (class, attribute, kind)."""
        assert self.limits is not None
        if m := re.search(r"(?:Public|Required) feature '([^'.]+)\.([^']+)'", message):
            cls, feat, kinds = m[1], m[2], COVERAGE_INIT_KINDS["feature"]
        elif m := re.search(r"representation for required class '([^']+)'", message):
            cls, feat, kinds = m[1], None, COVERAGE_INIT_KINDS["class"]
        elif m := re.search(r"required features of '([^']+)'|Enabled constructor '[^']*' for '([^']+)'", message):
            cls, feat, kinds = m[1] or m[2], None, COVERAGE_INIT_KINDS["init"]
        else:
            return False
        return any(e["class"] == cls and e["kind"] in kinds
                   and (feat is None or e["feature"] in (feat, None) or e["kind"] != "unlabeled_attribute")
                   for e in self.limits)  # fmt: skip

    def compare_with_symbolic(self, members: list[dict[str, bool]], outcome: str) -> None:
        for cfg in members:
            symbolic = evaluate_compat_outcome(self.model, cfg)
            if symbolic != outcome:
                self.symbolic_disagreements += 1
                if len(self.disagreement_examples) < EXAMPLES_KEPT:
                    self.disagreement_examples.append(dict(selected=selected(cfg), product=outcome, symbolic=symbolic))

    def count_exact(self, report: dict[str, Any], structural: list[str], n: int) -> None:
        if report["exact_fragment"]:
            self.exact += n
        else:
            reason = "structural failure" if structural else (report["exact_fragment_failure_reasons"] or ["?"])[0]
            self.exact_outside_reasons[normalize(reason)] += n

    def count_structural(self, messages: list[str], representative: list[str], n: int) -> None:
        self.ill_formed += n
        for message in messages:
            self.structural_messages[message] += n
            self.structural_examples.setdefault(message, representative)

    def count_properties(self, report: dict[str, Any], modules: list[str], representative: list[str], n: int) -> None:
        self.well_formed += n
        self.failing_properties["+".join(p for p in PROPS if report[p]) or "none"] += n
        proved = {addressability_kind(m) for m in report["addressability"]}
        for kind in proved:
            self.addressability_kinds[kind] += n
            self.addressability_examples.setdefault(kind, dict(representative=representative, modules=modules,
                findings=[m for m in report["addressability"] if addressability_kind(m) == kind]))  # fmt: skip
        for kind in {addressability_kind(m) for m in report["undetermined"]} - proved:
            self.addressability_kinds_undetermined[kind] += n
            self.addressability_examples.setdefault(f"undetermined_{kind}", dict(representative=representative,
                modules=modules, findings=[m for m in report["undetermined"] if addressability_kind(m) == kind]))  # fmt: skip

    def count_units(self, product: Any, row: dict[str, Any], n: int) -> None:
        """Units of every valid product, for the all-valid comparison."""
        try:
            self.all_valid_units += n * product_units(self.fam, product).total()
            self.all_valid_intentions += n * len(UnitKeys(self.fam).intentions(product.intentions))
        except Exception as exc:  # recorded, never silently dropped
            row["count_error"] = f"{type(exc).__name__}: {exc}"

    def record_compatible(self, product: Any, context: dict[str, Any], row: dict[str, Any], n: int) -> None:
        signature = row["signature"] = canonical_signature(product)
        active = sorted(m.name for m in context["active_mods"])
        if signature not in self.distinct:
            editor = editor_artifacts(product)
            self.distinct[signature] = dict(
                counts=product_units(self.fam, product).counts(),
                intentions=len(UnitKeys(self.fam).intentions(product.intentions)), modules=active, configurations=0,
                editor_generated=editor["generated"], runnable=editor["runnable"],
                runtime_limits=editor["runtime_limits"], grammars=self.write_grammars(editor["grammars"]),
                editor_error=editor.get("error"))  # fmt: skip
        self.distinct[signature]["configurations"] += n
        self.relevant |= set(active)

    def write_grammars(self, bodies: list[str]) -> list[str]:
        """Write each distinct grammar of the family once, named by its order of appearance."""
        names = []
        for body in bodies:
            if body not in self.grammar_names:
                name = self.grammar_names[body] = f"G{len(self.grammar_names)}"
                (self.grammar_dir / f"{name}.langium").write_text(f"grammar {name}\n{body}", encoding="utf-8")
            names.append(self.grammar_names[body])
        return names

    def fields(self) -> dict[str, Any]:
        return dict(
            ill_formed=self.ill_formed, well_formed=self.well_formed, exact=self.exact,
            exact_outside_reasons=dict(self.exact_outside_reasons), outcomes=dict(self.outcomes),
            outcomes_module_sets=dict(self.outcome_sets), symbolic_product_disagreements=self.symbolic_disagreements,
            disagreement_examples=self.disagreement_examples, failing_properties=dict(self.failing_properties),
            addressability_kinds=dict(self.addressability_kinds),
            addressability_kinds_undetermined=dict(self.addressability_kinds_undetermined),
            addressability_examples=self.addressability_examples,
            structural_messages=dict(self.structural_messages), structural_examples=self.structural_examples,
            unmatched_findings=dict(self.unmatched_findings), unbound_named_targets=dict(self.unbound_named_targets),
        )  # fmt: skip


def clause_holds(clause: str, chosen: set[str]) -> bool:
    """Truth of an exported clause (a disjunction of literals, or a contradiction `F & !F`) in a configuration."""
    if " & " in clause:
        return False
    return any((lit[1:] not in chosen) if lit.startswith("!") else (lit in chosen)
               for lit in (x.strip() for x in clause.split("|")))  # fmt: skip


def clause_causes(clauses: list[str], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Cause of each exported clause: the first of CLAUSE_CAUSES among the causes of the module sets with a
    configuration that falsifies it (each such set is incompatible or ill-formed, since the clause is entailed)."""
    by_cause: dict[str, list[str]] = {c: [] for c in (*CLAUSE_CAUSES, "none")}
    for i, clause in enumerate(clauses):
        found = {c for r in rows if i in r.get("falsifies", []) for c in r.get("causes", [])}
        by_cause[next((c for c in CLAUSE_CAUSES if c in found), "none")].append(clause)
    return dict(by_cause={c: len(v) for c, v in by_cause.items()}, items_by_cause=by_cause)


def unbound_target_named(product: Any, message: str) -> bool:
    """Whether the target class of an unbound site has a name-like attribute in the product (expected: never, since
    the notations bind every site whose target has one)."""
    m = re.search(r"no ScopeBinding for active site '([^']+)'", message)
    if m is None:
        return False
    for tf in product.grammarFragments:
        for pr in tf.productions:
            for n in ([pr.body, *pr.body.eAllContents()] if pr.body is not None else []):
                if n.eClass.name == "ReferenceSite" and n.id == m[1] and n.targetType is not None:
                    return any(a.name.lower() in NAME_LIKE for a in n.targetType.eAllAttributes())
    return False


def addressability_kind(message: str) -> str:
    """Kind of an addressability finding: lexical, missing name, ambiguity, unbound (no binding: Lemma 1's
    declaration condition), or other."""
    if "no ScopeBinding for active site" in message:
        return "unbound"
    if "naming presence not forced" in message:
        return "missing_name"
    if "missing global uniqueness" in message:
        return "ambiguity"
    if re.search(r"accepts '.*' but '.*' admits", message):
        return "lexical"
    return "other"


def normalize(message: str) -> str:
    return re.sub(r"[0-9a-f]{8,}|\d+", "#", message)


def editor_artifacts(product: Any) -> dict[str, Any]:
    """What ``generate_editor_from_derived`` writes, built in memory: the descriptor's verdicts and the grammar
    bodies (without their ``grammar`` line, so equal grammars are compiled once)."""
    try:
        descriptor = build_product_descriptor(product)
        document_types = list(product.documentTypes)
        has_productions = any(len(tf.productions) > 0 for tf in product.grammarFragments)
        bodies = []
        if document_types or has_productions:
            bodies = [_build_langium_grammar(product, dt).split("\n", 1)[1] for dt in document_types or [None]]
        limits = unsupported_textual_structure(descriptor.get("textual"))
        return dict(generated=True, runnable=bool(descriptor.get("runnable")), runtime_limits=limits, grammars=bodies)
    except Exception as exc:  # recorded: the product has no generated editor
        return dict(generated=False, error=f"{type(exc).__name__}: {exc}", grammars=[], runtime_limits=[], runnable=False)


def unsupported_textual_structure(textual: dict[str, Any] | None) -> list[str]:
    """Mirror of ``unsupportedTextualStructure`` in ``workbench/runtime/server.ts`` (static runtime limit)."""
    rules_by_class: Counter[str] = Counter()
    sites_by_reference: Counter[str] = Counter()
    for rule in (textual or {}).get("rules", []) or []:
        if not rule.get("constructs_class"):
            continue
        rules_by_class[rule["constructs_class"]] += 1
        for element in rule.get("elements", []) or []:
            if element.get("kind") == "cross_ref" and element.get("feature"):
                sites_by_reference[f"{rule['constructs_class']}.{element['feature']}"] += 1
    return [f"{n} textual rules construct class '{c}'" for c, n in rules_by_class.items() if n > 1] + [
        f"{n} reference sites for '{r}'" for r, n in sites_by_reference.items() if n > 1
    ]


# --- RQ1 of one family ------------------------------------------------------------------------------------


def reuse(fam: Any, tally: GroupTally, domain: dict[str, Any]) -> dict[str, Any]:
    """Modular against separate specification: notation units, total units, all valid products, sharing, editors."""
    modules = list(fam.modules)
    units = {name: u.counts() for name, u in per_module_units(fam, modules).items()}
    overhead_breakdown = overhead(fam, Path(fam.featureModel.uvlPath))
    overhead_total = sum(overhead_breakdown.values())
    modular_intentions = len(set().union(*(UnitKeys(fam).intentions(m.intentions) for m in modules)))
    products = tally.distinct.values()
    separate = {c: sum(p["counts"][c] for p in products) for c in CATEGORIES}
    separate_intentions = sum(p["intentions"] for p in products)
    authored = {c: sum(units[m][c] for m in tally.relevant) for c in CATEGORIES}
    authored_full = {c: sum(units[m.name][c] for m in modules) for c in CATEGORIES}
    notation_modular = sum(authored[c] for c in NOTATION_CATS)
    notation_separate = sum(separate[c] for c in NOTATION_CATS)
    modular_total = sum(authored.values()) + overhead_total + modular_intentions
    separate_total = sum(separate.values()) + separate_intentions
    return dict(
        compatible_configurations=tally.outcomes["COMPATIBLE"], distinct_compatible=len(tally.distinct),
        domain=domain,
        notation=dict(modular=notation_modular, separate=notation_separate,
                      reduction=reduction(notation_modular, notation_separate)),
        total=dict(modular_units=sum(authored.values()), overhead=overhead_total, overhead_breakdown=overhead_breakdown,
                   modular_intentions=modular_intentions, modular=modular_total, separate_units=sum(separate.values()),
                   separate_intentions=separate_intentions, separate=separate_total,
                   reduction=reduction(modular_total, separate_total)),
        all_valid=dict(modular=sum(authored_full.values()) + overhead_total + modular_intentions,
                       separate=tally.all_valid_units + tally.all_valid_intentions),
        shared=shared_units(modules, units, products),
        editors=editor_summary(products),
        relevant_modules=sorted(tally.relevant), categories_modular=authored, categories_separate=separate,
    )  # fmt: skip


def shared_units(modules: list[Any], units: dict[str, dict[str, int]], products: Any) -> dict[str, Any]:
    """Authored units used by two or more distinct compatible products (denominator: every authored unit)."""
    usage = Counter(m for p in products for m in p["modules"])
    shared = sum(sum(units[m.name].values()) for m in modules if usage[m.name] >= 2)
    authored = sum(sum(units[m.name].values()) for m in modules)
    return dict(units_shared=shared, units_authored=authored, share=share(shared, authored))


def editor_summary(products: Any) -> dict[str, Any]:
    products = list(products)
    return dict(products=len(products), generated=sum(p["editor_generated"] for p in products),
                within_runtime_limits=sum(p["editor_generated"] and p["runnable"] and not p["runtime_limits"]
                                          for p in products),
                runtime_limit_examples=sorted({m for p in products for m in p["runtime_limits"]})[:10])  # fmt: skip


def share(part: int, whole: int) -> float | None:
    # six decimals: the paper prints shares as percentages with one decimal, and four decimals would round twice
    # (7,856 / 15,920 = 0.493467 -> 0.4935 -> 49.4 instead of 49.3)
    return round(part / whole, 6) if whole else None


def domain_side(hlpl: Path, configurations: list[dict[str, bool]]) -> dict[str, Any]:
    """Domain reduction over the source's own configurations (phase-1 family, no notation): distinct
    structurally well-formed domain products by their AS units, against the authored AS units of the
    modules active in some of them."""
    reg, fam, _ = load_hlpl_family(hlpl)
    groups = group_by_active_modules(fam, configurations)
    distinct: dict[tuple, int] = {}  # AS keys of a distinct domain product -> its AS units
    relevant: set[str] = set()
    ill_configurations = 0
    ill_messages: Counter[str] = Counter()
    ill_examples: dict[str, list[str]] = {}
    for index, members in reg.released(enumerate(groups.values())):
        product, context = derive_product_direct(
            reg, fam, make_feature_configuration(reg, fam.featureModel, members[0], cfg_id=f"d{index}"))
        report = analyze_product_ecore(reg, fam, product, context)
        structural = sorted(set(composition_errors(product)) | set(report["structural"]))
        if structural:
            ill_configurations += len(members)
            for message in structural:
                ill_messages[message] += len(members)
                ill_examples.setdefault(message, selected(members[0]))
        else:
            units = product_units(fam, product)
            keys = units.sorted_keys()
            distinct[tuple(tuple(keys[c]) for c in AS_CATS)] = sum(units.counts()[c] for c in AS_CATS)
            relevant |= {m.name for m in context["active_mods"]}
    units = {name: u.counts() for name, u in per_module_units(fam, list(fam.modules)).items()}
    modular = sum(units[m][c] for m in relevant for c in AS_CATS)
    separate = sum(distinct.values())
    return dict(source_configurations=len(configurations), module_sets=len(groups),
                ill_formed_configurations=ill_configurations, ill_formed_messages=dict(ill_messages),
                ill_formed_examples=ill_examples, distinct_domain_products=len(distinct), modular=modular,
                separate=separate, reduction=reduction(modular, separate))  # fmt: skip


# --- grammar compilation ------------------------------------------------------------------------------------


def compile_grammars(keys: list[str]) -> dict[str, dict[str, list[str]]]:
    """Langium grammar front end on every distinct grammar (``workbench/runtime/check_grammars.ts``)."""
    results: dict[str, dict[str, list[str]]] = {}
    for key in cli.bar(keys, "grammars", unit="families"):
        directory = GRAMMARS / key.replace("/", "__")
        if not directory.exists() or not any(directory.glob("*.langium")):
            results[key] = {}
            continue
        proc = subprocess.run(["bun", "run", "runtime/check_grammars.ts", str(directory)], cwd=WORKBENCH,
                              capture_output=True, text=True, encoding="utf-8", check=False)  # fmt: skip
        if proc.returncode != 0:
            raise RuntimeError(proc.stdout + proc.stderr)
        results[key] = json.loads(proc.stdout.strip().splitlines()[-1])["results"]
    return results


def langium_generate_crosscheck(compiled: dict[str, dict[str, list[str]]], per_family: int = 1) -> list[dict[str, Any]]:
    """The real ``langium generate`` on a fixed-seed sample of grammars (one per family), compared with the
    front-end verdict."""
    rng = random.Random(LANGIUM_SAMPLE_SEED)
    cli = WORKBENCH / "node_modules" / ".bin" / "langium.exe"
    command = [str(cli), "generate"] if cli.exists() else ["bunx", "langium", "generate"]
    rows = []
    for key, results in compiled.items():
        if not results:
            continue
        for name in rng.sample(sorted(results), min(per_family, len(results))):
            generated = langium_generates(GRAMMARS / key.replace("/", "__") / name, command)
            front_end_ok = not results[name]
            rows.append(dict(family=key, grammar=name, front_end_ok=front_end_ok, langium_generate_ok=generated,
                             agree=generated == front_end_ok))  # fmt: skip
    return rows


def langium_generates(grammar: Path, command: list[str]) -> bool:
    with tempfile.TemporaryDirectory() as td:
        shutil.copy(grammar, Path(td) / grammar.name)
        config = dict(projectName="check", languages=[dict(id="check", grammar=grammar.name, fileExtensions=[".check"])],
                      out="generated")  # fmt: skip
        (Path(td) / "langium-config.json").write_text(json.dumps(config), encoding="utf-8")
        proc = subprocess.run(command, cwd=td, capture_output=True, text=True, check=False)
        return proc.returncode == 0 and (Path(td) / "generated").exists()


# --- tables -------------------------------------------------------------------------------------------------


def aggregate() -> dict[str, Any]:
    records = [read_family_record(k) for k in all_keys()]
    reference = read_json(OUT / "reference.json", {})
    compiled = read_json(OUT / "grammar_compilation.json", {"results": {}})["results"]
    rows = [table_row(f"{SOURCES[s][0]} {SOURCES[s][1]}", [r for r in records if r["source"] == s], compiled, reference)
            for s in SOURCES]  # fmt: skip
    rows.append(table_row("Pooled D1-D5", [r for r in records if r["source"] != "constructed"], compiled, reference))
    family_rows = [table_row(f"{r['sid']} {r['display']}", [r], compiled, reference) for r in records]
    return dict(sources=rows, families=family_rows, records=records)


def read_json(path: Path, default: Any) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def table_row(group: str, records: list[dict[str, Any]], compiled: dict[str, Any], reference: dict[str, Any],
              ) -> dict[str, Any]:  # fmt: skip
    """One row of the corpus tables. Counts over configurations and products use the enumerated families only;
    family sizes and exported clauses use every family."""
    full = [r for r in records if not r["sampled"]]
    references = [reference.get(r["key"], {}) for r in full]

    def total(*path: str) -> int:
        return sum(nested(r, path) for r in full)

    def count(name: str, key: str) -> int:
        return sum(r[name].get(key, 0) for r in full)

    def well_formed_outcome(outcome: str) -> int:  # "outcomes" also count the ill-formed configurations
        return sum(g["configurations"] for r in full for g in r["groups"] if g["well_formed"] and g["outcome"] == outcome)

    distinct = total("rq1", "distinct_compatible")
    row: dict[str, Any] = dict(
        group=group, families=len(records), families_enumerated=len(full),
        families_adapted=sum(bool(r.get("adapted")) for r in records),  # families with hand-adapted notations
        avg_source_features=round(sum(r["source_features"] for r in records) / len(records), 1),
        avg_classes=round(sum(r["classes"] for r in records) / len(records), 1),
        valid=total("valid_configurations"), ill_formed=total("ill_formed"), well_formed=total("well_formed"),
        **{o.lower(): count("outcomes", o) for o in OUTCOMES},
        **{f"well_formed_{o.lower()}": well_formed_outcome(o) for o in OUTCOMES},
        exact=total("exact"), exact_share=share(total("exact"), total("valid_configurations")),
        module_sets=total("module_sets"), distinct_compatible=distinct,
        domain_modular=total("rq1", "domain", "modular"), domain_separate=total("rq1", "domain", "separate"),
        source_configurations=total("rq1", "domain", "source_configurations"),
        distinct_domain_products=total("rq1", "domain", "distinct_domain_products"),
        notation_modular=total("rq1", "notation", "modular"), notation_separate=total("rq1", "notation", "separate"),
        total_modular=total("rq1", "total", "modular"), total_separate=total("rq1", "total", "separate"),
        all_valid_modular=total("rq1", "all_valid", "modular"), all_valid_separate=total("rq1", "all_valid", "separate"),
        shared_units=total("rq1", "shared", "units_shared"), authored_units=total("rq1", "shared", "units_authored"),
        editors_generated=total("rq1", "editors", "generated"), grammars_compiled=compiled_products(full, compiled),
        within_runtime_limits=total("rq1", "editors", "within_runtime_limits"),
        clauses=sum(r["clauses"]["total"] for r in records),
        **{f"clauses_{o}": sum(r["clauses"]["by_origin"].get(o, 0) for r in records) for o in CLAUSE_ORIGINS},
        **{f"clauses_cause_{c}": sum(r["clauses"].get("by_cause", {}).get(c, 0) for r in records)
           for c in (*CLAUSE_CAUSES, "none")},
        unmatched_findings=sum(sum(r.get("unmatched_findings", {}).values()) for r in records),
        unbound_named_targets=sum(sum(r.get("unbound_named_targets", {}).values()) for r in records),
        **{f"addr_{k}": count("addressability_kinds", k) for k in ADDRESSABILITY_KINDS},
        **{f"addr_undetermined_{k}": count("addressability_kinds_undetermined", k) for k in ADDRESSABILITY_KINDS},
        only_coverage=count("failing_properties", "coverage"),
        only_initialization=count("failing_properties", "initialization"),
        only_addressability=count("failing_properties", "addressability"),
        symbolic_product_disagreements=total("symbolic_product_disagreements"),
        reference_products=sum(x.get("projected", 0) for x in references),
        reference_untranslated=sum(x.get("untranslated", 0) for x in references),
        # sets of active modules given to the reference semantics (every set of a family, or its fixed-seed
        # sample): the translated ones plus the untranslated ones
        reference_considered=sum(x.get("projected", 0) + x.get("untranslated", 0) for x in references),
        reference_disagreements=sum(x.get("disagreements", 0) for x in references),
        reference_structural_disagreements=sum(x.get("structural_disagreements", 0) for x in references),
    )  # fmt: skip
    row["domain_reduction"] = reduction(row["domain_modular"], row["domain_separate"])
    row["notation_reduction"] = reduction(row["notation_modular"], row["notation_separate"])
    row["total_reduction"] = reduction(row["total_modular"], row["total_separate"])
    row["all_valid_reduction"] = reduction(row["all_valid_modular"], row["all_valid_separate"])
    for side in ("domain", "notation", "total"):  # range over the enumerated families with a reduction
        values = [v for r in full
                  if (v := reduction(nested(r, ("rq1", side, "modular")), nested(r, ("rq1", side, "separate")))) is not None]  # fmt: skip
        row[f"{side}_reduction_min"] = min(values, default=None)
        row[f"{side}_reduction_max"] = max(values, default=None)
    row["shared_share"] = share(row["shared_units"], row["authored_units"])
    # specification effort: the modular specification of a family against one of its distinct compatible products
    # (average size: the separate specifications over the distinct products), per enumerated family with products
    effort = [(nested(r, ("rq1", "total", "modular")), nested(r, ("rq1", "total", "separate")) / d)
              for r in full if (d := nested(r, ("rq1", "distinct_compatible")))]  # fmt: skip
    row["effort_families"] = len(effort)
    # families, sampled ones included, in which the symbolic analysis classifies no configuration as compatible
    row["families_without_compatible"] = sum(not r["symbolic_satisfiable"]["COMPATIBLE"] for r in records)
    # limits of the generated notations (limits.json of the published families that are not hand-adapted)
    limits = Counter(e["kind"] for r in records if r["source"] != "constructed" and not r.get("adapted")
                     for e in json.loads((CorpusFamily(r["key"]).hlpl.parent / "limits.json").read_text(encoding="utf-8")))
    for kind in LIMIT_KINDS:
        row[f"limits_{kind}"] = limits[kind]
    row["effort_product_avg"] = round(sum(a for _, a in effort) / len(effort), 1) if effort else None
    row["effort_modular_avg"] = round(sum(m for m, _ in effort) / len(effort), 1) if effort else None
    ratios = [m / a for m, a in effort]
    row["effort_ratio_min"] = round(min(ratios), 4) if ratios else None
    row["effort_ratio_max"] = round(max(ratios), 4) if ratios else None
    row["decided"] = row["well_formed_compatible"] + row["well_formed_incompatible"]
    row["decided_share"] = share(row["decided"], row["well_formed"])
    row["exact_share_well_formed"] = share(row["exact"], row["well_formed"])  # exact products are well-formed
    # decisions outside the exact fragment (inside it, Theorem 3 rules out undetermined outcomes; exact_undecided
    # checks that on the data and is expected to be 0)
    exact_groups = [g for r in full for g in r["groups"] if g["exact"] and g["well_formed"]]
    row["exact_decided"] = sum(g["configurations"] for g in exact_groups if g["outcome"] in ("COMPATIBLE", "INCOMPATIBLE"))
    row["exact_undecided"] = sum(g["configurations"] for g in exact_groups) - row["exact_decided"]
    row["decided_outside_exact"] = row["decided"] - row["exact_decided"]
    row["decided_outside_exact_share"] = share(row["decided_outside_exact"], row["decided"])
    # incompatible well-formed products whose only violated property is addressability
    row["only_addressability_share"] = share(row["only_addressability"], row["well_formed_incompatible"])
    # the rest of the partition of the incompatible well-formed products: one violated property each, or several
    row["only_coverage_share"] = share(row["only_coverage"], row["well_formed_incompatible"])
    row["only_initialization_share"] = share(row["only_initialization"], row["well_formed_incompatible"])
    row["several_properties"] = row["well_formed_incompatible"] - sum(row[f"only_{p}"] for p in PROPS)
    row["several_properties_share"] = share(row["several_properties"], row["well_formed_incompatible"])
    for name in ("editors_generated", "grammars_compiled", "within_runtime_limits"):
        row[f"{name}_share"] = share(row[name], distinct)
    # decision rate outside the exact fragment: decided among the well-formed products outside it
    row["well_formed_outside_exact"] = row["well_formed"] - sum(g["configurations"] for g in exact_groups)
    row["decided_outside_exact_rate"] = share(row["decided_outside_exact"], row["well_formed_outside_exact"])
    # per-family distributions next to the pooled shares: median of the unrounded family-level shares over the
    # enumerated families with a denominator, and the families at both ends
    def well_formed_decided(r: dict[str, Any]) -> int:
        return sum(g["configurations"] for g in r["groups"]
                   if g["well_formed"] and g["outcome"] in ("COMPATIBLE", "INCOMPATIBLE"))  # fmt: skip

    decision = [(well_formed_decided(r), r["well_formed"]) for r in full if r["well_formed"]]
    row.update(family_distribution("decided", decision))
    runtime = [(nested(r, ("rq1", "editors", "within_runtime_limits")), d)
               for r in full if (d := nested(r, ("rq1", "distinct_compatible")))]  # fmt: skip
    row.update(family_distribution("within_runtime_limits", runtime))
    totals = [(m, s) for r in full if (s := nested(r, ("rq1", "total", "separate")))
              for m in [nested(r, ("rq1", "total", "modular"))]]  # fmt: skip
    row["total_reduction_median"] = round(statistics.median(1 - m / s for m, s in totals), 4) if totals else None
    # pooled total sizes over the same families: total_modular also counts the families without distinct compatible
    # products, whose separate size is 0; the paired columns keep the families with a separate size
    row["total_modular_paired"] = sum(m for m, _ in totals)
    row["total_reduction_paired"] = reduction(row["total_modular_paired"], row["total_separate"])
    # distinct compatible products by notation (graphical modules only, textual modules only, both: hybrid) and
    # those within the limits of the editor runtime; notation modules carry the prefixes of the generator's KINDS,
    # which the hand-adapted notations share (the constructed families name their modules freely: empty)
    published = all(r["source"] != "constructed" for r in full)
    for name, count_, within in notation_breakdown(full):
        row[f"distinct_compatible_{name}"] = count_ if published else None
        row[f"within_runtime_limits_{name}"] = within if published else None
        row[f"within_runtime_limits_{name}_share"] = share(within, count_) if published else None
    # enumerated families with a well-formed product whose only violated property is the given one
    for prop in ("coverage", "initialization", "addressability"):
        row[f"families_only_{prop}"] = sum(r["failing_properties"].get(prop, 0) > 0 for r in full)
    # reference semantics over every family, the sampled ones included (the reference_* columns above count the
    # enumerated families only): fixed-seed samples of sets of active modules (corpus_reference)
    every = [reference.get(r["key"], {}) for r in records]
    row["reference_all_products"] = sum(x.get("projected", 0) for x in every)
    row["reference_all_untranslated"] = sum(x.get("untranslated", 0) for x in every)
    row["reference_all_considered"] = row["reference_all_products"] + row["reference_all_untranslated"]
    row["reference_all_disagreements"] = sum(x.get("disagreements", 0) for x in every)
    row["reference_all_structural_disagreements"] = sum(x.get("structural_disagreements", 0) for x in every)
    return row


NOTATION_MODULE_PREFIXES = {kind: next(f"{p}_" for p, (feature, _) in KINDS.items() if feature == kind)
                            for kind in (GRAPHICAL, TEXTUAL)}  # fmt: skip


def notation_breakdown(full: list[dict[str, Any]]) -> list[tuple[str, int, int]]:
    """(name, distinct compatible products, those within the runtime limits) for the products with graphical
    notation modules only, textual ones only, and both (hybrid)."""
    counts: Counter[tuple[bool, bool]] = Counter()
    within: Counter[tuple[bool, bool]] = Counter()
    for r in full:
        for p in r["distinct_products"].values():
            key = (any(m.startswith(NOTATION_MODULE_PREFIXES[GRAPHICAL]) for m in p["modules"]),
                   any(m.startswith(NOTATION_MODULE_PREFIXES[TEXTUAL]) for m in p["modules"]))  # fmt: skip
            counts[key] += 1
            within[key] += bool(p["editor_generated"] and p["runnable"] and not p["runtime_limits"])
    if counts[(False, False)] and all(r["source"] != "constructed" for r in full):
        raise SystemExit(f"{counts[(False, False)]} distinct compatible products without notation modules")
    names = {(True, False): "graphical_only", (False, True): "textual_only", (True, True): "hybrid"}
    return [(n, counts[k], within[k]) for k, n in names.items()]


def family_distribution(name: str, counts: list[tuple[int, int]]) -> dict[str, Any]:
    """Per-family shares part/whole (whole > 0): their median (unrounded shares, rounded once), the number of
    families, and how many have every product (all) or none (none)."""
    return {f"{name}_share_median": round(statistics.median(p / w for p, w in counts), 4) if counts else None,
            f"{name}_families": len(counts), f"{name}_families_all": sum(p == w for p, w in counts),
            f"{name}_families_none": sum(p == 0 for p, _ in counts)}  # fmt: skip


def nested(record: dict[str, Any], path: tuple[str, ...]) -> Any:
    for key in path:
        record = record[key]
    return record


def compiled_products(records: list[dict[str, Any]], compiled: dict[str, Any]) -> int:
    """Distinct compatible products with a generated editor whose every grammar compiles."""
    return sum(bool(p["editor_generated"]) and all(not compiled.get(r["key"], {}).get(f"{g}.langium", ["missing"])
                                                   for g in p["grammars"])
               for r in records for p in r.get("distinct_products", {}).values())  # fmt: skip


def provenance_summary() -> dict[str, Any]:
    """Deviation counts of the port, read from each family's ``corpus/.../PROVENANCE.md`` (section
    ``### <title> (<n>)``, titles from ``port_corpus.DEV_TITLES``)."""
    kind_of_title = {t: k for k, t in DEV_TITLES.items()}
    per_family: dict[str, dict[str, int]] = {}
    for spec in FAMILIES:
        text = (family_dir(spec) / "PROVENANCE.md").read_text(encoding="utf-8")
        per_family[f"{spec.source}/{spec.label}"] = {
            kind_of_title[m.group(1)]: int(m.group(2))
            for m in re.finditer(r"^### (.+) \((\d+)\)$", text, re.M) if m.group(1) in kind_of_title
        }  # fmt: skip
    totals: Counter[str] = Counter()
    families_with: Counter[str] = Counter()
    for counts in per_family.values():
        totals.update(counts)
        families_with.update(k for k, v in counts.items() if v)
    return dict(totals=dict(totals), families_with=dict(families_with), per_family=per_family,
                adapted=[f"{s.source}/{s.label}" for s in FAMILIES if is_adapted(s)])


if __name__ == "__main__":
    main()
