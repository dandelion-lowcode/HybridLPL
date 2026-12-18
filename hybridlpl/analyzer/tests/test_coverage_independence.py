"""Representational coverage is independent of initialization adequacy.

In the corpus, every coverage failure coincides with another property failure: a notation that does
not represent a mandatory attribute usually cannot initialize it either. This focused regression example
separates the two. In a variant of the extended running example, the guarded graphical edge no longer
displays the guard, but its constructor initializes the mandatory guard with a fixed value. Every
constructor is adequate (initialization holds), yet no notation represents the guard (coverage fails).
Displaying the guard again repairs the product, so coverage is the only failing property.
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
from fixtures.focused_variants import COVERAGE_CONFIG as CONFIG
from fixtures.focused_variants import coverage_variant as _variant


def _analyze(path: Path) -> dict:
    reg, fam, _ = load_hlpl_family(path)
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    dlang, ctx = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, CONFIG))
    report = analyze_product_ecore(reg, fam, dlang, ctx)
    report["symbolic"] = evaluate_compat_outcome(cmod, CONFIG)
    return report


@pytest.mark.parametrize("labelled", [False, True])
def test_coverage_fails_alone_and_display_repairs_it(tmp_path: Path, labelled: bool) -> None:
    report = _analyze(_variant(tmp_path, labelled))
    assert report["structural"] == []
    assert report["initialization"] == []  # the fixed value makes the only constructor adequate
    assert report["addressability"] == [] and report["undetermined"] == []
    if labelled:
        assert report["coverage"] == []
        assert report["outcome"] == report["symbolic"] == "COMPATIBLE"
    else:
        assert report["coverage"] and all("guard" in m for m in report["coverage"])
        assert report["outcome"] == report["symbolic"] == "INCOMPATIBLE"
