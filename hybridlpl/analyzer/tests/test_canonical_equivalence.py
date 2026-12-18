"""Product equivalence for RQ1: canonical form of the complete derived language definition."""

from __future__ import annotations

from pathlib import Path

import pytest

from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.canonical_language import canonical_signature
from composition.direct_derive import derive_product_direct, make_feature_configuration
from fixtures.paths import family_dir


@pytest.fixture(scope="module")
def family():
    reg, fam, _ = load_hlpl_family(family_dir("statemachine_hier") / "family.hlpl")
    _, configs = enumerate_uvl_configurations(Path(fam.featureModel.uvlPath))
    return reg, fam, configs


def _derive(family, cfg, cid="c"):
    reg, fam, _ = family
    dlang, _ = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg, cfg_id=cid))
    return dlang


def _find(configs, **wanted):
    return next(c for c in configs if all(c.get(k, False) == v for k, v in wanted.items()))


def test_configuration_identifier_does_not_matter(family) -> None:
    cfg = family[2][0]
    assert canonical_signature(_derive(family, cfg, "a")) == canonical_signature(_derive(family, cfg, "b"))


def test_identifier_and_quoted_reference_terminals_are_different_products(family) -> None:
    """Only the reference terminal differs: the products are different languages."""
    base = dict(TextualTransitions=True, TextualStates=True, Graphical=False, IdentifierNames=False)
    plain = _derive(family, _find(family[2], **base, QuotedReferences=False))
    quoted = _derive(family, _find(family[2], **base, QuotedReferences=True))
    assert canonical_signature(plain) != canonical_signature(quoted)


@pytest.mark.parametrize("mutate", [
    lambda d: setattr(next(f for c in d.productPackage.eClassifiers for f in c.eStructuralFeatures), "lowerBound", 7),
    lambda d: setattr(next(c for c in d.productPackage.eClassifiers), "abstract", True),
    lambda d: setattr(d.grammarFragments[0].terminals[0], "pattern", "/changed/"),
    lambda d: d.grammarFragments[0].productions.remove(d.grammarFragments[0].productions[-1]),
    lambda d: d.semanticConstraints.remove(d.semanticConstraints[0]),
], ids=["multiplicity", "abstractness", "terminal pattern", "production", "constraint"])
def test_every_definition_change_changes_the_signature(family, mutate) -> None:
    cfg = _find(family[2], Graphical=True, TextualStates=True, TextualTransitions=True, IdentifierNames=True)
    dlang = _derive(family, cfg)
    before = canonical_signature(dlang)
    mutate(dlang)
    assert canonical_signature(dlang) != before


def test_scope_binding_change_changes_the_signature(family) -> None:
    cfg = _find(family[2], TextualTransitions=True, TextualStates=True, IdentifierNames=True)
    dlang = _derive(family, cfg)
    scopes = [s for itg in dlang.integrationFragments for s in itg.scopes]
    assert scopes
    before = canonical_signature(dlang)
    scopes[0].eContainer().scopes.remove(scopes[0])
    assert canonical_signature(dlang) != before
