"""Running example with guards: symbolic mirror of structural failures and production identity.

Fixtures (`fixtures/guard_families/`, copied from the 2026-12-10 running-example scratch work):

* `distinct/`: two-feature guard family (`Guards`, `GuardInput`), exclusive modules with distinct names;
  `family.hlpl` creates transitions under every-operation, `family_alo.hlpl` under at-least-one.
* `compact/`: the same family with names reused across exclusive modules (one edge mapping with
  `create transition_edge` in two modules, the guarded production also named `Transition`, one
  quoted-references module).
* `three_feature/`: earlier design (`Guards`, `GuardLabels`, `GuardInput`).

Regressions covered:

1. A tool initialization for an attribute that no active module declares (`GuardInput` without
   `Guards`) is a structural failure at product level ("initialization 'guard' does not belong") and
   must be one symbolically too (Lean `TypedGraph`: every initialized attribute is declared by the active
   abstract syntax), so the exported constraints contain `!GuardInput | Guards`.
2. Identity is per configuration (Lean `declarationGroups` per product, `distinctIds`): references by
   name (attachment entry productions, scope sites, terminal replacements, tool mappings) resolve to the
   declaration that is active in the configuration, so the compact form gives the same outcomes as the
   distinct-name form.
"""

from __future__ import annotations

import json
from collections import Counter
from functools import cache
from pathlib import Path

import pytest

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import (
    derive_obligations,
    evaluate_compat_outcome,
    export_uvl_constraints,
    solve_compatibility,
)
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.canonical_language import canonical_signature
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family, specialize_lifted
from fixtures.paths import ANALYZER

FAMILIES = ANALYZER / "fixtures" / "guard_families"
PROPS = ("coverage", "initialization", "addressability")
MODES = {"every_operation": "family.hlpl", "at_least_one": "family_alo.hlpl"}


def _clause_set(clauses: list[str]) -> set[frozenset[str]]:
    return {frozenset(c.split(" | ")) for c in clauses}


def _holds(clauses: set[frozenset[str]], selected: set[str]) -> bool:
    return all(any((lit[1:] not in selected) if lit.startswith("!") else (lit in selected) for lit in c) for c in clauses)


def _equivalent_on(configs: list[tuple[str, ...]], a: set[frozenset[str]], b: set[frozenset[str]]) -> bool:
    """Same constraint over the valid configurations (the exported CNF is minimal but not unique)."""
    return all(_holds(a, set(k)) == _holds(b, set(k)) for k in configs)


@cache
def _analyze(hlpl: Path) -> dict:
    reg, fam, meta = load_hlpl_family(hlpl)
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    sinfo = solve_compatibility(cmod, meta["fm_z3"])
    clauses = [str(c) for c in export_uvl_constraints(reg, cmod, meta["fm_z3"], sinfo, Path(fam.featureModel.uvlPath))]
    _, configs = enumerate_uvl_configurations(Path(fam.featureModel.uvlPath))
    recs: dict[tuple[str, ...], dict] = {}
    for cfg in sorted(configs, key=lambda x: json.dumps(x, sort_keys=True)):
        dlang, ctx = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg))
        comp_err = [d.message for d in dlang.diagnostics if d.severity == "ERROR"]
        rep = analyze_product_ecore(reg, fam, dlang, ctx)
        structural = [m for m in rep["structural"] if m not in comp_err]
        wf = not comp_err and not structural
        recs[tuple(sorted(k for k, v in cfg.items() if v))] = dict(
            composition_errors=comp_err, structural=structural, well_formed=wf,
            failing=tuple(p for p in PROPS if rep[p]) if wf else (),
            outcome=rep["outcome"], symbolic=evaluate_compat_outcome(cmod, cfg),
        )  # fmt: skip
    return dict(records=recs, clauses=clauses)


def _summary(res: dict) -> dict:
    recs = list(res["records"].values())
    wf = [r for r in recs if r["well_formed"]]
    return dict(
        valid=len(recs),
        composition_failures=sum(bool(r["composition_errors"]) for r in recs),
        structurally_ill_formed=sum(not r["well_formed"] for r in recs),
        well_formed=len(wf),
        compatible=sum(r["outcome"] == "COMPATIBLE" for r in recs),
        failing_sets=dict(Counter("+".join(r["failing"]) for r in wf if r["failing"])),
        disagreements=[k for k, r in res["records"].items() if r["outcome"] != r["symbolic"]],
    )


@pytest.mark.parametrize("form", ["distinct", "compact"])
@pytest.mark.parametrize("mode", list(MODES))
def test_guard_family_counts(form: str, mode: str) -> None:
    s = _summary(_analyze(FAMILIES / form / MODES[mode]))
    assert (s["valid"], s["composition_failures"], s["structurally_ill_formed"], s["well_formed"]) == (96, 0, 12, 84)
    assert s["compatible"] == (34 if mode == "every_operation" else 40)
    assert s["disagreements"] == []
    if mode == "every_operation":
        assert s["failing_sets"] == {
            "coverage": 4, "initialization": 6, "addressability": 10, "coverage+initialization": 26,
            "initialization+addressability": 2, "coverage+initialization+addressability": 2,
        }  # fmt: skip


@pytest.mark.parametrize("mode", list(MODES))
def test_compact_and_distinct_forms_agree_per_configuration(mode: str) -> None:
    dist = _analyze(FAMILIES / "distinct" / MODES[mode])["records"]
    comp = _analyze(FAMILIES / "compact" / MODES[mode])["records"]
    assert dist.keys() == comp.keys()
    keys = ("well_formed", "failing", "outcome", "symbolic")
    diff = [k for k in dist if any(dist[k][x] != comp[k][x] for x in keys) or bool(dist[k]["structural"]) != bool(comp[k]["structural"])]
    assert diff == []


def test_compact_form_resolves_names_to_the_active_declaration() -> None:
    """No same-named production, site, or attachment of an exclusive module is resolved to the wrong one."""
    recs = _analyze(FAMILIES / "compact" / "family.hlpl")["records"]
    msgs = [m for r in recs.values() for m in r["composition_errors"] + r["structural"]]
    assert not [m for m in msgs if "inactive production" in m or "unreachable" in m or "inactive site" in m]
    # the only structural failure is the guard input without the guard extension
    assert {m for m in msgs} == {"Tool 'create_transition_edge' initialization 'guard' does not belong to 'Transition'"}
    assert all("GuardInput" in k and "Guards" not in k for k, r in recs.items() if not r["well_formed"])


@pytest.mark.parametrize("form", ["distinct", "compact"])
def test_exported_clauses(form: str) -> None:
    res = _analyze(FAMILIES / form / "family.hlpl")
    expected = _clause_set([
        "Graphical | TextualStates",
        "GraphicalTransitions | TextualTransitions",
        "!TextualTransitions | !UnrestrictedNames | QuotedReferences",
        "!Guards | TextualTransitions",
        "!Guards | !GraphicalTransitions | GuardInput",
        "!GuardInput | Guards",
    ])  # fmt: skip
    configs = list(res["records"])
    assert _equivalent_on(configs, _clause_set(res["clauses"]), expected)
    # the structural clause excludes exactly the configurations with GuardInput and without Guards
    for k, r in res["records"].items():
        assert r["well_formed"] == _holds({frozenset({"!GuardInput", "Guards"})}, set(k))
    alo = _analyze(FAMILIES / form / "family_alo.hlpl")
    assert not any(_holds(_clause_set(alo["clauses"]), set(k)) for k in alo["records"] if "GuardInput" in k and "Guards" not in k)


@pytest.mark.parametrize("hlpl", ["family.hlpl", "family_every.hlpl"])
def test_three_feature_family_has_no_disagreements(hlpl: str) -> None:
    res = _analyze(FAMILIES / "three_feature" / hlpl)
    s = _summary(res)
    assert (s["valid"], s["structurally_ill_formed"]) == (144, 36)
    assert s["disagreements"] == []
    assert not any(_holds(_clause_set(res["clauses"]), set(k)) for k in res["records"] if "GuardInput" in k and "Guards" not in k)


def test_lifted_specialization_matches_direct_derivation_on_compact_form() -> None:
    """The lifted path resolves names per configuration exactly as the product-level derivation."""
    reg, fam, _ = load_hlpl_family(FAMILIES / "compact" / "family.hlpl")
    val = lift_family(reg, fam)
    _, configs = enumerate_uvl_configurations(Path(fam.featureModel.uvlPath))
    for i, cfg in enumerate(configs):
        d_dir, _ = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg, f"d{i}"))
        d_spec, _ = specialize_lifted(reg, val, make_feature_configuration(reg, fam.featureModel, cfg, f"s{i}"))
        assert canonical_signature(d_dir) == canonical_signature(d_spec), cfg
