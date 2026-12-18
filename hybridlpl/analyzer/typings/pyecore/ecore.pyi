from __future__ import annotations

from collections.abc import Iterable, Iterator, MutableSequence
from typing import Any, ClassVar, Generic, TypeVar, overload

_T = TypeVar("_T")

class ECollection(MutableSequence[_T], Generic[_T]):
    @overload
    def __getitem__(self, index: int) -> _T: ...
    @overload
    def __getitem__(self, index: slice) -> list[_T]: ...
    @overload
    def __setitem__(self, index: int, value: _T) -> None: ...
    @overload
    def __setitem__(self, index: slice, value: Iterable[_T]) -> None: ...
    @overload
    def __delitem__(self, index: int) -> None: ...
    @overload
    def __delitem__(self, index: slice) -> None: ...
    def __len__(self) -> int: ...
    def __iter__(self) -> Iterator[_T]: ...
    def insert(self, index: int, value: _T) -> None: ...
    def append(self, value: _T) -> None: ...
    def extend(self, values: Iterable[_T]) -> None: ...
    def remove(self, value: _T) -> None: ...
    def clear(self) -> None: ...

class EOrderedSet(ECollection[_T], Generic[_T]): ...

class EObject:
    eClass: EClass
    eResource: Any
    eContents: EOrderedSet[EObject]
    def __init__(self, **kwargs: Any) -> None: ...
    def eContainer(self) -> EObject | None: ...
    def eGet(self, feature: EStructuralFeature | str) -> Any: ...
    def eSet(self, feature: EStructuralFeature | str, value: Any) -> None: ...
    def eIsSet(self, feature: EStructuralFeature | str) -> bool: ...
    def eAllContents(self) -> Iterator[EObject]: ...

class EModelElement(EObject):
    eAnnotations: EOrderedSet[EAnnotation]

class EAnnotation(EModelElement):
    source: str | None
    details: dict[str, str]
    contents: EOrderedSet[EObject]
    def __init__(self, source: str | None = ..., **kwargs: Any) -> None: ...

class ENamedElement(EModelElement):
    name: str
    def __init__(self, name: str = ..., **kwargs: Any) -> None: ...

class EClassifier(ENamedElement):
    ePackage: EPackage | None
    eTypeParameters: EOrderedSet[Any]

class EDataType(EClassifier):
    def __init__(self, name: str = ..., **kwargs: Any) -> None: ...

class EEnumLiteral(ENamedElement):
    value: int
    literal: str
    eEnum: EEnum | None
    def __init__(
        self,
        value: int = ...,
        name: str = ...,
        literal: str | None = ...,
        **kwargs: Any,
    ) -> None: ...

class EEnum(EDataType):
    eLiterals: EOrderedSet[EEnumLiteral]
    def __init__(
        self,
        name: str = ...,
        literals: Iterable[EEnumLiteral | str] = ...,
        **kwargs: Any,
    ) -> None: ...
    def getEEnumLiteral(self, name: str) -> EEnumLiteral | None: ...
    def __getattr__(self, name: str) -> EEnumLiteral: ...

class ETypedElement(ENamedElement):
    eType: EClassifier  # set in every loaded model
    lower: int
    upper: int
    many: bool
    required: bool
    ordered: bool
    unique: bool

class EStructuralFeature(ETypedElement):
    changeable: bool
    volatile: bool
    transient: bool
    default_value: Any
    defaultValueLiteral: str | None
    derived: bool
    eContainingClass: EClass  # set once the feature belongs to a class

class EAttribute(EStructuralFeature):
    iD: bool
    eAttributeType: EDataType
    def __init__(
        self,
        name: str = ...,
        eType: EClassifier | None = ...,
        lower: int = ...,
        upper: int = ...,
        default_value: Any = ...,
        iD: bool = ...,
        **kwargs: Any,
    ) -> None: ...

class EReference(EStructuralFeature):
    containment: bool
    container: bool
    resolveProxies: bool
    eOpposite: EReference | None
    eReferenceType: EClass
    def __init__(
        self,
        name: str = ...,
        eType: EClassifier | None = ...,
        lower: int = ...,
        upper: int = ...,
        containment: bool = ...,
        eOpposite: EReference | None = ...,
        resolveProxies: bool = ...,
        **kwargs: Any,
    ) -> None: ...

class EParameter(ETypedElement):
    def __init__(
        self, name: str = ..., eType: EClassifier | None = ..., **kwargs: Any
    ) -> None: ...

class EOperation(ETypedElement):
    eParameters: EOrderedSet[EParameter]
    eContainingClass: EClass  # set once the feature belongs to a class
    def __init__(
        self, name: str = ..., eType: EClassifier | None = ..., **kwargs: Any
    ) -> None: ...

class EClass(EClassifier):
    abstract: bool
    interface: bool
    eSuperTypes: EOrderedSet[EClass]
    eAllSuperTypes: list[EClass]
    eStructuralFeatures: EOrderedSet[EStructuralFeature]
    def eAllStructuralFeatures(self) -> set[EStructuralFeature]: ...
    eAttributes: list[EAttribute]
    eAllAttributes: list[EAttribute]
    eReferences: list[EReference]
    eAllReferences: list[EReference]
    eOperations: EOrderedSet[EOperation]
    eIDAttribute: EAttribute | None
    def __init__(
        self,
        name: str = ...,
        superclass: EClass | Iterable[EClass] | None = ...,
        abstract: bool = ...,
        interface: bool = ...,
        **kwargs: Any,
    ) -> None: ...
    def getEStructuralFeature(self, name: str) -> EStructuralFeature | None: ...
    def findEStructuralFeature(self, name: str) -> EStructuralFeature | None: ...
    def __call__(self, **kwargs: Any) -> EObject: ...

class EPackage(ENamedElement):
    nsURI: str | None
    nsPrefix: str | None
    eClassifiers: EOrderedSet[EClassifier]
    eSubpackages: EOrderedSet[EPackage]
    eSuperPackage: EPackage | None
    def __init__(
        self,
        name: str = ...,
        nsURI: str | None = ...,
        nsPrefix: str | None = ...,
        **kwargs: Any,
    ) -> None: ...
    def getEClassifier(self, name: str) -> EClassifier | None: ...

EString: EDataType
EInt: EDataType
EBoolean: EDataType
EFloat: EDataType
EDouble: EDataType
