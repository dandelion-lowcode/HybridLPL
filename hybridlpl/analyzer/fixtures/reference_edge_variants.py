"""Variants of the boundary family with a reflexive reference ``State.next`` and an optional reference
edge (``refedge``) for it; shared by the prototype tests and the evaluation tests of reference edges."""

from __future__ import annotations

from pathlib import Path

from authoring.hlpl_parser import load_hlpl_family
from composition.direct_derive import derive_product_direct, make_feature_configuration
from fixtures.boundary_variants import ECORE_STATE, replace_once, variant

NEXT_REF = '<eStructuralFeatures xsi:type="ecore:EReference" name="next" eType="#//State" lowerBound="{lo}" upperBound="-1"/>'
REFEDGE = """  refedge next_edge for State.next {
    state_node -> state_node
    label .name
  }
  connect next_edge
  disconnect next_edge
"""


def next_variant(tmp: Path, name: str, *, edge: str | None = REFEDGE, module: str = "mod_graphical_states",
                  lower: int = 0) -> Path:  # fmt: skip
    """``State.next : State [lower..*]``, with ``edge`` (DSL text) appended to ``module``."""

    def hlpl(s: str) -> str:
        if edge is None:
            return s
        head = f"module {module} {{\n"
        return replace_once(s, head, head + edge)

    return variant(tmp, name, hlpl=hlpl,
                   ecore=lambda s: replace_once(s, ECORE_STATE, ECORE_STATE + "\n    " + NEXT_REF.format(lo=lower)))  # fmt: skip


def derive(path: Path, cfg: dict) -> tuple:
    reg, fam, _ = load_hlpl_family(path)
    return derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg))
