"""Reference semantics on the corpus products (RQ2: disagreements among the analyses).

For every family evaluated by ``evaluation.corpus_evaluation`` (records in ``results/corpus/
families/``), the product of every active module set is derived again, projected onto the mathematical
definitions (``evaluation.audit_semantic_fragment.project``: the same projection and the same Lean evaluator
as the semantic audit of the constructed families), and evaluated by the Lean reference semantics. Equal
projections are evaluated once. A product the projection refuses is counted as untranslated, with the
reason. A family with more than ``REF_SAMPLE`` active module sets is evaluated on a fixed-seed sample of
them (``REF_SEED``; Lean elaborates about 0.25-0.6 s per product); MERLIN-TSE RoleBasedModelling's module
sets are those of its fixed-seed configuration sample.

Run after the evaluation: ``uv run python -m evaluation.corpus_reference``; writes
``results/corpus/reference.json`` (per family: projected and untranslated products,
disagreements with the product-level analysis, witnesses of addressability failures) and the Lean inputs
and logs under ``results/corpus_reference/``.
"""

from __future__ import annotations

import json
import random
import subprocess
import time
from collections import Counter
from pathlib import Path
from typing import Any

from authoring.hlpl_parser import load_hlpl_family
from composition.direct_derive import derive_product_direct, make_feature_configuration
from models.ecore_registry import families_released
from models.paths import PROOFS, RESULTS

from evaluation import cli
from evaluation.audit_semantic_fragment import (
    lean_program,
    project,
    render,
    site_catalog,
)
from evaluation.corpus_evaluation import OUT, CorpusFamily, all_keys, read_family_record

WORK = RESULTS / "corpus" / "reference"
CHUNK = 400  # Lean cases per evaluator file
REF_SAMPLE, REF_SEED = 200, 2027  # active module sets per family (all of them when there are at most 200)
EXAMPLES_KEPT = 20  # disagreement examples kept per family
WITNESSES_KEPT = 5  # witnesses kept per family, plus the first of every further kind


def main(argv: list[str] | None = None) -> None:
    parser = cli.parser(__doc__)
    parser.add_argument("--only", help="families whose key contains this text")
    cli.add_resume(parser)
    args = parser.parse_args(argv)
    WORK.mkdir(parents=True, exist_ok=True)
    path = OUT / "reference.json"
    keep = path.exists() and (args.only or args.resume)
    results = json.loads(path.read_text(encoding="utf-8")) if keep else {}
    failed = []
    for key in cli.bar(all_keys(), "reference", unit="families"):
        if args.only and args.only not in key:
            continue
        if args.resume and key in results:
            cli.say(f"[resume] {key}: already evaluated, skipped")
            continue
        try:
            results[key] = reference_family(key)
        except Exception as error:  # one family's failure must not discard the others' work
            failed.append(key)
            cli.say(f"FAILED {key}: {str(error)[-500:]}")
            continue
        path.write_text(json.dumps(results, indent=1), encoding="utf-8")
        summary = {k: v for k, v in results[key].items() if k not in ("witnesses", "disagreement_examples")}
        cli.say(json.dumps(summary))
    if failed:
        raise SystemExit(f"{len(failed)} families failed: {failed}; fix and rerun with --resume")


def reference_family(key: str) -> dict[str, Any]:
    started = time.perf_counter()
    record = read_family_record(key)
    groups = record["groups"]
    sampled = len(groups) > REF_SAMPLE
    if sampled:
        groups = sorted(random.Random(REF_SEED).sample(groups, REF_SAMPLE), key=lambda g: g["group"])
    projection = project_groups(CorpusFamily(key).hlpl, groups)
    results = {r.pop("index"): r for r in run_lean(key.replace("/", "__"), projection.cases)} if projection.cases else {}
    tally = ReferenceTally()
    for group, index, catalog in projection.per_group:
        tally.add(group, None if index is None else results[index], catalog)
    return dict(key=key, module_sets=len(record["groups"]), sampled=sampled,
                sample=dict(seed=REF_SEED, size=len(groups)) if sampled else None, lean_cases=len(projection.cases),
                untranslated_reasons=dict(projection.untranslated), **tally.counts,
                disagreement_examples=tally.disagreements, witnesses=tally.witnesses,
                seconds=round(time.perf_counter() - started, 1))  # fmt: skip


class GroupProjection:
    """The distinct Lean cases of the projected groups and, per group, its case index and site catalog."""

    def __init__(self) -> None:
        self.cases: list[str] = []
        self.case_index: dict[str, int] = {}
        self.per_group: list[tuple[dict[str, Any], int | None, Any]] = []
        self.untranslated: Counter[str] = Counter()

    def add(self, group: dict[str, Any], case: str, catalog: dict[str, Any]) -> None:
        self.per_group.append((group, self.case_index.setdefault(case, len(self.case_index)), catalog))
        if len(self.cases) < len(self.case_index):
            self.cases.append(case)

    def refuse(self, group: dict[str, Any], reason: str) -> None:
        self.untranslated[reason.split(":")[0]] += group["configurations"]
        self.per_group.append((group, None, None))


def project_groups(hlpl: Path, groups: list[dict[str, Any]]) -> GroupProjection:
    """Derive each group's representative product again and project it (the family is released after it:
    one process projects every corpus family)."""
    with families_released():
        return _project_groups(hlpl, groups)


def _project_groups(hlpl: Path, groups: list[dict[str, Any]]) -> GroupProjection:
    reg, fam, meta = load_hlpl_family(hlpl)
    features = sorted(meta["feature_map"])
    projection = GroupProjection()
    for g in reg.released(cli.bar(groups, "projection", unit="groups", leave=False)):
        chosen = set(g["representative"])
        cfg = make_feature_configuration(reg, fam.featureModel, {f: f in chosen for f in features}, cfg_id=f"r{g['group']}")
        product, context = derive_product_direct(reg, fam, cfg)
        try:
            language, _ = project(product, context)
            projection.add(g, render(language), site_catalog(product, context))
        except ValueError as error:
            projection.refuse(g, str(error))
    return projection


def run_lean(name: str, cases: list[str]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for start in cli.bar(range(0, len(cases), CHUNK), f"{name} reference semantics", unit="chunks", leave=False):
        source = WORK / f"{name}_{start // CHUNK}.lean"
        source.write_text(lean_program(cases[start:start + CHUNK], first_index=start), encoding="utf-8")
        proc = subprocess.run(["lake", "env", "lean", "--run", str(source)], cwd=PROOFS, capture_output=True,
                              text=True, encoding="utf-8", check=False)  # fmt: skip
        (WORK / f"{source.stem}.log").write_text(proc.stdout + proc.stderr, encoding="utf-8")
        if proc.returncode:
            raise RuntimeError(f"{source}: {(proc.stdout + proc.stderr)[-2000:]}")
        results += [json.loads(line) for line in proc.stdout.splitlines() if line.startswith("{")]
    return results


class ReferenceTally:
    """Agreement of the reference semantics with the product-level analysis over the groups of one family."""

    def __init__(self) -> None:
        self.counts: Counter[str] = Counter()
        self.disagreements: list[dict[str, Any]] = []
        self.witnesses: list[dict[str, Any]] = []

    def add(self, group: dict[str, Any], core: dict[str, Any] | None, catalog: dict[str, Any] | None) -> None:
        n = group["configurations"]
        if core is None:
            self.counts["untranslated_configurations"] += n
            self.counts["untranslated"] += 1
            return
        self.counts["projected"] += 1
        self.counts["projected_configurations"] += n
        if core["wellFormed"]:
            self.compare_well_formed(group, core["outcome"].upper(), n)
        else:
            self.compare_ill_formed(group)
        self.counts["exact"] += int(core["exact"])
        for w in core["witnesses"]:
            self.keep_witness(group, w, catalog)
        self.counts["witness_products"] += int(bool(core["witnesses"]))

    def compare_well_formed(self, group: dict[str, Any], reference: str, n: int) -> None:
        if not group["well_formed"]:
            self.counts["structural_disagreements"] += 1
        elif reference != group["outcome"]:
            self.counts["disagreements"] += 1
            self.counts["disagreement_configurations"] += n
            self.keep_disagreement(group, reference)

    def compare_ill_formed(self, group: dict[str, Any]) -> None:
        self.counts["reference_ill_formed"] += 1
        if group["well_formed"]:
            self.counts["structural_disagreements"] += 1
            self.keep_disagreement(group, "ILL_FORMED")

    def keep_disagreement(self, group: dict[str, Any], reference: str) -> None:
        if len(self.disagreements) < EXAMPLES_KEPT:
            self.disagreements.append(dict(group=group["group"], representative=group["representative"],
                                           product=group["outcome"], reference=reference))  # fmt: skip

    def keep_witness(self, group: dict[str, Any], w: dict[str, Any], catalog: dict[str, Any] | None) -> None:
        if len(self.witnesses) >= WITNESSES_KEPT and any(x["kind"] == w.get("kind") for x in self.witnesses):
            return
        site = catalog["sites"].get(w["site"], {}) if catalog else {}
        self.witnesses.append(dict(group=group["group"], representative=group["representative"], kind=w.get("kind"),
                                   site=w["site"], production=site.get("production"), reference=site.get("reference"),
                                   binding=w["binding"], size=w.get("size"), model=w.get("model")))  # fmt: skip


if __name__ == "__main__":
    main()
