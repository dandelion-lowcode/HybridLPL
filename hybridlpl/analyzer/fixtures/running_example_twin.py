"""Flat-feature-model twin of the running example.

``examples/statemachine`` was authored as the flat counterpart of ``examples/statemachine_hier`` (same
language definitions, flat feature model with cross-tree constraints). The hierarchical family has since
moved to explicit design intentions and `restrict` declarations, while the flat family keeps the
older authoring that many other tests anchor on (both use Ecore iD keys and inferred attachments and
scopes since step 3). The twin pairs the CURRENT running
example sources with the flat feature model, so the hierarchy tests keep comparing identical language
definitions under the two feature models.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from fixtures.paths import family_dir


def flat_twin(tmp: Path) -> Path:
    target = tmp / "statemachine_flat_twin"
    if not target.exists():
        shutil.copytree(family_dir("statemachine_hier"), target)
        shutil.copy(family_dir("statemachine") / "family.uvl", target / "family.uvl")
    return target / "family.hlpl"
