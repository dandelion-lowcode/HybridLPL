"""Supported-input boundary of the analysis with respect to the reference abstraction.

The mathematical development abstracts a language definition into classes, single-valued attributes
(identifier, string, integer, or any other datatype, whose values are opaque), and references that are
required or optional and single- or multi-valued (a lower bound above 1 is relaxed to required and
reported). Only identifier and string attributes can name reference targets. Exactness additionally needs a
realizable schema (the nested-containment fragment ``checkRealizable``, ``analysis/nested_fragment.py``).
These element-local predicates state which canonical Ecore constructs fall outside that abstraction.
They are shared by the product analyzer, the symbolic analyzer, and the semantic projection, so the
three agree on the boundary; the analysis decisions themselves stay in each analyzer.

Treatment (identical in both analyzers):

* a schema construct outside the abstraction makes the schema not realizable, so failed
  sufficient addressability conditions are undetermined rather than proved;
* a non-global key constraint and a visibility override on a class make the product UNSUPPORTED;
* a binding on an intended site that names by an unsupported domain (integers, opaque datatypes) is a
  local UNSUPPORTED obligation that never yields a proved failure (``namingDomainSupported``);
* a key over an opaque datatype makes the schema not realizable (``OpaqueKeysOk``).
"""

from __future__ import annotations

from typing import Any

from models.ecore_utils import resolve_ecore

STRING_TYPES = frozenset({"EString"})
INT_TYPES = frozenset({"EInt", "EInteger"})
LEXICAL_TYPES = STRING_TYPES | INT_TYPES  # every other datatype is opaque (``LexDomain.other``)


def _type_name(feature: Any) -> str:
    return getattr(resolve_ecore(feature.eType), "name", "") or ""


def feature_outside_abstraction(feature: Any) -> str | None:
    """Why a structural feature lies outside the reference abstraction (None if it is inside)."""
    f = resolve_ecore(feature)
    owner = getattr(f.eContainingClass, "name", "?")
    where = f"'{owner}.{f.name}'"
    if f.eClass.name == "EAttribute" and f.lower not in (0, 1):
        return f"lower bound {f.lower} of {where} is outside the abstraction"
    if f.eClass.name == "EAttribute":
        if f.upper != 1:
            return f"attribute {where} is multi-valued"
        return None
    if getattr(f, "eOpposite", None) is not None:
        return f"reference {where} has an opposite"
    if f.upper == 0:
        return f"reference {where} has upper bound 0"
    return None


def relaxed_multiplicity(feature: Any) -> str | None:
    """A reference multiplicity the analysis relaxes to a supported flavor (None if exact).

    References are analyzed as optional or required (lower bound 0 or at least 1) and single- or
    multi-valued (upper bound 1 or more). A lower bound above 1 is relaxed to required; the
    relaxation is reported, since an operation that sets one target is then deemed adequate."""
    f = resolve_ecore(feature)
    if f.eClass.name == "EReference" and f.lower > 1:
        owner = getattr(f.eContainingClass, "name", "?")
        upper = "*" if f.upper == -1 else f.upper
        return f"'{owner}.{f.name}' [{f.lower}..{upper}] relaxed to [1..{'1' if f.upper == 1 else '*'}]"
    return None


def naming_attribute_unsupported(attribute: Any) -> str | None:
    """Why a naming attribute cannot be analyzed (None if supported)."""
    a = resolve_ecore(attribute)
    if a is None or a.eClass.name != "EAttribute":
        return None  # reported elsewhere (undeclared naming attribute)
    if a.upper != 1:
        return f"naming attribute '{a.name}' is multi-valued"
    if _type_name(a) not in STRING_TYPES:
        return f"naming attribute '{a.name}' has type '{_type_name(a)}' (only identifier and string names)"
    return None


def is_opaque_attribute(attribute: Any) -> bool:
    """The attribute's datatype is opaque to the lexical analysis (``LexDomain.isOpaque``)."""
    a = resolve_ecore(attribute)
    return a is not None and a.eClass.name == "EAttribute" and _type_name(a) not in LEXICAL_TYPES


def naming_domain(attribute: Any, identifier_restricted: bool) -> str:
    """Admissible lexical domain of a supported (string) naming attribute: ID or STRING."""
    return "ID" if identifier_restricted else "STRING"


# Graphical input domain of an unrestricted attribute, by datatype (the inverse of the projection's
# domain mapping: EString -> STRING, EInt -> INT, EBoolean -> BOOLEAN); any other datatype has none.
TYPE_INPUT_DOMAINS = {"EString": "STRING", "EInt": "INT", "EInteger": "INT", "EBoolean": "BOOLEAN"}


def attribute_lexical_domain(attribute: Any, restrictions: list[str]) -> str | None:
    """Lexical domain of an attribute in a product, as an input-domain name (None if opaque).

    ``restrictions`` are the domain names of the active lexical restrictions of the attribute
    (``lexical C.a is D`` or ``restrict C.a to D``); several restrictions intersect, so ID prevails."""
    if "ID" in restrictions:
        return "ID"
    if restrictions:
        return restrictions[0]
    return TYPE_INPUT_DOMAINS.get(_type_name(resolve_ecore(attribute)))


def tool_input_ok(input_domain: str, attribute: Any, restrictions: list[str]) -> bool:
    """A tool input that sets an attribute reads exactly its lexical domain (``TypedGraph``: the
    domain of each tool init equals the attribute's domain). In a composed product, a lexical
    restriction of the attribute has already narrowed the input to the restricted domain
    (``applyToolRefinements``), so only an unrestricted mismatch fails."""
    return input_domain == attribute_lexical_domain(attribute, restrictions)


def domain_covered(domain: str, terminal: str) -> bool:
    """A terminal encodes every value of the domain (``domainLeq`` of the reference semantics)."""
    return (domain, terminal) in {("ID", "ID"), ("ID", "STRING"), ("STRING", "STRING")}


# Recognized terminal patterns (exact spellings; any other pattern is not recognized). Langium's
# default value converter decodes by rule name: STRING is unquoted, INT is read as a number, and every
# other rule (ID included) is the identity. Hence an identity-decoded terminal whose pattern is an
# identifier pattern encodes identifiers whatever its name; quoted strings and integers are recognized
# only under the names STRING and INT, whose decoding unquotes and parses them.
ID_PATTERNS = frozenset({
    r"/[_a-zA-Z][\w_]*/", r"/[_a-zA-Z]\w*/", r"/[a-zA-Z_][\w]*/", "/[a-zA-Z_][a-zA-Z0-9_]*/",
    "/[_a-zA-Z][a-zA-Z0-9_]*/", "/[A-Za-z_][A-Za-z0-9_]*/",
})
ESCAPED_ID_PATTERNS = frozenset({r"/\^?[_a-zA-Z][\w_]*/"})  # Langium's ID: a leading ^ is stripped
STRING_PATTERNS = frozenset({r'/"(\\.|[^"\\])*"/', r'''/"(\\.|[^"\\])*"|'(\\.|[^'\\])*'/'''})
INT_PATTERNS = frozenset({"/[0-9]+/", r"/\d+/"})


def terminal_kind(terminal: Any) -> str | None:
    """Lexical kind of a terminal definition: ``ID``, ``STRING``, ``INT``, or None if not recognized.

    Recognition uses the pattern and the decoding implied by the rule name (pattern plus decoding),
    never the name alone: an identity-decoded rule with an identifier pattern is ``ID``."""
    t = resolve_ecore(terminal)
    if t is None or bool(getattr(t, "hidden", False)):
        return None
    name, pattern = t.name, t.pattern
    if name == "STRING":
        return "STRING" if pattern in STRING_PATTERNS else None
    if name == "INT":
        return "INT" if pattern in INT_PATTERNS else None
    if pattern in ID_PATTERNS or (name == "ID" and pattern in ESCAPED_ID_PATTERNS):
        return "ID"
    return None


def assignment_terminal_status(terminal: Any, datatype: Any) -> str:
    """``ok``, ``incompatible``, or ``unrecognized`` for a terminal assigning an attribute of ``datatype``.

    String attributes take identifier or string terminals, integer attributes integer terminals; an
    unrecognized terminal is outside the abstraction. Opaque datatypes (``LexDomain.other``) accept any
    datatype rule: they never name targets, so the analysis needs no lexical facts about them."""
    name = getattr(resolve_ecore(datatype), "name", "") or ""
    if name not in LEXICAL_TYPES:
        return "ok"
    kind = terminal_kind(terminal)
    if kind is None:
        return "unrecognized"
    if name in STRING_TYPES:
        return "ok" if kind in ("ID", "STRING") else "incompatible"
    return "ok" if kind == "INT" else "incompatible"


def key_unsupported(constraint: Any) -> str | None:
    """Only keys over the whole model (global scope, Ecore iD) establish uniqueness."""
    kind = getattr(getattr(getattr(constraint, "context", None), "kind", None), "name", "GLOBAL")
    if kind != "GLOBAL":
        return f"key on '{resolve_ecore(constraint.attribute).name}' has non-global scope '{kind}'"
    return None


def visibility_unsupported(override: Any) -> str | None:
    """Visibility overrides are supported on attributes (they exempt them from implied coverage)."""
    el = resolve_ecore(override.element)
    if getattr(el, "eClass", None) is not None and el.eClass.name == "EClass":
        return f"visibility override on class '{el.name}'"
    return None
