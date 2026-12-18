"""Loops over many products: active module sets, registry release, and the family's compatibility model."""

from __future__ import annotations

from pathlib import Path

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_symbolic_analyzer import derive_compatibility_model, derive_obligations, evaluate_compat_outcome
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.direct_derive import (
    active_modules,
    composition_errors,
    derive_product_direct,
    group_by_active_modules,
    make_feature_configuration,
)
from composition.lifted_ir import lift_family
from fixtures.paths import family_dir

SM = family_dir("sm_example") / "family.hlpl"


def _configurations(family) -> list[dict[str, bool]]:
    return enumerate_uvl_configurations(Path(family.featureModel.uvlPath))[1]


def test_active_modules_are_the_modules_the_derivation_composes() -> None:
    reg, family, _ = load_hlpl_family(SM)
    for cfg in _configurations(family):
        _, ctx = derive_product_direct(reg, family, make_feature_configuration(reg, family.featureModel, cfg))
        assert active_modules(family, cfg) == ctx["active_mods"]


def test_configurations_are_grouped_by_their_active_module_set() -> None:
    _, family, _ = load_hlpl_family(SM)
    configurations = _configurations(family)
    groups = group_by_active_modules(family, configurations)
    assert len(groups) > 1 and sum(len(g) for g in groups.values()) == len(configurations)
    for names, members in groups.items():
        assert all(frozenset(m.name for m in active_modules(family, cfg)) == names for cfg in members)


def test_released_loop_leaves_no_product_registered() -> None:
    reg, family, _ = load_hlpl_family(SM)
    packages = set(reg.rs.metamodel_registry)
    visited = []
    for cfg in reg.released(_configurations(family)[:5]):
        derive_product_direct(reg, family, make_feature_configuration(reg, family.featureModel, cfg))
        assert set(reg.rs.metamodel_registry) > packages  # the product's packages are registered inside the body
        visited.append(cfg)
    assert len(visited) == 5
    assert set(reg.rs.metamodel_registry) == packages


def test_compatibility_model_is_the_lifted_pipeline() -> None:
    reg, family, _ = load_hlpl_family(SM)
    model = derive_compatibility_model(reg, family)
    val = lift_family(reg, family)
    cap, _ = derive_guarded_capabilities(reg, val)
    manual = derive_obligations(reg, val, cap)
    for cfg in _configurations(family):
        assert evaluate_compat_outcome(model, cfg) == evaluate_compat_outcome(manual, cfg)


def test_composition_errors_are_the_error_diagnostics() -> None:
    reg, family, _ = load_hlpl_family(SM)
    for cfg in _configurations(family):
        dlang, _ = derive_product_direct(reg, family, make_feature_configuration(reg, family.featureModel, cfg))
        assert composition_errors(dlang) == [d.message for d in dlang.diagnostics if d.severity == "ERROR"]


def test_families_released_frees_loaded_families() -> None:
    """pyecore's module-level datatypes note every attribute typed with them; after ``families_released`` they
    note none of the family loaded in the block, so a process loading many families keeps none of them."""
    import gc
    import weakref

    from pyecore.ecore import EInt, EString

    from models.ecore_registry import families_released

    def load() -> weakref.ref:
        _, family, _ = load_hlpl_family(SM)
        assert any(frozenset(t._inverse_rels) != rels for t, rels in before.items())  # the load noted attributes
        return weakref.ref(family)

    before = {t: frozenset(t._inverse_rels) for t in (EInt, EString)}
    with families_released():
        ref = load()
    gc.collect()
    assert {t: frozenset(t._inverse_rels) for t in before} == before
    assert ref() is None
