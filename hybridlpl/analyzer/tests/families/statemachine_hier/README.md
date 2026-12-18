# Hierarchical state-machine family (earlier running example; the running example is now `../sm_example`)

| File | Role |
| --- | --- |
| `base.ecore` | Base abstract syntax (Ecore XMI). **This is the file the prototype loads** (`metamodel "base.ecore"`). |
| `base.emf` | The same metamodel in Emfatic, the textual concrete syntax of Ecore. Human-readable view, kept in sync by hand. |
| `family.hlpl` | Modules, refinements, graphical syntax, integration, design intentions, and module activations. |
| `mod_textual_*.langium` | Textual productions and terminals of the two textual modules. |
| `family.uvl` | Feature model. |

## Keys and forests

Models are forests: there is no root class, and any object may be top-level (not contained). The
name-uniqueness constraint is the Ecore `iD` flag of `State.name` (`iD="true"` in `base.ecore`, `id attr` in
`base.emf`). An `iD` attribute is a key: its values are unique model-wide among the instances of its class.
The HLPL loader (`authoring/hlpl_parser.py`, `is_key_attribute`) translates every `iD` attribute into a
`UniqueNameConstraint` with a global context. The earlier `urn:hlpl:domain` keys `root` and `uniqueWithin`
and the statements `root C` and `unique C.a within root` were removed; the loader rejects them with an
explanatory error.

Attachments and scopes are inferred: a textual entry production is attached to the only containment that
can hold its class (or at top level if none can; two or more candidates are an error that asks for an
explicit `attach`), and each reference site whose target class has an attribute `name` is scoped globally
by it.

## Domain annotations

Annotations with source `urn:hlpl:domain` carry one supported key, `presentOneOf`, which declares positive
presence invariants on a class. Its value lists one or more
invariants separated by `;`, each a space-separated list of attributes of the class (own or inherited):
every instance must store a value for at least one attribute of each invariant. For example,
`presentOneOf="a b; c"` on class `C` means that every `C` stores `a` or `b`, and stores `c`. The loader
translates each invariant into a `PresenceConstraint` (owner class and attributes); an invariant that
lists a single optional attribute forces its presence, so that attribute can serve as a naming attribute.
Empty groups and names that are not attributes of the class are rejected. The running example does not
use this key; in Emfatic it reads `@hlpl(presentOneOf="a b; c")` on the class, with
`@EmfaticAnnotationMap(hlpl="urn:hlpl:domain")` at the top of the file.

## Emfatic and Ecore

In `base.emf`, `id attr` sets the Ecore `iD` flag. The prototype does **not** read `.emf` files.

`base.ecore` is checked in, together with `base.emf`. To regenerate it, open `base.emf` in Eclipse with the
Emfatic plug-in and run *Generate Ecore Model*. This conversion has not been run for this repository; the
current `base.ecore` was written to match `base.emf`. After any change, check that both files declare the
same package namespace, classes, features, `iD` flags, and `urn:hlpl:domain` annotations.
