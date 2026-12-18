"""An inactive supertype: the derivation reports it and leaves it out of the product; the projection to the reference
semantics keeps it, so that the formal well-formedness (DeclaredSupers) rejects the product, as the prototype does.
Case: MERLIN-TSE GPL, `Edge` extends `Neighbor`, which some configurations leave inactive."""

from __future__ import annotations

from authoring.hlpl_parser import load_hlpl_family
from composition.direct_derive import composition_errors, derive_product_direct, make_feature_configuration
from models.ecore_registry import families_released

from evaluation.audit_semantic_fragment import project
from evaluation.corpus_reference import CorpusFamily

SELECTED = {"Alg", "Base", "DFS", "GPL", "GraphicalCore", "Gtp", "HiddenGtp", "HiddenWgt", "Implementation", "MainGpl",
            "Notation", "Number", "OnlyVertices", "Src", "TestProg", "Undirected", "UndirectedOnlyVertices",
            "Unweighted", "WeightOptions", "WeightedWithEdges", "Wgt"}  # fmt: skip


def test_inactive_supertype_is_reported_and_projected() -> None:
    with families_released():
        reg, fam, meta = load_hlpl_family(CorpusFamily("merlin-tse/GPL").hlpl)
        cfg = make_feature_configuration(reg, fam.featureModel, {f: f in SELECTED for f in meta["feature_map"]})
        product, context = derive_product_direct(reg, fam, cfg)
        assert context["dropped_supers"] == [("Edge", "Neighbor")]
        assert "Supertype 'Neighbor' of 'Edge' is not active in product" in composition_errors(product)
        language, _ = project(product, context)
        classes = {c["id"]: c for c in language["abs"]["classes"]}
        assert "Neighbor" not in classes and "Neighbor" in classes["Edge"]["supers"]
