# Published language product lines with generated notations (corpus phase 2)

The 28 published families of `datasets/D1`–`D5` (phase 1: abstract syntax, feature model, modules), each extended
with global notation features, default graphical and textual notations, the lexical notation modules, and
default design intentions, all produced by fixed rules (decisions Q17, Q18, Q21; listed below). Each family directory is self-contained: the phase-1 files
(`base.ecore`, `ext_*.ecore`, `PROVENANCE.md` unchanged; `family.hlpl` and `family.uvl` extended), one
`.langium` grammar per textual module, and `NOTATIONS.md`, which lists what every rule generated and the
family's variants and limitations.

Regenerate (deterministic) from the `port/` folders:

```
uv run python -m scripts.generate_notations          # from hybridlpl/analyzer
uv run python -m scripts.generate_notations --check  # also compare both analyzers on a sample
```

Checked by `tests/test_generated_notations.py`: every family is in sync with the generator, loads,
lifts, derives products, and the product and symbolic analyses agree on every configuration (when there
are at most 200) or on a fixed seeded sample of 200 configurations.

## Rules

Module activation: every generated element depends on the domain modules that declare the classes and
features it uses. Its module is active when its notation feature (`GraphicalCore`, `TextualCore`,
`IdentifierNames`, `QuotedReferences`) is selected and its domain condition holds: the conjunction of those
modules' activations (modules entailed by others under the feature model are dropped) and, for mappings,
rules, attachments, scopes, quoted references, and coverage intentions, the condition under which the
class can be attached: the disjunction, over the containments that can hold it, of the containment's
modules and the presence of a class conforming to its owner; for a class that no containment can hold,
its presence (models are forests: it is a top-level object). Without this condition, a rule would be
active in products where its attachment is ill-typed (a structural error), and a class present in a
product without a rule for it would still be required to be represented. Intention modules depend on the
domain only; intentions that always apply are top-level statements. Elements with the same condition share a
module, named after the condition (`alt<n>` when the name would be too long).

Five families use hand-adapted notations instead (DATASET D11): Capone-CS PetriNets, StateMachines,
Networking, and Factories, and Merlin-A ProcessModelling. Their notation modules, grammars, and intentions are
written by hand in `corpus-adapted/<source>/<family>/` (based on the published or public notations listed in
each family's `NOTATIONS.md`, which records their provenance) and copied here unchanged; the notation
features and the intention rules I1-I3 are the same as for the generated families.

- **N1.** Notation features (Q17): abstract `Notation` under the feature model's root, or-group {`GraphicalCore`, `TextualCore`}, optional `IdentifierNames` and `QuotedReferences`, constraint `QuotedReferences => TextualCore`.
- **G1 diagram node.** Q21 for forests: a concrete class that is not an edge class is a node in every containment that can hold it (labels: every attribute present whenever the mapping is; `endpoint`); here the containment's owner is not drawn, so its diagram shows the node.
- **G2 nested node.** Q21: as G1, for a containment whose owner is drawn as a node.
- **G3 edge class.** Q21: a concrete class with exactly two cross-references, both single-valued, and no containment is an edge (source: first reference, target: second) in every containment that can hold it.
- **G4 reference edge.** Q21: every cross-reference from a node class to a node class is a reference edge, with connect and disconnect tools; a reference edge joins two node mappings, so there is one per pair of node mappings whose classes conform to the reference's owner and target.
- **G5 tools.** Q21: node and edge creation tools initialize the naming attribute from input and the edge's two references from the endpoints; edit tools for every label with an input domain; delete tools.
- **G6 extension mapping.** Variant (no DSL construct adds labels to another module's mapping): attributes contributed by a module that the mapping's activation does not entail are labels of an extra mapping of the same class and containment in that module (edit tools only).
- **T1 rule.** Q21: one rule `'keyword' name=ID '{' ... '}'` per concrete class that some product can attach: attributes `'a' a=TERMINAL`, single references `'r' r=[T:ID]`, multi-valued `'r' r+=[T:ID] (',' r+=[T:ID])*`, optional items in `(...)?`; opaque datatypes use terminal rules.
- **T2 extension rule.** Variant (a production is all-or-nothing): features contributed by a module that the class's activation does not entail yield one more rule for the class in that module, with every feature present whenever that module is active.
- **T3 attachment.** Variant of nested blocks (the analyzers reach productions only through attachments): every rule is attached to each containment that can hold its class, and at top level in the products where none can (models are forests: such an object is top-level, DATASET D1; when a containment can hold the class in other products, the top-level attachment's module also requires that none can, `..._top`). The loader infers the attachment when exactly one containment of the family, or none, can hold the class, so the statement is written only otherwise (`attach C to Owner.cont`, `attach C at top level`; a second attachment of the same rule with the same activation goes to a module suffixed `_2`, since the loader names attachments by module and rule).
- **T4 cross-reference.** Q21: every textual cross-reference is scoped globally and named by the target's naming attribute: implicitly for an attribute `name` that the target declares or inherits, by `scope R.f named by T.a` otherwise.
- **L1 identifier names.** Q17: `IdentifierNames` restricts every string naming attribute to identifiers; the restriction also narrows the inputs of the tools that set the attribute (creation and edit tools read identifiers).
- **L2 quoted references.** Q17: `QuotedReferences` writes every textual cross-reference as a quoted string.
- **I1 coverage.** Q18: every concrete class is represented wherever a rule for it is attached, except diagram classes (top-level classes that hold others, the former root's role).
- **I2 addressability.** Q18: every textual cross-reference is addressable at every site (`at every site`).
- **I3 initialization.** Q18: every class with a creation tool can be constructed with its mandatory features (`by at least one operation`).

## Rules not expressible as stated, and the variants used

- **Nested containment blocks (Q21).** The grammar importer turns `children+=Child` into a containment
  assignment, but both analyzers reach productions only from attachments and rule calls, so a nested rule
  would be unreachable (a structural error). Every rule is instead attached to each containment that can
  hold its class, or at top level when none can; the statement is inferred when unambiguous (T3).
- **Datatype rules (Q21).** Langium datatype rules (parser rules returning a primitive) are rejected by the
  grammar importer, which requires every parser rule to return a domain class. Attributes of datatypes
  other than `EString` and `EInt` therefore use terminal rules (`BOOLEAN`, `NUMBER`, `CHAR`, `DATE`, one
  `<ENUM>_LITERAL` per enumeration, `VALUE` otherwise); the analysis treats both alike (an opaque datatype
  accepts any terminal).
- **Features added by modules.** A production and a mapping belong to one module, and the DSL cannot add
  assignments or labels to another module's production or mapping. Features contributed by a module whose
  activation the class's activation does not entail therefore yield an extension rule for the class in
  that module (T2: a complete rule, with every feature present whenever that module is), and an extension
  mapping that labels them (G6).
- **Mandatory references of nodes (Q21).** Creation tools initialize references only from edge endpoints,
  so node creation tools initialize only the naming attribute; each such case is listed in the family's
  `NOTATIONS.md`.
- **Top-level classes (Q18).** Models are forests: a class that no containment can hold is a top-level
  object, with a textual rule attached at top level (inferred) and no graphical mapping, since node
  mappings need a containment. A top-level class that holds others is a diagram class (the role of the
  former root: the diagram of its contents) and has no coverage intention. Several published metamodels
  keep their elements as resource contents referenced by non-containment references (e.g., Capone-pl and
  MERLIN Automata, MERLIN GPL, ComponentLang); these classes are now represented textually, and their
  coverage intentions fail in graphical-only products. A class that a containment holds only in some products
  (e.g., Automata `State` and `Transition`, held by `HierarchicalState` only with `Hierarchical`) is top-level
  in the others: its rule is also attached at top level, in a module (`..._top`) whose activation requires
  that no containment can hold it (DATASET D1).

## Prototype and analyzer limitations hit (recorded, not fixed)

Observed with the prototype as of 2026-12-10; `scripts.generate_notations --check` reports the current state.

- **Naming features in HLPL statements.** `Class.feature` finds a feature added by `extend` to the class or
  a supertype; among same-named features added by alternative modules (DATASET D12: Capone-CS Factories
  `Machine.inps`, PetriNets `Place.tokens`, `Transition.inPlaces`/`outPlaces`; DATASET D3: the exclusive
  declarations that emulate MERLIN cardinality modifiers, e.g., `Transition.ins`), the statement's kind and
  type select one (containment of the mapped class, attribute, cross-reference to the target class), and then
  the one whose declaring module is active wherever the statement's module is, so both modules get their
  notation. A statement that cannot tell two such features apart (same kind and type, and no declaring
  module entailed) names the first; the generator omits statements on the other one (listed per family).
- **Domain inconsistencies of the sources.** In MERLIN GPL (`Edge` whose supertype `Neighbor` is absent) and
  Merlin-A ClassDiagrams (`Association.methods` whose target `Method` is absent), both analyses report a
  structural error on the affected configurations (the generated notations do not use these elements).
  In MERLIN RoleBasedModelling, `RoleType` and `RoleGroup` inherit two `name` attributes (`NamedElement.name`
  and the `AbstractRole.name` added in phase 1), so no statement can name either one, and their coverage and
  initialization intentions fail in every product.

## Families

`G` node/edge/extension mappings and reference edges; `T` rules/extension rules; modules: graphical,
textual, identifier-names, quoted-references, intention modules; intentions: represent/addressability/
initialization.

| Source | Family | Domain configs | Configs | Modules (G/T/L/Q/I) | G | T | Intentions | Notes |
|---|---|---|---|---|---|---|---|---|
| Capone-CS | [StateMachines](D1-capone-cs/StateMachines/family/NOTATIONS.md) | 48 | 480 | 10/12/1/5/2 | 9/5/-, 0 | 11/- | 4/2/4 | adapted |
| Capone-CS | [PetriNets](D1-capone-cs/PetriNets/family/NOTATIONS.md) | 64 | 640 | 9/11/1/4/5 | 8/0/-, 6 | 13/- | 4/5/4 | adapted |
| Capone-CS | [Networking](D1-capone-cs/Networking/family/NOTATIONS.md) | 32 | 320 | 7/8/1/7/2 | 4/3/-, 4 | 10/- | 3/6/3 | adapted |
| Capone-CS | [Factories](D1-capone-cs/Factories/family/NOTATIONS.md) | 96 | 960 | 8/8/1/3/2 | 13/0/-, 4 | 15/- | 4/3/4 | adapted |
| Capone-pl | [Automata](D2-capone-pl/Automata/family/NOTATIONS.md) | 1440 | 14400 | 15/61/3/18/6 | 8/0/3, 18 | 9/27 | 8/16/8 | 4 |
| Capone-pl | [GPL](D2-capone-pl/GPL/family/NOTATIONS.md) | 16 | 160 | 9/9/1/2/3 | 3/0/3, 6 | 3/4 | 2/3/3 | 2 |
| Capone-pl | [Networking](D2-capone-pl/Networking/family/NOTATIONS.md) | 24 | 240 | 5/8/1/7/2 | 2/0/3, 4 | 4/6 | 3/6/2 | 3 |
| Capone-pl | [PetriNets](D2-capone-pl/PetriNets/family/NOTATIONS.md) | 64 | 640 | 8/10/2/4/5 | 3/0/3, 4 | 5/9 | 4/7/3 | 2 |
| Capone-pl | [StateMachines](D2-capone-pl/StateMachines/family/NOTATIONS.md) | 48 | 480 | 7/8/1/0/3 | 8/0/3, 0 | 5/2 | 4/0/8 | 1 |
| MERLIN (TSE) | [Automata](D4-merlin-tse/Automata/family/NOTATIONS.md) | 2016 | 20160 | 11/34/1/9/4 | 7/0/3, 8 | 6/13 | 5/9/7 | 2 |
| MERLIN (TSE) | [DDBBSchema](D4-merlin-tse/DDBBSchema/family/NOTATIONS.md) | 24 | 240 | 7/7/2/4/4 | 6/0/2, 5 | 7/4 | 6/5/6 | 5 |
| MERLIN (TSE) | [GPL](D4-merlin-tse/GPL/family/NOTATIONS.md) | 840 | 8400 | 0/20/2/8/11 | 0/0/0, 0 | 16/20 | 16/13/0 | 2 |
| MERLIN (TSE) | [GraphAlgorithms](D4-merlin-tse/GraphAlgorithms/family/NOTATIONS.md) | 192 | 1920 | 12/14/1/4/5 | 4/0/2, 12 | 4/7 | 4/6/4 | 2 |
| MERLIN (TSE) | [ProcessModelling](D4-merlin-tse/ProcessModelling/family/NOTATIONS.md) | 960 | 9600 | 8/8/1/1/7 | 8/1/0, 0 | 10/0 | 9/2/9 | 1 |
| MERLIN (TSE) | [RoleBasedModelling](D4-merlin-tse/RoleBasedModelling/family/NOTATIONS.md) | 32099328 | 320993280 | 14/41/2/15/31 | 17/7/0, 10 | 32/4 | 29/25/24 | 27 |
| MERLIN (TSE) | [StateMachines](D4-merlin-tse/StateMachines/family/NOTATIONS.md) | 5 | 50 | 5/6/1/2/3 | 6/1/2, 0 | 5/4 | 4/3/7 | 1 |
| MERLIN (TSE) | [RunningExample](D4-merlin-tse/RunningExample/family/NOTATIONS.md) | 16 | 160 | 5/5/1/2/3 | 3/0/1, 4 | 4/3 | 3/4/3 | 2 |
| MERLIN (examples) | [ComponentLang](D3-merlin-examples/ComponentLang/family/NOTATIONS.md) | 24 | 240 | 6/6/2/2/3 | 5/1/2, 0 | 10/2 | 10/8/6 | 1 |
| MERLIN (examples) | [ECommerce](D3-merlin-examples/ECommerce/family/NOTATIONS.md) | 52 | 520 | 2/16/4/4/7 | 2/0/0, 0 | 5/5 | 3/4/2 | 7 |
| MERLIN (examples) | [Graph](D3-merlin-examples/Graph/family/NOTATIONS.md) | 512 | 5120 | 13/16/2/4/8 | 6/0/1, 12 | 5/6 | 5/6/6 | 2 |
| MERLIN (examples) | [PetriNets](D3-merlin-examples/PetriNets/family/NOTATIONS.md) | 32 | 320 | 7/8/1/4/3 | 3/0/3, 4 | 4/6 | 3/4/3 | 2 |
| MERLIN (examples) | [PetriNetsSimple](D3-merlin-examples/PetriNetsSimple/family/NOTATIONS.md) | 8 | 80 | 5/5/1/2/3 | 3/0/1, 4 | 4/3 | 3/4/3 | 2 |
| Merlin-A | [ClassDiagrams](D5-merlin-a/ClassDiagrams/family/NOTATIONS.md) | 288 | 2880 | 12/12/4/10/7 | 8/0/4, 6 | 7/8 | 6/6/8 | 2 |
| Merlin-A | [Metamodelling](D5-merlin-a/Metamodelling/family/NOTATIONS.md) | 27648 | 276480 | 6/8/1/4/1 | 6/0/8, 52 | 7/10 | 6/4/6 | 1 |
| Merlin-A | [PetriNets](D5-merlin-a/PetriNets/family/NOTATIONS.md) | 256 | 2560 | 11/13/1/5/7 | 4/2/3, 5 | 6/8 | 6/9/6 | 1 |
| Merlin-A | [ProcessModelling](D5-merlin-a/ProcessModelling/family/NOTATIONS.md) | 1920 | 19200 | 39/18/1/9/10 | 9/1/-, 64 | 19/- | 10/3/10 | adapted |
| Merlin-A | [Relational](D5-merlin-a/Relational/family/NOTATIONS.md) | 576 | 5760 | 12/12/3/5/5 | 7/0/6, 7 | 8/8 | 7/7/7 | 7 |
| Merlin-A | [StateMachines](D5-merlin-a/StateMachines/family/NOTATIONS.md) | 12288 | 122880 | 20/38/2/14/12 | 17/3/8, 0 | 13/19 | 12/3/18 | 2 |

`Notes`: number of variants and limitations listed in the family's `NOTATIONS.md`; `adapted`: hand-adapted notations (DATASET D11; `<dataset>/<family>/adapted/`, provenance in the family's `NOTATIONS.md`), counted from the statements (`-`: no extension mappings or rules are distinguished).
