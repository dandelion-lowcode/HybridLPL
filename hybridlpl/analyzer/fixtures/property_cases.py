"""Mutation cases of the state-machine family for the three compatibility properties.

Used by ``tests/test_property_negatives.py`` and ``evaluation/rq2_mutations.py``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import derive_obligations, evaluate_compat_outcome
from authoring.hlpl_parser import load_hlpl_family
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family
from fixtures.paths import family_dir

BASE = {
    "StateMachine": True,
    "GraphicalStates": True,
    "TextualStates": False,
    "GraphicalTransitions": True,
    "TextualTransitions": True,
    "IdentifierNames": True,
    "QuotedReferences": False,
}

SCOPE_SRC = "  scope Transition.source named by State.name\n"
SCOPE_TGT = "  scope Transition.target named by State.name\n"
TEXT_STATES = '  grammar "mod_textual_states.langium"\n'
TEXT_TRANSITIONS = '  grammar "mod_textual_transitions.langium"\n'
STATE_ATTR = 'name="name" eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString" lowerBound="1" iD="true"'
# State's naming attribute renamed from `name` to `ident`: no implicit scope binding is inferred for the
# sites that target State (implicit scopes use an attribute called `name`).
RENAME_STATE_NAME = {
    "base.ecore": (STATE_ATTR, STATE_ATTR.replace('name="name"', 'name="ident"')),
    "family.hlpl": [("State.name", "State.ident"), ("state_node.name", "state_node.ident"),
                    ("label .name", "label .ident"), ("{ .name from", "{ .ident from")],
    "mod_textual_states.langium": ("name=", "ident="),
}


@dataclass
class Case:
    id: str
    expected: str
    cfg: dict[str, bool] = field(default_factory=dict)
    edits: dict[str, tuple[str, str] | list[tuple[str, str]]] = field(default_factory=dict)  # file -> edit(s)
    message: tuple[str, str] | None = None  # (report key, substring)
    exact: bool | None = None
    files: dict[str, str] = field(default_factory=dict)  # new files (name -> content), added before edits
    # reference features (of Transition) whose scope binding is made owner-relative after loading: the DSL
    # only writes global scopes, so a non-global scope is a programmatic mutation of the loaded family
    owner_scopes: tuple[str, ...] = ()


TRANSITION_CLASS = '  <eClassifiers xsi:type="ecore:EClass" name="Transition">'
STATE_ATTR_ELEM = '<eStructuralFeatures xsi:type="ecore:EAttribute" ' + STATE_ATTR + "/>"
ROOT_LAST_REF = (
    '<eStructuralFeatures xsi:type="ecore:EReference" name="transitions" '
    'eType="#//Transition" upperBound="-1" containment="true"/>'
)
VERTICES_REF = (
    '\n    <eStructuralFeatures xsi:type="ecore:EReference" name="vertices" eType="#//Vertex" '
    'upperBound="-1" containment="true"/>'
)
NOTES_REF = (
    '\n    <eStructuralFeatures xsi:type="ecore:EReference" name="notes" eType="#//Note" '
    'upperBound="-1" containment="true"/>'
)


def _note_class(abstract: bool) -> str:
    flag = ' abstract="true"' if abstract else ""
    return f'  <eClassifiers xsi:type="ecore:EClass" name="Note"{flag}/>\n' + TRANSITION_CLASS


# A containment role owned by a contained class: nested containment, inside the realizable fragment.
NESTED = [
    (STATE_ATTR_ELEM, STATE_ATTR_ELEM + NOTES_REF),
    (TRANSITION_CLASS, _note_class(False)),
]
# A class that no containment role holds: a top-level class of a forest, inside the realizable fragment
# (before step 3 it broke the "reachable from the root" condition).
UNCONTAINED = [(TRANSITION_CLASS, _note_class(False))]
# A class with a required containment to itself: breaks only the acyclic required containment condition.
REQUIRED_CYCLE = [(TRANSITION_CLASS,
    '  <eClassifiers xsi:type="ecore:EClass" name="Note">\n'
    '    <eStructuralFeatures xsi:type="ecore:EReference" name="next" eType="#//Note" lowerBound="1" '
    'containment="true"/>\n  </eClassifiers>\n' + TRANSITION_CLASS)]  # fmt: skip
# An additional containment role of StateMachine to a fresh class: stays inside the fragment.
EXTRA_ROOT_ROLE = [
    (ROOT_LAST_REF, ROOT_LAST_REF + NOTES_REF),
    (TRANSITION_CLASS, _note_class(False)),
]
# Same, but the class is abstract: breaks only the "concrete classes" condition.
ABSTRACT_CLASS = [
    (ROOT_LAST_REF, ROOT_LAST_REF + NOTES_REF),
    (TRANSITION_CLASS, _note_class(True)),
]
# Inheritance: State becomes a subclass of a concrete Vertex.
STATES_REF = (
    '<eStructuralFeatures xsi:type="ecore:EReference" name="states" '
    'eType="#//State" upperBound="-1" containment="true"/>'
)
STATE_CLASS = '<eClassifiers xsi:type="ecore:EClass" name="State">'
VERTEX_SUPER = (
    '<eClassifiers xsi:type="ecore:EClass" name="Vertex"/>\n'
    '  <eClassifiers xsi:type="ecore:EClass" name="State" eSuperTypes="#//Vertex">'
)
# `states` becomes 0..1, so State looks singleton under exact class matching, while a repeatable
# `vertices : Vertex[*]` can contain any number of States with equal names.
SINGLETON_BYPASS = [
    (STATES_REF, STATES_REF.replace(' upperBound="-1"', "") + VERTICES_REF),
    (STATE_CLASS, VERTEX_SUPER),
]
# States are contained only through the supertype-typed role `vertices : Vertex[*]`.
SUPERTYPED_ROLE = [
    (STATES_REF, VERTICES_REF.strip()),
    (STATE_CLASS, VERTEX_SUPER),
]
# State.name without the Ecore iD flag: no key.
NO_KEY = (STATE_ATTR, STATE_ATTR.replace(' iD="true"', ""))

# An optional `Guards` extension adds a mandatory `Transition.guard`; the edge-creation tool asks for it
# in every product, also where `Guards` is not selected (the attribute is then declared by no module).
GUARD_CARRIER = """<?xml version='1.0' encoding='UTF-8'?>
<ecore:EPackage xmlns:xmi="http://www.omg.org/XMI" xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" \
xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" name="statemachine_guards" \
nsURI="https://hlpl.org/examples/statemachine/guards" nsPrefix="statg" xmi:version="2.0">
  <eClassifiers xsi:type="ecore:EClass" name="TransitionExt_0">
    <eStructuralFeatures xsi:type="ecore:EAttribute" name="guard" \
eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString" lowerBound="1"/>
  </eClassifiers>
</ecore:EPackage>
"""
GUARD_MODULE = (
    "activate mod_graphical_states when GraphicalStates",
    "module mod_guards {\n  import classifiers TransitionExt_0 from \"ext_guards.ecore\"\n"
    "  extend Transition from TransitionExt_0.guard\n}\n"
    "activate mod_guards when Guards\nactivate mod_graphical_states when GraphicalStates",
)
GUARD_INPUT = ("  create transition_edge {\n    .source -> .target\n  }",
               "  create transition_edge {\n    .source -> .target\n    .guard from input STRING\n  }")
GUARD_FEATURE = ("            QuotedReferences\n", "            QuotedReferences\n            Guards\n")

CASES = [
    Case("baseline", "COMPATIBLE", exact=True),
    # --- representational coverage -------------------------------------------------------
    Case(
        "class-absent-from-every-notation",
        "INCOMPATIBLE",
        {"GraphicalStates": False, "GraphicalTransitions": False, "TextualTransitions": False},
        message=("coverage", "State"),
    ),
    Case(
        "representation-in-disabled-module",
        "INCOMPATIBLE",
        {"GraphicalStates": False, "GraphicalTransitions": False},
        message=("coverage", "State"),
    ),
    Case(
        "attribute-absent-from-every-notation",
        "INCOMPATIBLE",
        edits={"family.hlpl": ("    label .name\n", "")},
        message=("coverage", "name"),
    ),
    Case(
        "sole-textual-representation-attached-implicitly",
        "COMPATIBLE",
        {"GraphicalStates": False, "GraphicalTransitions": False, "TextualStates": True},
    ),
    Case(
        "several-alternative-representations-one-suffices",
        "COMPATIBLE",
        {"TextualStates": True},
        exact=True,
    ),
    # --- reference-site addressability -----------------------------------------------------
    Case(
        "lexical-mismatch-in-flat-schema",
        "INCOMPATIBLE",
        {"IdentifierNames": False},
        message=("addressability", "STRING"),
        exact=True,
    ),
    Case("repair-by-quoted-references", "COMPATIBLE", {"IdentifierNames": False, "QuotedReferences": True}),
    Case("repair-by-identifier-names", "COMPATIBLE", {"IdentifierNames": True}),
    Case(
        "name-uniqueness-removed",
        "INCOMPATIBLE",
        edits={"base.ecore": NO_KEY},
        message=("addressability", "uniqueness"),
    ),
    Case(
        "naming-presence-not-forced",
        "INCOMPATIBLE",
        edits={"base.ecore": (STATE_ATTR, STATE_ATTR.replace(' lowerBound="1"', ""))},
        message=("addressability", "presence"),
    ),
    Case(
        "no-binding-for-active-site",
        "INCOMPATIBLE",
        edits=RENAME_STATE_NAME,
        message=("addressability", "ScopeBinding"),
    ),
    Case(
        "failed-condition-outside-fragment-is-undetermined",
        "UNDETERMINED",
        {"IdentifierNames": False},
        edits={"base.ecore": REQUIRED_CYCLE},
        message=("undetermined", "STRING"),
        exact=False,
    ),
    Case(
        "nested-containment-role-stays-in-fragment",
        "INCOMPATIBLE",
        {"IdentifierNames": False},
        edits={"base.ecore": NESTED},
        message=("addressability", "STRING"),
        exact=True,
    ),
    Case(
        "uncontained-class-stays-in-fragment",
        "INCOMPATIBLE",
        {"IdentifierNames": False},
        edits={"base.ecore": UNCONTAINED},
        message=("addressability", "STRING"),
        exact=True,
    ),
    Case(
        "extra-containment-role-stays-in-fragment",
        "INCOMPATIBLE",
        {"IdentifierNames": False},
        edits={"base.ecore": EXTRA_ROOT_ROLE},
        message=("addressability", "STRING"),
        exact=True,
    ),
    Case(
        "abstract-class-leaves-fragment",
        "UNDETERMINED",
        {"IdentifierNames": False},
        edits={"base.ecore": ABSTRACT_CLASS},
        exact=False,
    ),
    Case(
        "explicit-binding-equal-to-the-implicit-one",
        "COMPATIBLE",
        edits={"family.hlpl": (TEXT_TRANSITIONS, TEXT_TRANSITIONS + SCOPE_SRC + SCOPE_TGT)},
        exact=True,
    ),
    Case(
        "duplicate-binding-is-ill-formed",
        "INCOMPATIBLE",
        edits={"family.hlpl": (TEXT_TRANSITIONS, TEXT_TRANSITIONS + SCOPE_SRC + SCOPE_SRC)},
        message=("structural", "Duplicate scope binding"),
    ),
    Case(
        "same-schema-outside-fragment-compatible-when-repaired",
        "COMPATIBLE",
        edits={"base.ecore": REQUIRED_CYCLE},
        exact=False,
    ),
    # --- outcome precedence and local unsupported bindings ---------------------------------
    Case(
        "nonglobal-binding-on-intended-site-unsupported",
        "UNSUPPORTED",
        owner_scopes=("source",),
        message=("unsupported", "Unsupported scope kind"),
        exact=False,
    ),
    Case(
        "incompatibility-not-masked-by-nonglobal-binding",
        "INCOMPATIBLE",
        owner_scopes=("source",),
        edits={"family.hlpl": ("  create transition_edge {\n    .source -> .target\n", "  create transition_edge {\n    .source from start\n")},
        message=("initialization", "Transition"),
    ),
    Case(
        "nonglobal-binding-without-intention-ignored",
        "COMPATIBLE",
        owner_scopes=("source",),
        edits={"family.hlpl": ("address Transition.source at every site\n", "")},
        exact=True,
    ),
    # --- inheritance ----------------------------------------------------------------------
    Case(
        "inheritance-singleton-bypass-not-compatible",
        "UNDETERMINED",
        edits={"base.ecore": [NO_KEY, *SINGLETON_BYPASS],
               "family.hlpl": (TEXT_STATES, TEXT_STATES + "  attach State to StateMachine.vertices\n")},
        message=("undetermined", "missing global uniqueness on 'State.name'"),
        exact=False,
    ),
    Case(
        # before step 3 a single-valued containment made State a singleton, so no key was needed; in a
        # forest any class has two top-level instances (Lean `no_single_instance_class`)
        "inheritance-control-without-supertype-incompatible",
        "INCOMPATIBLE",
        edits={
            "base.ecore": [NO_KEY, (STATES_REF, STATES_REF.replace(' upperBound="-1"', ""))],
        },
        message=("addressability", "uniqueness"),
        exact=True,
    ),
    Case(
        "inheritance-supertyped-containment-compatible",
        "COMPATIBLE",
        edits={
            "base.ecore": SUPERTYPED_ROLE,
            "family.hlpl": ("StateMachine.states", "StateMachine.vertices"),
        },
        exact=False,
    ),
    Case(
        "inheritance-supertyped-containment-unnamed-undetermined",
        "UNDETERMINED",
        edits={
            "base.ecore": [NO_KEY, *SUPERTYPED_ROLE],
            "family.hlpl": ("StateMachine.states", "StateMachine.vertices"),
        },
        exact=False,
    ),
    # --- notation referring to an attribute that no active module declares ----------------------
    Case(
        "tool-input-for-an-attribute-of-an-unselected-extension",
        "INCOMPATIBLE",
        {"Guards": False},
        files={"ext_guards.ecore": GUARD_CARRIER},
        edits={"family.uvl": GUARD_FEATURE, "family.hlpl": [GUARD_MODULE, GUARD_INPUT]},
        message=("structural", "initialization 'guard' does not belong"),
    ),
]

NOTE_CLASS = (
    '  <eClassifiers xsi:type="ecore:EClass" name="Transition">',
    '  <eClassifiers xsi:type="ecore:EClass" name="Note"/>\n'
    '  <eClassifiers xsi:type="ecore:EClass" name="Transition">',
)


def _run(case: Case, tmp: Path) -> tuple[str, str, dict]:
    for f in (family_dir("statemachine")).iterdir():
        (tmp / f.name).write_bytes(f.read_bytes())
    for name, content in case.files.items():
        (tmp / name).write_text(content, encoding="utf-8")
    for name, spec in case.edits.items():
        p = tmp / name
        text = p.read_text(encoding="utf-8")
        for old, new in [spec] if isinstance(spec, tuple) else spec:
            assert old in text, (case.id, name, old)
            text = text.replace(old, new)
        p.write_text(text, encoding="utf-8")
    cfg = {**BASE, **case.cfg}
    reg, lfam, _ = load_hlpl_family(tmp / "family.hlpl")
    for mod in lfam.modules:
        for ifrag in mod.integrationFragments:
            for sb in ifrag.scopes:
                if sb.site.feature.name in case.owner_scopes:
                    sb.scopeExpr.kind = reg.cls("constraints", "ScopeKind").OWNER
    val = lift_family(reg, lfam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    fcfg = make_feature_configuration(reg, lfam.featureModel, cfg)
    dlang, ctx = derive_product_direct(reg, lfam, fcfg)
    report = analyze_product_ecore(reg, lfam, dlang, ctx)
    return report["outcome"], evaluate_compat_outcome(cmod, cfg), report
