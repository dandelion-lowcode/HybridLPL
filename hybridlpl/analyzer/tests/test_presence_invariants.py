"""Positive presence invariants (``presentOneOf`` domain annotation; Lean `DisjAttrInv` with
`attrs : List AttrId`, `isAttrForcedPresent`): an optional naming attribute is forced present when an
invariant of its class lists only it; a wider invariant does not force any single attribute."""

from __future__ import annotations

from pathlib import Path

import pytest

from authoring.hlpl_parser import load_hlpl_family
from fixtures.boundary_variants import TEXTUAL, presence_variant
from tests.test_semantic_boundary import analyze_all, outcome


@pytest.mark.parametrize(("groups", "extra", "expected"), [
    (None, False, "INCOMPATIBLE"),       # optional name, no invariant: presence not forced
    ("name", False, "COMPATIBLE"),       # invariant listing only the name forces it
    ("name code", True, "INCOMPATIBLE"), # name or code: the name alone is not forced
    ("name; name code", True, "COMPATIBLE"),
])  # fmt: skip
def test_presence_invariant_forces_naming(tmp_path: Path, groups: str | None, extra: bool, expected: str) -> None:
    res = analyze_all(presence_variant(tmp_path, "p", groups, extra_attr=extra))
    assert res["disagreements"] == []
    rep = outcome(res, TEXTUAL)
    assert rep["outcome"] == expected
    if expected == "INCOMPATIBLE":
        assert any("presence not forced" in m for m in rep["addressability"])


def test_presence_invariant_rejects_unknown_attribute(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not an attribute"):
        load_hlpl_family(presence_variant(tmp_path, "bad", "name nosuch"))
