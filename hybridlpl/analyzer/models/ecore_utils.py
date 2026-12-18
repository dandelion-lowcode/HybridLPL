"""Typed PyEcore lookup and runtime validation utilities."""

from __future__ import annotations

from typing import Any

from pyecore.ecore import (
    EClass,
    EEnum,
    EEnumLiteral,
    EObject,
    EPackage,
    EStructuralFeature,
)


def require_epackage(obj: EObject) -> EPackage:
    if not isinstance(obj, EPackage):
        raise TypeError(f"Expected EPackage, got {type(obj).__name__}")
    return obj


def require_eclass(package: EPackage, name: str) -> EClass:
    classifier = package.getEClassifier(name)
    if not isinstance(classifier, EClass):
        raise TypeError(f"Expected EClass '{name}' in package '{package.name}'")
    return classifier


def require_eenum(package: EPackage, name: str) -> EEnum:
    classifier = package.getEClassifier(name)
    if not isinstance(classifier, EEnum):
        raise TypeError(f"Expected EEnum '{name}' in package '{package.name}'")
    return classifier


def require_enum_literal(enumeration: EEnum, name: str) -> EEnumLiteral:
    literal = enumeration.getEEnumLiteral(name=name)
    if literal is None:
        raise ValueError(f"Unknown enum literal '{name}' in '{enumeration.name}'")
    return literal


def require_estructural_feature(eclass: EClass, name: str) -> EStructuralFeature:
    sf = eclass.findEStructuralFeature(name)
    if sf is None:
        raise TypeError(
            f"Expected EStructuralFeature '{name}' on EClass '{eclass.name}'"
        )
    return sf


def require_nsuri(package: EPackage) -> str:
    uri = package.nsURI
    if not uri:
        raise ValueError(f"Package '{package.name}' has no namespace URI")
    return uri


def has_declared_default(feature: EObject) -> bool:
    """Whether an attribute declares a default value (``defaultValueLiteral``).

    PyEcore's ``default_value`` also returns implicit type defaults (0 for EInt, False for EBoolean) and
    ignores a literal read from XMI, so it is not a reliable notion of a declared default."""
    return getattr(feature, "defaultValueLiteral", None) is not None


def resolve_ecore(obj: Any) -> Any:
    """Unwrap a PyEcore lazy EProxy to its underlying EObject (None stays None).

    Typed ``Any``: PyEcore model elements expose their features as dynamic attributes, which no static
    type describes."""
    if obj is None:
        return None
    resolver = getattr(obj, "force_resolve", None)
    if callable(resolver):
        return resolver()
    return obj
