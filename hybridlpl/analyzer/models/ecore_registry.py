"""Authoritative Ecore package loader, ResourceSet registry, and XMI persistence (V7)."""

from __future__ import annotations

import gc
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeVar, cast

from pyecore.ecore import EObject, EPackage
from pyecore.resources import URI, ResourceSet

from models.ecore_utils import require_epackage, require_nsuri
from models.paths import ANALYZER, REPO

if TYPE_CHECKING:
    from models.typed import TypedCreateMixin
    from models.typed.ecore_types import EObjectProtocol

    _T = TypeVar("_T", bound=EObjectProtocol)
else:

    class TypedCreateMixin:
        pass

    _T = TypeVar("_T")

T = TypeVar("T")

PACKAGE_ORDER = (
    "variability",
    "constraints",
    "graphical",
    "textual",
    "integration",
    "family",
    "lifted",
    "capabilities",
    "analysis",
    "product",
)



def _portable_path(path: str) -> str:
    """``path`` relative to the repository root with forward slashes when inside it."""
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(REPO).as_posix()
    except ValueError:
        return resolved.as_posix()

class MetamodelRegistry(TypedCreateMixin):
    """Loads the 10 canonical .ecore packages and manages cross-resource XMI persistence."""

    def __init__(self, ecore_dir: Path | None = None) -> None:
        if ecore_dir is None:
            ecore_dir = ANALYZER / "metamodels" / "ecore"
        self.ecore_dir = ecore_dir
        self.rs = ResourceSet()
        self.packages: dict[str, EPackage] = {}
        for name in PACKAGE_ORDER:
            p = self.ecore_dir / f"{name}.ecore"
            res = self.rs.get_resource(URI(str(p)))
            pkg = require_epackage(res.contents[0])
            self.packages[name] = pkg
            self.rs.metamodel_registry[require_nsuri(pkg)] = pkg

    def cls(self, pkg_name: str, cls_name: str) -> Any:
        return self.packages[pkg_name].getEClassifier(cls_name)

    if not TYPE_CHECKING:

        def create(self, pkg_name: str, cls_name: str, **kwargs: Any) -> EObject:
            return self.cls(pkg_name, cls_name)(**kwargs)

    def register_package(self, pkg: EPackage) -> None:
        self.rs.metamodel_registry[require_nsuri(pkg)] = pkg

    def checkpoint(self) -> "RegistryCheckpoint":
        """The state to return to after each product of a loop over many products (see ``restore``)."""
        return RegistryCheckpoint(self)

    def released(self, items: Iterable[T]) -> Iterator[T]:
        """Yield each item and release the products derived in the loop body after it (``checkpoint``
        before the loop, ``restore`` after each iteration)."""
        checkpoint = self.checkpoint()
        for item in items:
            try:
                yield item
            finally:
                self.restore(checkpoint)

    def restore(self, checkpoint: "RegistryCheckpoint") -> None:
        """Release the products derived since ``checkpoint``: unregister the packages registered since (a
        derivation registers the collected package of ``derive_product_direct`` and the materialized
        product package), and give the objects alive at the checkpoint back their inverse-reference
        records (pyecore notes, on the target of every non-containment reference, the referencing object;
        a product references the family's objects, so without this every product stays reachable)."""
        for ns in [k for k in self.rs.metamodel_registry if k not in checkpoint.packages]:
            del self.rs.metamodel_registry[ns]
        for obj, rels in checkpoint.inverse:
            if obj._inverse_rels != rels:
                obj._inverse_rels = set(rels)


    def save_xmi(self, root_obj: EObject | EObjectProtocol, out_path: Path) -> Path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        res = self.rs.create_resource(URI(str(out_path)))
        res.append(cast(EObject, root_obj))
        res.save()
        return out_path

    def load_xmi(self, xmi_path: Path) -> EObject:
        res = self.rs.get_resource(URI(str(xmi_path)))
        return res.contents[0]

    def load_xmi_as(self, xmi_path: Path, expected_cls: type[_T]) -> _T:
        obj = self.load_xmi(xmi_path)
        actual_name = obj.eClass.name
        if actual_name != expected_cls.__name__:
            raise TypeError(
                f"Expected EClass '{expected_cls.__name__}' in {xmi_path}, got '{actual_name}'"
            )
        return cast(_T, obj)

    def save_analysis_bundle(
        self,
        out_dir: Path,
        lfam: Any,
        val: Any | None = None,
        cap: Any | None = None,
        cmod: Any | None = None,
    ) -> dict[str, Path]:
        """Persist a self-contained, portable Ecore resource graph."""
        out_dir.mkdir(parents=True, exist_ok=True)
        saved: dict[str, Path] = {}

        # 1. Persist source domain EPackages locally so cross-resource hrefs are portable.
        seen_pkgs: set[int] = set()
        for e_ns, pkg in list(self.rs.metamodel_registry.items()):
            if pkg in self.packages.values() or not e_ns:
                continue
            if getattr(pkg, "nsURI", None) == "http://www.eclipse.org/emf/2002/Ecore":
                continue
            if id(pkg) in seen_pkgs:
                continue
            seen_pkgs.add(id(pkg))
            ecore_out = out_dir / f"{pkg.name}.ecore"
            self.save_xmi(pkg, ecore_out)
            saved[f"ecore:{pkg.name}"] = ecore_out

        # 2. Save feature model, family, lifted, capabilities, compatibility in dependency order.
        if lfam.featureModel is not None:
            # the UVL location is recorded relative to the prototype root, not as this machine's path
            fm = lfam.featureModel
            uvl_path = getattr(fm, "uvlPath", None)
            if uvl_path:
                fm.uvlPath = _portable_path(uvl_path)
            try:
                saved["feature_model"] = self.save_xmi(fm, out_dir / "feature_model.xmi")
            finally:
                if uvl_path:
                    fm.uvlPath = uvl_path
        saved["family"] = self.save_xmi(lfam, out_dir / "family.xmi")
        if val is not None:
            saved["lifted"] = self.save_xmi(val, out_dir / "lifted.xmi")
        if cap is not None:
            saved["capabilities"] = self.save_xmi(cap, out_dir / "capabilities.xmi")
        if cmod is not None:
            saved["compatibility"] = self.save_xmi(cmod, out_dir / "compatibility.xmi")
        return saved


class RegistryCheckpoint:
    """Registered package nsURIs and the inverse-reference records of every EObject alive when taken."""

    def __init__(self, registry: MetamodelRegistry) -> None:
        self.packages = frozenset(registry.rs.metamodel_registry)
        self.inverse = inverse_records()


def inverse_records() -> list[tuple[EObject, frozenset[Any]]]:
    """The inverse-reference records of every EObject alive now (see ``MetamodelRegistry.restore``)."""
    return [(o, frozenset(o._inverse_rels)) for o in gc.get_objects()
            if isinstance(o, EObject) and hasattr(o, "_inverse_rels")]  # fmt: skip


@contextmanager
def families_released() -> Iterator[None]:
    """Release the families loaded in the block, for processes that load many (tests, ``generate_notations
    --check``). pyecore's module-level objects (``EInt``, ``EString``, ...) note every attribute typed with them
    as an inverse reference, so a loaded family stays reachable after its registry is dropped; ``released``
    cannot help, since the family is loaded before its checkpoint. On exit, every object alive on entry gets back
    its records. Objects created in the block may be read after it, but not deleted nor have their references
    changed (pyecore would look for the records released here)."""
    before = inverse_records()
    try:
        yield
    finally:
        for obj, rels in before:
            if obj._inverse_rels != rels:
                obj._inverse_rels = set(rels)
