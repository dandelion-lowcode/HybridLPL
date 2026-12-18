"""Family variants of the focused regression examples (coverage alone, declared defaults).

Used by the tests and by ``evaluation/focused_examples_reference.py``, which checks them against the
reference semantics.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from fixtures.paths import family_dir

GUARDED_SOURCE = family_dir("statemachine_guarded")
GUARDED_EDGE = """  create guarded_transition_edge {
    .source -> .target
    .guard from input STRING
  }"""
FIXED_GUARD = GUARDED_EDGE.replace("guard from input STRING", 'guard = "true"')
COVERAGE_CONFIG = {
    "StateMachine": True, "Domain": True, "Notation": True, "Graphical": True, "Textual": False,
    "IdentifierNames": False, "Guards": True, "GraphicalStates": True, "GraphicalTransitions": True,
    "GraphicalGuards": True, "TextualStates": False, "TextualTransitions": False, "QuotedReferences": False,
}  # fmt: skip


def coverage_variant(tmp_path: Path, labelled: bool) -> Path:
    target = tmp_path / ("labelled" if labelled else "unlabelled")
    shutil.copytree(GUARDED_SOURCE, target)
    hlpl = (target / "family.hlpl").read_text(encoding="utf-8")
    assert hlpl.count(GUARDED_EDGE) == 1 and hlpl.count("    label .guard\n") == 1
    hlpl = hlpl.replace(GUARDED_EDGE, FIXED_GUARD)
    if not labelled:
        hlpl = hlpl.replace("    label .guard\n", "")
    (target / "family.hlpl").write_text(hlpl, encoding="utf-8")
    return target / "family.hlpl"



HIER_SOURCE = family_dir("statemachine_hier")
NAME = '<eStructuralFeatures xsi:type="ecore:EAttribute" name="name" eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString" lowerBound="1" iD="true"/>'  # the key attribute State.name
NAME_INIT = "  create state_node { .name from input STRING }\n"
DEFAULTS_BASE = dict(StateMachine=True, Domain=True, IdentifierNames=True, UnrestrictedNames=False, Notation=True,
            Graphical=False, GraphicalStates=False, GraphicalTransitions=False, Textual=False,
            TextualStates=False, TextualTransitions=False, QuotedReferences=False)  # fmt: skip
GRAPHICAL = DEFAULTS_BASE | dict(Graphical=True, GraphicalStates=True, GraphicalTransitions=True)
TEXTUAL = DEFAULTS_BASE | dict(Textual=True, TextualStates=True, TextualTransitions=True)


def defaults_variant(tmp_path: Path, *, default: bool, name_init: bool) -> Path:
    target = tmp_path / f"d{int(default)}i{int(name_init)}"
    shutil.copytree(HIER_SOURCE, target)
    ecore = (target / "base.ecore").read_text(encoding="utf-8")
    assert ecore.count(NAME) == 1
    if default:
        ecore = ecore.replace(NAME, NAME.replace('lowerBound="1"', 'lowerBound="1" defaultValueLiteral="unnamed"'))
    (target / "base.ecore").write_text(ecore, encoding="utf-8")
    hlpl = (target / "family.hlpl").read_text(encoding="utf-8")
    assert hlpl.count(NAME_INIT) == 1
    if not name_init:
        hlpl = hlpl.replace(NAME_INIT, "  create state_node\n")
    (target / "family.hlpl").write_text(hlpl, encoding="utf-8")
    return target / "family.hlpl"
