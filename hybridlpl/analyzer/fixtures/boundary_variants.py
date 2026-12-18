"""Family variants of the semantic-boundary regressions (tests/test_semantic_boundary.py).

Small variants of the hierarchical running example, built in a temporary directory. Also used by
``evaluation/focused_examples_reference.py`` to check selected variants against the reference semantics.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Callable

from fixtures.paths import family_dir

SOURCE = family_dir("statemachine_hier")
# The State class up to its key attribute `name` (insertion point for further features)
ECORE_STATE = ('<eClassifiers xsi:type="ecore:EClass" name="State">\n    <eStructuralFeatures xsi:type="ecore:EAttribute" name="name" '
               'eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString" lowerBound="1" iD="true"/>')  # fmt: skip
ECORE_MACHINE = '<eClassifiers xsi:type="ecore:EClass" name="StateMachine">'
REQUIRE_STATE = "initialize State by at least one operation\n"
STATES_CONTAINMENT = '<eStructuralFeatures xsi:type="ecore:EReference" name="states" eType="#//State" upperBound="-1" containment="true"/>'
STRING_ATTR = '<eStructuralFeatures xsi:type="ecore:EAttribute" name="{n}" eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString" lowerBound="{lo}"/>'
TEXTUAL_STATE_RULE = "State returns State: 'state' name=(ID | STRING);"

BASE = dict(StateMachine=True, Domain=True, IdentifierNames=True, UnrestrictedNames=False, Notation=True,
            Graphical=False, GraphicalStates=False, GraphicalTransitions=False, Textual=False,
            TextualStates=False, TextualTransitions=False, QuotedReferences=False)  # fmt: skip
GRAPHICAL = BASE | dict(Graphical=True, GraphicalStates=True, GraphicalTransitions=True)
TEXTUAL = BASE | dict(Textual=True, TextualStates=True, TextualTransitions=True)
UNRESTRICTED_TEXTUAL = TEXTUAL | dict(IdentifierNames=False, UnrestrictedNames=True)


def variant(tmp: Path, name: str, *, hlpl: Callable[[str], str] = lambda s: s,
            ecore: Callable[[str], str] = lambda s: s, states: Callable[[str], str] = lambda s: s) -> Path:  # fmt: skip
    target = tmp / name
    shutil.copytree(SOURCE, target)
    for fname, fn in (("family.hlpl", hlpl), ("base.ecore", ecore), ("mod_textual_states.langium", states)):
        text = (target / fname).read_text(encoding="utf-8")
        new = fn(text)
        (target / fname).write_text(new, encoding="utf-8")
    return target / "family.hlpl"


def replace_once(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, old
    return text.replace(old, new)


def description_variant(tmp: Path, represented: bool, explicit: bool) -> Path:
    hl = "internal State.description\n" + ("represent State.description\n" if explicit else "")
    rule = "State returns State: 'state' name=(ID | STRING) 'desc' description=STRING;"
    return variant(
        tmp, f"desc{int(represented)}{int(explicit)}",
        ecore=lambda s: replace_once(s, ECORE_STATE, ECORE_STATE + "\n    " + STRING_ATTR.format(n="description", lo=0)),
        hlpl=lambda s: replace_once(s, REQUIRE_STATE, REQUIRE_STATE + hl),
        states=(lambda s: replace_once(s, TEXTUAL_STATE_RULE, rule)) if represented else (lambda s: s),
    )  # fmt: skip


def machine_reference_variant(tmp: Path, name_lower: int = 1, *, key: bool = False) -> Path:
    """``State.machine`` refers textually to a ``StateMachine`` by its name ``StateMachine.name``
    (implicit global scope). Before step 3 the root class was a singleton, so its name needed no key; in a
    forest every class may have two instances (Lean ``no_single_instance_class``)."""
    machine_ref = '<eStructuralFeatures xsi:type="ecore:EReference" name="machine" eType="#//StateMachine"/>'
    name_attr = STRING_ATTR.format(n="name", lo=name_lower)
    if key:
        name_attr = name_attr.replace("/>", ' iD="true"/>')
    return variant(
        tmp, f"machine{name_lower}{int(key)}",
        ecore=lambda s: replace_once(replace_once(s, ECORE_MACHINE, ECORE_MACHINE + "\n    " + name_attr),
                                     ECORE_STATE, ECORE_STATE + "\n    " + machine_ref),
        states=lambda s: replace_once(s, TEXTUAL_STATE_RULE, "State returns State: 'state' name=(ID | STRING) 'in' machine=[StateMachine:STRING];"),
        hlpl=lambda s: s + "\naddress State.machine at every site\n",
    )  # fmt: skip


SINGLE_TARGET = '<eStructuralFeatures xsi:type="ecore:EReference" name="target" eType="#//State" lowerBound="1"/>'
MANY_TARGETS = '<eStructuralFeatures xsi:type="ecore:EReference" name="target" eType="#//State" lowerBound="1" upperBound="-1"/>'
SINGLE_TARGET_RULE = "'->' target=[State:ID] ';'"
TARGET_LIST_RULE = "'->' target+=[State:ID] (',' target+=[State:ID])* ';'"


def many_targets_variant(tmp: Path) -> Path:
    """Transitions with several targets, written textually as a separated list of cross-references."""
    path = variant(tmp, "many_targets", ecore=lambda s: replace_once(s, SINGLE_TARGET, MANY_TARGETS))
    grammar = path.parent / "mod_textual_transitions.langium"
    grammar.write_text(replace_once(grammar.read_text(encoding="utf-8"), SINGLE_TARGET_RULE, TARGET_LIST_RULE),
                       encoding="utf-8")  # fmt: skip
    return path


def datatype_variant(tmp: Path, label: str, datatype: str, *, key: bool = False, naming: bool = False) -> Path:
    """An internal optional attribute ``State.code`` of an Ecore datatype (EBoolean, EDouble, EInt, ...),
    optionally a key, optionally naming the targets of both transition references."""
    note = ' iD="true"/>' if key else "/>"
    attr = ('<eStructuralFeatures xsi:type="ecore:EAttribute" name="code" '
            f'eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//{datatype}"{note}')
    grammar = '  grammar "mod_textual_transitions.langium"\n'
    scopes = "".join(f"  scope Transition.{r} named by State.code\n" for r in ("source", "target"))
    named = (lambda s: replace_once(s, grammar, grammar + scopes)) if naming else (lambda s: s)
    return variant(
        tmp, label,
        ecore=lambda s: replace_once(s, ECORE_STATE, ECORE_STATE + "\n    " + attr),
        hlpl=lambda s: named(replace_once(s, REQUIRE_STATE, REQUIRE_STATE + "internal State.code\n")),
    )  # fmt: skip


def presence_variant(tmp: Path, label: str, groups: str | None, *, extra_attr: bool = False) -> Path:
    """``State.name`` optional, with an optional ``presentOneOf`` invariant on ``State`` (groups such as
    ``"name"`` or ``"name code"``); ``extra_attr`` adds an optional internal string attribute ``code``."""
    head = '<eClassifiers xsi:type="ecore:EClass" name="State">'
    note = ('\n    <eAnnotations source="urn:hlpl:domain">\n      <details key="presentOneOf" value="'
            + (groups or "") + '"/>\n    </eAnnotations>') if groups else ""
    state = ECORE_STATE.replace(head, head + note).replace('lowerBound="1" iD="true"', 'lowerBound="0" iD="true"')
    code = "\n    " + STRING_ATTR.format(n="code", lo=0) if extra_attr else ""
    return variant(
        tmp, label,
        ecore=lambda s: replace_once(s, ECORE_STATE, state + code),
        hlpl=(lambda s: replace_once(s, REQUIRE_STATE, REQUIRE_STATE + "internal State.code\n")) if extra_attr else (lambda s: s),
    )  # fmt: skip
