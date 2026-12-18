"""Deterministic Ecore-to-Python Protocol & Registry Overload Generator."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pyecore.ecore import EAttribute, EClass, EEnum, EPackage, EReference

from models.ecore_registry import PACKAGE_ORDER, MetamodelRegistry
from models.paths import ANALYZER

ECORE_DATA_TYPE_MAP = {
    "EString": "str",
    "EInt": "int",
    "EIntegerObject": "int",
    "EBoolean": "bool",
    "EBooleanObject": "bool",
    "EFloat": "float",
    "EDouble": "float",
}

ECORE_META_CLASS_MAP = {
    "EPackage": "EPackage",
    "EClass": "EClass",
    "EAttribute": "EAttribute",
    "EReference": "EReference",
    "EStructuralFeature": "EStructuralFeature",
    "EObject": "EObject",
}


def _py_name(pkg_name: str, cls_name: str, collisions: set[str]) -> str:
    if cls_name in collisions:
        return f"{pkg_name.capitalize()}{cls_name}"
    return cls_name


def _map_feature_type(
    sf: Any,
    pkg_lookup: dict[EPackage, str],
    collisions: set[str],
) -> str:
    et = sf.eType
    if et is None:
        base = "Any"
    elif isinstance(sf, EAttribute):
        if isinstance(et, EEnum):
            base = "str"
        else:
            base = ECORE_DATA_TYPE_MAP.get(et.name, "Any")
    elif isinstance(sf, EReference):
        ep = et.ePackage
        if ep is not None and ep in pkg_lookup:
            base = _py_name(pkg_lookup[ep], et.name, collisions)
        elif et.name in ECORE_META_CLASS_MAP:
            base = ECORE_META_CLASS_MAP[et.name]
        else:
            base = "EObject"
    else:
        base = "Any"

    if sf.upper == -1 or sf.upper > 1:
        return f"EOrderedSet[{base}]"
    if sf.lower == 0:
        return f"{base} | None"
    return base


def _topo_sort_classes(classes: list[tuple[str, EClass]]) -> list[tuple[str, EClass]]:
    by_obj = {id(cls): (pkg, cls) for pkg, cls in classes}
    visited: set[int] = set()
    ordered: list[tuple[str, EClass]] = []

    def visit(pkg: str, cls: EClass) -> None:
        cid = id(cls)
        if cid in visited:
            return
        visited.add(cid)
        for sup in cls.eSuperTypes:
            if id(sup) in by_obj:
                spkg, scls = by_obj[id(sup)]
                visit(spkg, scls)
        ordered.append((pkg, cls))

    for pkg, cls in classes:
        visit(pkg, cls)
    return ordered


def generate_typed_models(out_path: Path | None = None) -> Path:
    reg = MetamodelRegistry()
    if out_path is None:
        out_path = ANALYZER / "models" / "typed" / "ecore_types.py"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    init_path = out_path.parent / "__init__.py"

    pkg_lookup: dict[EPackage, str] = {
        reg.packages[name]: name for name in PACKAGE_ORDER
    }

    all_classes: list[tuple[str, EClass]] = []
    name_counts: dict[str, int] = {}
    for pkg_name in PACKAGE_ORDER:
        pkg = reg.packages[pkg_name]
        for clf in pkg.eClassifiers:
            if isinstance(clf, EClass):
                all_classes.append((pkg_name, clf))
                name_counts[clf.name] = name_counts.get(clf.name, 0) + 1

    collisions = {name for name, cnt in name_counts.items() if cnt > 1}
    ordered_classes = _topo_sort_classes(all_classes)

    lines: list[str] = [
        '"""Auto-generated Python Protocol types from metamodels/ecore/*.ecore.',
        "",
        "DO NOT EDIT MANUALLY. Regenerate via: uv run python -m models.generate_types",
        '"""',
        "",
        "from __future__ import annotations",
        "",
        "from typing import TYPE_CHECKING, Any, Literal, Protocol, overload",
        "",
        "from pyecore.ecore import (",
        "    EAttribute,",
        "    EClass,",
        "    EObject,",
        "    EOrderedSet,",
        "    EPackage,",
        "    EReference,",
        "    EStructuralFeature,",
        ")",
        "",
        "class EObjectProtocol(Protocol):",
        "    eClass: EClass",
        "    eResource: Any",
        "    eContents: EOrderedSet[EObject]",
        "    def eContainer(self) -> EObject | None: ...",
        "    def eGet(self, feature: EStructuralFeature | str) -> Any: ...",
        "    def eSet(self, feature: EStructuralFeature | str, value: Any) -> None: ...",
        "    def eIsSet(self, feature: EStructuralFeature | str) -> bool: ...",
        "",
    ]

    exported_names: list[str] = []
    for pkg_name, cls in ordered_classes:
        py_cls = _py_name(pkg_name, cls.name, collisions)
        exported_names.append(py_cls)

        bases: list[str] = []
        for sup in cls.eSuperTypes:
            ep = sup.ePackage
            if ep is not None and ep in pkg_lookup:
                bases.append(_py_name(pkg_lookup[ep], sup.name, collisions))
        if not bases:
            bases = ["EObjectProtocol", "Protocol"]
        else:
            bases.append("Protocol")

        lines.append(f"class {py_cls}({', '.join(bases)}):")
        if not cls.eStructuralFeatures:
            lines.append("    pass")
        else:
            for sf in cls.eStructuralFeatures:
                ftype = _map_feature_type(sf, pkg_lookup, collisions)
                lines.append(f"    {sf.name}: {ftype}")
        lines.append("")

    # Generate TypedCreateMixin for MetamodelRegistry.create(...)
    lines.append("class TypedCreateMixin:")
    lines.append('    """Static overload signatures for MetamodelRegistry.create."""')
    lines.append("")
    lines.append("    if TYPE_CHECKING:")
    for pkg_name, cls in ordered_classes:
        py_cls = _py_name(pkg_name, cls.name, collisions)
        lines.append("        @overload")
        lines.append(
            f'        def create(self, pkg_name: Literal["{pkg_name}"], '
            f'cls_name: Literal["{cls.name}"], **kwargs: Any) -> {py_cls}: ...'
        )
    lines.append("        @overload")
    lines.append(
        "        def create(self, pkg_name: str, cls_name: str, **kwargs: Any) -> EObjectProtocol: ..."
    )
    lines.append(
        "        def create(self, pkg_name: str, cls_name: str, **kwargs: Any) -> EObjectProtocol: ..."
    )
    lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    init_lines = [
        '"""Generated typed Ecore Protocols."""',
        "",
        "from .ecore_types import (",
        *[f"    {name}," for name in exported_names],
        "    TypedCreateMixin,",
        ")",
        "",
        "__all__ = [",
        *[f'    "{name}",' for name in exported_names],
        '    "TypedCreateMixin",',
        "]",
        "",
    ]
    init_path.write_text("\n".join(init_lines), encoding="utf-8")
    return out_path


if __name__ == "__main__":
    p = generate_typed_models()
    print(f"GENERATED_ECORE_TYPES: {p}")
