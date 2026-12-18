"""Reference edges in the evaluation: the audit projection erases them, and the RQ1 count treats them as
edge mappings (the prototype side is tested in ``hybridlpl/analyzer/tests/test_reference_edges.py``)."""

from __future__ import annotations

from pathlib import Path

from authoring.hlpl_parser import load_hlpl_family
from fixtures.boundary_variants import GRAPHICAL
from fixtures.reference_edge_variants import derive as _derive
from fixtures.reference_edge_variants import next_variant as _next_variant

from evaluation.audit_semantic_fragment import REFERENCE_EDGE_LIMIT, project
from evaluation.rq1_specification_reuse import UnitCollector


def test_audit_projection_erases_reference_edges(tmp_path: Path) -> None:
    path = _next_variant(tmp_path, "audit")
    dlang, ctx = _derive(path, GRAPHICAL)
    language, limits = project(dlang, ctx)
    assert REFERENCE_EDGE_LIMIT in limits
    assert "next_edge" not in language
    plain, plain_ctx = _derive(_next_variant(tmp_path, "audit_plain", edge=None), GRAPHICAL)
    assert project(plain, plain_ctx) == (language, [x for x in limits if x != REFERENCE_EDGE_LIMIT])


def test_rq1_counts_reference_edges_as_edge_mappings(tmp_path: Path) -> None:
    def graphical_units(path: Path):
        _, fam, _ = load_hlpl_family(path)
        collector = UnitCollector(fam)
        for m in fam.modules:
            collector.add_graphical(m.graphicalFragments)
        return collector.units

    with_edge = graphical_units(_next_variant(tmp_path, "rq1"))
    without = graphical_units(_next_variant(tmp_path, "rq1_plain", edge=None))
    diff = {c: with_edge.counts()[c] - without.counts()[c] for c in ("GR1", "GR2", "GR3", "GR4", "GR5")}
    assert diff == {"GR1": 0, "GR2": 1, "GR3": 1, "GR4": 2, "GR5": 0}
    assert "refedge" in {k[0] for k in with_edge.keys["GR2"]}
