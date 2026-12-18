"""Initialization adequacy: the two intention modes (at-least-one vs. every-enabled constructor).

The textual transition production is mutated to omit the mandatory ``target`` assignment, so the
textual constructor is individually incomplete while the graphical edge constructor is complete.
Both analysis paths must agree and must follow the mode of the intention.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import derive_obligations, evaluate_compat_outcome
from authoring.hlpl_parser import load_hlpl_family
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from fixtures.paths import family_dir

CFG = {
    "StateMachine": True,
    "GraphicalStates": True,
    "TextualStates": False,
    "GraphicalTransitions": True,
    "TextualTransitions": True,
    "IdentifierNames": True,
    "QuotedReferences": False,
}
INIT_PHRASE = {"at_least_one": "by at least one operation", "every_operation": "by every operation"}


def _family(tmp: Path, mode: str | None, drop_target: bool) -> Path:
    src = family_dir("statemachine")
    for f in src.iterdir():
        (tmp / f.name).write_bytes(f.read_bytes())
    if drop_target:
        g = tmp / "mod_textual_transitions.langium"
        txt = g.read_text(encoding="utf-8")
        mutated = txt.replace(" '->' target=[State:ID]", "")
        assert mutated != txt
        g.write_text(mutated, encoding="utf-8")
    hlpl = tmp / "family.hlpl"
    text = hlpl.read_text(encoding="utf-8")
    old = "initialize Transition\n"
    assert old in text
    if mode:
        text = text.replace(old, f"initialize Transition {INIT_PHRASE[mode]}\n")
    hlpl.write_text(text, encoding="utf-8")
    return hlpl


def _outcomes(hlpl: Path) -> tuple[str, str, dict]:
    reg, lfam, _ = load_hlpl_family(hlpl)
    val = lift_family(reg, lfam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    fcfg = make_feature_configuration(reg, lfam.featureModel, CFG)
    dlang, ctx = derive_product_direct(reg, lfam, fcfg)
    report = analyze_product_ecore(reg, lfam, dlang, ctx)
    return report["outcome"], evaluate_compat_outcome(cmod, CFG), report


@pytest.mark.parametrize(
    ("mode", "drop_target", "expected"),
    [
        (None, False, "COMPATIBLE"),  # complete constructors; default mode
        ("every_operation", False, "COMPATIBLE"),
        ("at_least_one", False, "COMPATIBLE"),
        ("every_operation", True, "INCOMPATIBLE"),  # one adequate, one inadequate constructor
        (None, True, "INCOMPATIBLE"),  # the default mode is every-enabled
        ("at_least_one", True, "COMPATIBLE"),  # an adequate constructor suffices
    ],
)
def test_construction_modes_agree_between_analysis_paths(
    tmp_path: Path, mode: str | None, drop_target: bool, expected: str
) -> None:
    product, symbolic, report = _outcomes(_family(tmp_path, mode, drop_target))
    assert product == symbolic == expected, report
    if expected == "INCOMPATIBLE":
        assert any("target" in m for m in report["initialization"])
        assert not report["coverage"]
