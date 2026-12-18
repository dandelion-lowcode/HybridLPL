"""Multi-valued non-containment references (FIX_LEAN2 A).

Lean stores the targets of every non-containment reference as a list and checks addressability
element-wise (`siteAddressed_eachStoredTarget`), so a multi-valued reference written as a separated
list of cross-references is analyzed like a single-valued one instead of being unsupported.
"""

from __future__ import annotations

from pathlib import Path

from fixtures.boundary_variants import TEXTUAL, UNRESTRICTED_TEXTUAL, many_targets_variant
from tests.test_semantic_boundary import analyze_all, outcome


def test_multivalued_reference_is_analyzed(tmp_path: Path) -> None:
    res = analyze_all(many_targets_variant(tmp_path))
    assert res["disagreements"] == []
    rep = outcome(res, TEXTUAL)  # identifier names, identifier references
    assert rep["exact_fragment"]
    assert not rep["outside_abstraction"]
    assert rep["outcome"] == "COMPATIBLE"


def test_multivalued_reference_failure_is_proved(tmp_path: Path) -> None:
    res = analyze_all(many_targets_variant(tmp_path))
    rep = outcome(res, UNRESTRICTED_TEXTUAL)  # unrestricted names, identifier references
    assert rep["exact_fragment"]
    assert rep["addressability"] and rep["outcome"] == "INCOMPATIBLE"
