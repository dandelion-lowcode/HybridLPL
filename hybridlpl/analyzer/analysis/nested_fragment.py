"""Realizable schema fragment over a concrete product (Lean ``NestedModels``, forest models).

Executable mirrors of the reference semantics (``proofs/lean/HybridPLCore``), over a neutral view of
a product schema: classes (any hashable identities) and their references. Models are forests: there
is no root class, any object may be top-level, and every class of a realizable schema has two
distinct instances in some admissible model (``every_class_two_instances``), so uniqueness of a name
can only come from a key.

* ``mand_walk`` is ``mandWalk``: a chain of ``k`` required containment roles starts at ``c``;
* ``comp_size`` is ``compSize`` (the mandatory completion of one object: required containment walks
  of length at most the number of classes) and ``max_comp`` is ``maxComp``;
* ``model_bound`` is ``modelBound = (|classes| + 1) * maxComp``, the size bound of the canonical
  counterexample models (one top-level object per class plus one extra top-level object, each with
  its mandatory completion).

The product analyzer, the witness validator, and the corpus report use these functions; the symbolic
analyzer builds the same recursion as presence-conditioned formulas.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, eq=False)
class Role:
    """A reference of the abstraction (``RefDecl``); identity is the declaration itself."""

    ref: Any
    owner: Hashable
    target: Hashable
    containment: bool
    required: bool
    upper_one: bool


def roles_of(classes: Sequence[Any]) -> list[Role]:
    """The references declared by Ecore classes (own features only, as in the projection)."""
    out: list[Role] = []
    for c in classes:
        for f in c.eStructuralFeatures:
            if f.eClass.name == "EReference":
                out.append(Role(f, c, f.eType, bool(f.containment), f.lower >= 1, f.upper == 1))
    return out


class NestedSchema:
    """Memoized fuel-bounded recursions of the realizable fragment over one schema.

    Classes are compared with ``==`` (Ecore classes by identity, class names by value)."""

    def __init__(self, classes: Sequence[Hashable], roles: Sequence[Role]) -> None:
        self.classes = list(classes)
        self.roles = list(roles)
        self.n = len(self.classes)
        self._req_out: dict[Any, list[Role]] = {}
        for r in self.roles:
            if r.containment and r.required:
                self._req_out.setdefault(r.owner, []).append(r)
        self._mand: dict[tuple[int, Any], bool] = {}

    def mand_walk(self, k: int, c: Any) -> bool:
        """``mandWalk A k c``."""
        key = (k, c)
        if key not in self._mand:
            self._mand[key] = k == 0 or any(self.mand_walk(k - 1, r.target) for r in self._req_out.get(c, []))
        return self._mand[key]

    def graph_failures(self, name: Callable[[Any], str]) -> list[str]:
        """Violated containment-graph condition of ``checkRealizable`` (acyclic required containment),
        with a reason per class. Forests impose no reachability and allow containing any class."""
        return [f"class '{name(c)}' starts a cycle of required containments"
                for c in self.classes if self.mand_walk(self.n, c)]  # fmt: skip

    def comp_size(self, c: Any) -> int:
        """``compSize A c``: required containment walks of length at most ``|classes|`` from ``c``
        (the object itself and the objects its required containments create below it)."""
        level: dict[Any, int] = {c: 1}  # walks of the current length, by end class
        total = 1
        for _ in range(self.n):
            nxt: dict[Any, int] = {}
            for end, count in level.items():
                for r in self._req_out.get(end, []):
                    nxt[r.target] = nxt.get(r.target, 0) + count
            level = nxt
            total += sum(level.values())
        return total

    def max_comp(self) -> int:
        """``maxComp A``: the largest mandatory completion over the declared classes (0 without classes)."""
        return max((self.comp_size(c) for c in self.classes), default=0)

    def model_bound(self) -> int:
        """``modelBound A = (|classes| + 1) * maxComp A``."""
        return (self.n + 1) * self.max_comp()
