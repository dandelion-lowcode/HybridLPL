"""Declared defaults and the scope of representational coverage, aligned with the reference semantics.

* A mandatory attribute with a declared default (``defaultValueLiteral``) need not be initialized by a
  constructor. PyEcore's ``default_value`` is not used: it reports implicit type defaults (0, False) and
  ignores literals read from XMI.
* Resolution reads stored values, so a defaulted naming attribute is not forced present: in a flat
  realizable schema the addressability failure is established (the target may lack a stored name).
* Derived products keep the declared default.
* Coverage requirements concern classes and attributes (E_c); references are not representation
  requirements (mandatory references are covered by initialization adequacy).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import derive_obligations, evaluate_compat_outcome
from authoring.hlpl_parser import load_hlpl_family
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from fixtures.focused_variants import GRAPHICAL, TEXTUAL
from fixtures.focused_variants import defaults_variant as _variant


def _analyze(path: Path, cfg: dict) -> tuple[dict, Any]:
    reg, fam, _ = load_hlpl_family(path)
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    dlang, ctx = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg))
    report = analyze_product_ecore(reg, fam, dlang, ctx)
    report["symbolic"] = evaluate_compat_outcome(cmod, cfg)
    report["cmod"] = cmod
    return report, dlang


@pytest.mark.parametrize(("default", "expected"), [(False, "INCOMPATIBLE"), (True, "COMPATIBLE")])
def test_declared_default_relieves_constructors(tmp_path: Path, default: bool, expected: str) -> None:
    report, _ = _analyze(_variant(tmp_path, default=default, name_init=False), GRAPHICAL)
    assert bool(report["initialization"]) == (not default)
    assert report["coverage"] == [] and report["structural"] == []
    assert report["outcome"] == report["symbolic"] == expected


def test_defaulted_naming_attribute_is_not_forced_present(tmp_path: Path) -> None:
    plain, _ = _analyze(_variant(tmp_path, default=False, name_init=True), TEXTUAL)
    assert plain["outcome"] == plain["symbolic"] == "COMPATIBLE"
    report, dlang = _analyze(_variant(tmp_path, default=True, name_init=True), TEXTUAL)
    assert any("naming presence not forced" in m for m in report["addressability"])
    assert report["exact_fragment"]  # flat, global, single binding: the failure is established
    assert report["outcome"] == report["symbolic"] == "INCOMPATIBLE"
    name = next(f for c in dlang.productPackage.eClassifiers if c.name == "State" for f in c.eStructuralFeatures)
    assert name.defaultValueLiteral == "unnamed"  # derivation keeps the declared default


def test_references_are_not_representation_requirements(tmp_path: Path) -> None:
    report, _ = _analyze(_variant(tmp_path, default=False, name_init=True), GRAPHICAL)
    labels = [o.explanation for o in report["cmod"].obligations if str(o.category).endswith("coverage")]
    assert any("State.name" in d for d in labels)
    assert not any("Transition.source" in d or "Transition.target" in d for d in labels)
