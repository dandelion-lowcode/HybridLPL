"""Targeted mutation catalog for RQ2.

Each mutation changes one aspect of the state-machine family and states the expected outcome
independently of the analyzers, following the three properties of the paper. Both analysis paths are
run and compared with the expectation. Mutations are not all expected to be incompatible: some leave
the product compatible, some must be reported as undetermined or unsupported, which tests the
conservative behavior.

Part of ``uv run rq2``; writes ``results/rq2/mutation_results.json``.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from fixtures.property_cases import CASES, Case, _run
from models.paths import RESULTS

from evaluation import cli

OUT = RESULTS / "rq2"

TRANSITION_EDGE_CREATE = "  create transition_edge {\n    .source -> .target\n  }\n"
LAST_MACHINE_REF = (
    '<eStructuralFeatures xsi:type="ecore:EReference" name="transitions" '
    'eType="#//Transition" upperBound="-1" containment="true"/>'
)
SECOND_STATE_ROLE = LAST_MACHINE_REF + (
    '\n    <eStructuralFeatures xsi:type="ecore:EReference" name="others" eType="#//State" '
    'upperBound="-1" containment="true"/>'
)

# (category, Case, rationale). The expectation is the outcome the paper's definitions imply.
CATALOG: list[tuple[str, Case, str]] = [
    ("structural", Case(
        "conflicting-simultaneous-refinements", "INCOMPATIBLE",
        {"IdentifierNames": False, "QuotedReferences": True},
        edits={"family.hlpl": ("activate mod_graphical_states when GraphicalStates",
            "module mod_conflicting_terminal {\n  replace terminal Transition.source with ID\n}\n"
            "activate mod_conflicting_terminal when QuotedReferences\nactivate mod_graphical_states when GraphicalStates")},
    ), "two active refinements set the same terminal to different values: composition conflict"),
    ("structural", Case(
        "attachment-targets-a-containment-of-the-wrong-type", "INCOMPATIBLE", {"TextualStates": True},
        edits={"family.hlpl": ('  grammar "mod_textual_states.langium"\n',
                               '  grammar "mod_textual_states.langium"\n  attach State to StateMachine.transitions\n')},
    ), "a State document attached to the Transition containment is not type-correct"),
    ("initialization", Case(
        "assignment-of-a-mandatory-attribute-removed", "INCOMPATIBLE",
        {"GraphicalStates": False, "GraphicalTransitions": False, "TextualStates": True, "TextualTransitions": True},
        edits={"mod_textual_states.langium": ("name=(ID | STRING)", "")}, message=("initialization", "name"),
    ), "the only constructor of State no longer initializes the mandatory name"),
    ("initialization", Case(
        "mandatory-initialization-split-across-incomplete-constructors", "INCOMPATIBLE",
        edits={
            "family.hlpl": (TRANSITION_EDGE_CREATE, "  create transition_edge {\n    .source from start\n  }\n"),
            "mod_textual_transitions.langium": ("source=[State:ID] '->' ", "'->' "),
        }, message=("initialization", "Transition"),
    ), "the graphical constructor sets only source and the textual one only target: their union is irrelevant"),
    ("initialization", Case(
        "split-initialization-under-the-at-least-one-intention", "INCOMPATIBLE",
        edits={
            "family.hlpl": (TRANSITION_EDGE_CREATE, "  create transition_edge {\n    .source from start\n  }\n"),
            "mod_textual_transitions.langium": ("source=[State:ID] '->' ", "'->' "),
        },
    ), "no single constructor is complete, so at-least-one fails as well"),
    ("addressability", Case(
        "required-site-absent", "INCOMPATIBLE", {"TextualTransitions": False},
        edits={"family.hlpl": ("address Transition.source at every site",
                               "address Transition.source at every site, with at least one site")},
        message=("addressability", "requires an active ReferenceSite"),
    ), "the only site for Transition.source is not part of the product although the intention requires one"),
    ("addressability", Case(
        "required-site-present-control", "COMPATIBLE",
        edits={"family.hlpl": ("address Transition.source at every site",
                               "address Transition.source at every site, with at least one site")},
    ), "control for the previous mutation: the site exists and the names are identifiers"),
    ("addressability", Case(
        "second-containment-role-to-the-same-class", "COMPATIBLE",
        edits={"base.ecore": (LAST_MACHINE_REF, SECOND_STATE_ROLE),
               "family.hlpl": ('  grammar "mod_textual_states.langium"\n',
                               '  grammar "mod_textual_states.langium"\n  attach State to StateMachine.states\n')},
    ), "two containment roles from one owner to one class are inside the fragment (resolved by reference); "
       "the textual attachment names one of them explicitly, since inferring it would be ambiguous"),
    ("addressability", Case(
        "unsupported-scope-kind", "UNSUPPORTED", owner_scopes=("source",),
    ), "an owner-relative scope (set on the loaded family; the DSL writes global scopes only) is outside the "
       "supported global scope fragment"),
]


def main(argv: list[str] | None = None) -> None:
    cli.parser(__doc__).parse_args(argv)
    rows = run_all()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "mutation_results.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    for r in rows:
        print("OK " if r["matches_expectation"] else "BAD", r["category"], "|", r["id"], "|", r["expected"], "->",
              r["product_analysis"], r["loader_error"] or "")  # fmt: skip
    print(f"{sum(r['matches_expectation'] for r in rows)}/{len(rows)} match the expectation")


def run_all() -> list[dict[str, Any]]:
    """The property negatives of the test catalog, then this catalog's mutations."""
    entries = [("property negative (test catalog)", case, "see tests/test_property_negatives.py") for case in CASES]
    return [run_mutation(*entry) for entry in cli.bar(entries + CATALOG, "mutations", unit="mutations")]


def run_mutation(category: str, case: Case, rationale: str) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        try:
            product, symbolic, report = _run(case, Path(tmp))
            error = None
        except Exception as exc:  # the loader refuses the mutated definition
            product = symbolic = report = None
            error = f"{type(exc).__name__}: {exc}"
    return dict(
        id=case.id, category=category, rationale=rationale, expected=case.expected,
        product_analysis=product, symbolic_analysis=symbolic,
        matches_expectation=product == symbolic == case.expected, loader_error=error,
        exact_fragment=None if report is None else report["exact_fragment"],
        diagnostics=None if report is None else {k: report[k][:3] for k in
            ("structural", "coverage", "initialization", "addressability", "undetermined", "unsupported")},
    )  # fmt: skip


if __name__ == "__main__":
    main()
