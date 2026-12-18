"""Check the focused regression examples against the reference semantics.

The examples are built by the tests (variants of the running families in a temporary directory):

* coverage independence (``tests/test_coverage_independence.py``): a guarded edge that does not
  display the guard but initializes it with a constant (coverage fails alone), and its repair;
* declared defaults (``tests/test_defaults_and_coverage_scope.py``): a constructor relieved by a
  declared default, and a defaulted naming attribute that is not forced present;
* semantic boundary (``tests/test_semantic_boundary.py``): an explicit attribute intention without
  representation (coverage fails alone) and its repair; a reference to a formerly-root class, which
  needs a key since step 3 (forests);
* nested containment (``tests/test_nested_containment.py``): the four Lean regressions (repeatable
  nesting, a single-valued chain, optional recursion, a mandatory cycle).

Witnesses that the reference constructs (canonical tree models) are checked by the audit's independent
graph check (``validate_witness``).

Each product is projected with the semantic-audit adapter and evaluated by the Lean reference semantics.
Run: ``uv run python -m evaluation.focused_examples_reference`` (requires ``lake`` and a built ``proofs/lean``).
Writes ``results/rq2/focused_examples.json`` and fails if the prototype disagrees.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from analysis.ecore_product_analyzer import analyze_product_ecore
from authoring.hlpl_parser import load_hlpl_family
from composition.direct_derive import derive_product_direct, make_feature_configuration
from fixtures.boundary_variants import TEXTUAL as BOUNDARY_TEXTUAL
from fixtures.boundary_variants import UNRESTRICTED_TEXTUAL as BOUNDARY_UNRESTRICTED
from fixtures.boundary_variants import (
    datatype_variant,
    description_variant,
    machine_reference_variant,
    many_targets_variant,
)
from fixtures.focused_variants import (
    COVERAGE_CONFIG,
    GRAPHICAL,
    TEXTUAL,
    coverage_variant,
    defaults_variant,
)
from fixtures.nested_variants import ALL_ON as NESTED
from fixtures.nested_variants import nested_family
from models.ecore_registry import families_released
from models.paths import RESULTS

from evaluation import cli
from evaluation.audit_semantic_fragment import (
    lean_program,
    project,
    render,
    run_lean_program,
    validate_witness,
)

OUT = RESULTS / "rq2" / "focused_examples.json"


def cases(tmp: Path) -> list[tuple[str, Path, dict]]:
    """(label, family, configuration) of every focused example, built under ``tmp``."""
    return [
        ("coverage only: guard initialized by a constant, not displayed", coverage_variant(tmp / "c0", False), COVERAGE_CONFIG),
        ("repair: guard displayed", coverage_variant(tmp / "c1", True), COVERAGE_CONFIG),
        ("constructor omits mandatory name, no default", defaults_variant(tmp / "d0", default=False, name_init=False), GRAPHICAL),
        ("constructor omits mandatory name, declared default", defaults_variant(tmp / "d1", default=True, name_init=False), GRAPHICAL),
        ("identifier references, name without default", defaults_variant(tmp / "d2", default=False, name_init=True), TEXTUAL),
        ("identifier references, defaulted naming attribute", defaults_variant(tmp / "d3", default=True, name_init=True), TEXTUAL),
        ("explicit attribute intention, attribute not represented", description_variant(tmp / "b0", False, True), BOUNDARY_TEXTUAL),
        ("explicit attribute intention, attribute represented", description_variant(tmp / "b1", True, True), BOUNDARY_TEXTUAL),
        ("reference to a state machine named without a key", machine_reference_variant(tmp / "b2"), BOUNDARY_TEXTUAL),
        ("reference to a state machine named by a key", machine_reference_variant(tmp / "b2k", key=True), BOUNDARY_TEXTUAL),
        ("reference to a state machine, optional key name", machine_reference_variant(tmp / "b3", name_lower=0, key=True), BOUNDARY_TEXTUAL),
        ("multi-valued reference, identifier names", many_targets_variant(tmp / "m0"), BOUNDARY_TEXTUAL),
        ("multi-valued reference, unrestricted names", many_targets_variant(tmp / "m1"), BOUNDARY_UNRESTRICTED),
        ("opaque (Boolean) attribute alongside the name", datatype_variant(tmp / "o0", "o", "EBoolean"), BOUNDARY_TEXTUAL),
        ("references named by a Boolean attribute", datatype_variant(tmp / "o1", "o", "EBoolean", naming=True), BOUNDARY_TEXTUAL),
        ("references named by an integer attribute", datatype_variant(tmp / "o2", "o", "EInt", naming=True), BOUNDARY_TEXTUAL),
        ("nested R > A[*] > B[*], non-key name of B", nested_family(tmp, "nested", key=False), NESTED | dict(Ext=False)),
        ("nested R > A[*] > B[*], key name of B", nested_family(tmp, "nested"), NESTED | dict(Ext=False)),
        ("chain R.cfg[0..1] Cfg.item[0..1] Item, non-key name", nested_family(tmp, "chain", key=False), NESTED | dict(Ext=False)),
        ("chain plus R.items[*] Item, non-key name", nested_family(tmp, "chain", key=False), NESTED),
        ("optional recursion R.top[0..1] State.sub[0..1], non-key name", nested_family(tmp, "recursion", key=False), NESTED),
        ("optional recursion R.top[0..1] State.sub[0..1], key name", nested_family(tmp, "recursion"), NESTED),
        ("mandatory cycle A.b[1..1] B.a[1..1], non-key name", nested_family(tmp, "cycle", key=False), NESTED),
    ]  # fmt: skip


def focused_case(label: str, path: Path, cfg: dict) -> tuple[dict[str, Any], Any]:
    """The prototype's outcome and the projected language of one focused case."""
    reg, fam, _ = load_hlpl_family(path)
    product, context = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg))
    language, limits = project(product, context)
    record = dict(case=label, prototype=analyze_product_ecore(reg, fam, product, context)["outcome"],
                  translation_limits=limits)  # fmt: skip
    return record, language


def main(argv: list[str] | None = None) -> None:
    cli.parser(__doc__).parse_args(argv)
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        records, languages = [], []
        for label, path, cfg in cli.bar(cases(tmp), "focused examples", unit="examples"):
            with families_released():
                record, language = focused_case(label, path, cfg)
            records.append(record)
            languages.append(language)
        program = lean_program([render(language) for language in languages])
        results = run_lean_program(tmp / "Focused.lean", program, tmp / "Focused.log")
    for result in results:
        add_reference(records[result["index"]], languages[result["index"]], result)
    OUT.write_text(json.dumps(records, indent=2), encoding="utf-8")
    for record in records:
        print(json.dumps(record))
    if not all(r.get("agree") for r in records):
        raise SystemExit("prototype and reference semantics disagree")


def add_reference(record: dict[str, Any], language: dict[str, Any], result: dict[str, Any]) -> None:
    record["reference"] = result["outcome"].upper() if result["wellFormed"] else "ILL_FORMED"
    record["exact"] = result["exact"]
    record["realizable"] = result["realizable"]
    record["agree"] = record["reference"] == record["prototype"]
    for witness in result["witnesses"]:  # independent check of the reference's canonical tree models
        validate_witness(language, witness)
    record["witnesses"] = [dict(kind=w["kind"], size=w["size"], bound=w["bound"]) for w in result["witnesses"]]


if __name__ == "__main__":
    main()
