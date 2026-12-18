"""Explicit design intentions of the running example.

The running example declares ``represent State, State.name, Transition``, ``initialize State by at
least one operation``, and ``initialize Transition by every operation``. With complete constructors the two construction
modes coincide on this family; with one incomplete constructor they must differ. Representation stated
both explicitly and through `initialize C` is one intention, and a missing representation of an
attribute that is both explicitly and implicitly required is reported once.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import derive_obligations, evaluate_compat_outcome
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from fixtures.paths import family_dir

SOURCE = family_dir("statemachine_hier")
REQUIRE_TRANSITION = "initialize Transition by at least one operation\n"
# graphical states and transitions plus textual transitions: two Transition constructors
CFG = dict(StateMachine=True, Domain=True, IdentifierNames=True, UnrestrictedNames=False, Notation=True,
           Graphical=True, GraphicalStates=True, GraphicalTransitions=True, Textual=True,
           TextualStates=False, TextualTransitions=True, QuotedReferences=False)  # fmt: skip
INIT_PHRASE = {"at_least_one": "by at least one operation", "every_operation": "by every operation"}


def _family(tmp: Path, mode: str, drop_target: bool) -> Path:
    target = tmp / f"{mode}{int(drop_target)}"
    shutil.copytree(SOURCE, target)
    if drop_target:  # the textual Transition constructor no longer initializes the mandatory target
        g = target / "mod_textual_transitions.langium"
        txt = g.read_text(encoding="utf-8")
        mutated = txt.replace(" '->' target=[State:ID]", "")
        assert mutated != txt
        g.write_text(mutated, encoding="utf-8")
    hlpl = target / "family.hlpl"
    text = hlpl.read_text(encoding="utf-8")
    assert text.count(REQUIRE_TRANSITION) == 1
    hlpl.write_text(text.replace(REQUIRE_TRANSITION, f"initialize Transition {INIT_PHRASE[mode]}\n"), encoding="utf-8")
    return hlpl


def _outcomes(hlpl: Path, cfg: dict[str, bool]) -> tuple[str, str, dict]:
    reg, fam, _ = load_hlpl_family(hlpl)
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    dlang, ctx = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg))
    report = analyze_product_ecore(reg, fam, dlang, ctx)
    return report["outcome"], evaluate_compat_outcome(cmod, cfg), report


@pytest.mark.parametrize(
    ("mode", "drop_target", "expected"),
    [
        ("at_least_one", False, "COMPATIBLE"),
        ("every_operation", False, "COMPATIBLE"),
        ("at_least_one", True, "COMPATIBLE"),  # the graphical edge constructor is adequate
        ("every_operation", True, "INCOMPATIBLE"),  # the textual constructor is not
    ],
)
def test_construction_modes_of_the_running_example(tmp_path: Path, mode: str, drop_target: bool, expected: str) -> None:
    product, symbolic, report = _outcomes(_family(tmp_path, mode, drop_target), CFG)
    assert product == symbolic == expected, report


def test_modes_coincide_on_the_unmodified_running_example(tmp_path: Path) -> None:
    every = _family(tmp_path, "every_operation", False)  # Transition only; State keeps at_least_one
    every.write_text(every.read_text(encoding="utf-8").replace("initialize State by at least one operation\n",
                                                               "initialize State by every operation\n"), encoding="utf-8")  # fmt: skip
    _, configs = enumerate_uvl_configurations(SOURCE / "family.uvl")
    assert len(configs) == 36
    for cfg in configs:
        assert _outcomes(SOURCE / "family.hlpl", cfg)[:2] == _outcomes(every, cfg)[:2], cfg


def test_representation_is_one_intention_and_reported_once() -> None:
    reg, fam, _ = load_hlpl_family(SOURCE / "family.hlpl")
    reps = [(i.element.name, i.id) for i in fam.baseModule.intentions if i.eClass.name == "RepresentationRequirement"]
    assert sorted(n for n, _ in reps) == ["State", "Transition", "name"]  # `require` adds no second copy
    # textual transitions only: no State representation, so State.name lacks a representation
    cfg = CFG | dict(Graphical=False, GraphicalStates=False, GraphicalTransitions=False)
    product, symbolic, report = _outcomes(SOURCE / "family.hlpl", cfg)
    assert product == symbolic == "INCOMPATIBLE"
    name_reports = [m for m in report["coverage"] if "State.name" in m]
    assert name_reports == ["Required feature 'State.name' lacks concrete representation"]
