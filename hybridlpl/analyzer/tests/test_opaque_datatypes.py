"""Opaque datatypes and unsupported naming domains (FIX_LEAN2 B).

Lean: attributes of any other datatype have opaque values (`LexDomain.other`), a key over such a
datatype leaves the realizable fragment (`OpaqueKeysOk`), and a binding that names targets by an
integer or opaque attribute is an unsupported obligation that never yields a proved failure
(`namingDomainSupported`, `unsupported_naming_domains`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from fixtures.boundary_variants import TEXTUAL, datatype_variant
from tests.test_semantic_boundary import analyze_all, outcome


@pytest.mark.parametrize("datatype", ["EBoolean", "EDouble"])
def test_opaque_attribute_stays_exact(tmp_path: Path, datatype: str) -> None:
    res = analyze_all(datatype_variant(tmp_path, datatype, datatype))
    assert res["disagreements"] == []
    rep = outcome(res, TEXTUAL)
    assert rep["exact_fragment"] and not rep["unsupported"]
    assert rep["outcome"] == "COMPATIBLE"


def test_opaque_key_leaves_realizable_fragment(tmp_path: Path) -> None:
    res = analyze_all(datatype_variant(tmp_path, "key", "EBoolean", key=True))
    assert res["disagreements"] == []
    rep = outcome(res, TEXTUAL)
    assert not rep["exact_fragment"]
    assert any("opaque" in m for m in rep["exact_fragment_failure_reasons"])
    assert rep["outcome"] == "COMPATIBLE"  # the obligations themselves hold


@pytest.mark.parametrize("datatype", ["EBoolean", "EInt"])
def test_unsupported_naming_domain_is_local_unsupported(tmp_path: Path, datatype: str) -> None:
    res = analyze_all(datatype_variant(tmp_path, f"named_{datatype}", datatype, naming=True))
    assert res["disagreements"] == []
    rep = outcome(res, TEXTUAL)
    assert rep["outcome"] == "UNSUPPORTED"
    assert not rep["outside_abstraction"] and not rep["addressability"]  # local, no proved failure
