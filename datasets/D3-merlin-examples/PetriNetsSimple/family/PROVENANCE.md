# PetriNetsSimple (MERLIN (examples)) — provenance

- **Source:** E. Guerra, J. de Lara, M. Chechik, R. Salay. Property Satisfiability Analysis for Product Lines of Modelling Languages. IEEE TSE 48(2):397-416, 2022 (tool examples)
- **URL:** http://miso.es/tools/merlin (example projects of the MERLIN tool)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/merlin-examples/x_PetriNetsSimple/`
- **Files used:** `SPLC_RunningExample/model.xml`, `SPLC_RunningExample/PetriNets.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 6 features, 0 cross-tree constraints, 8 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### OCL invariants dropped (4)

- PetriNets.ecore: OCL invariants of `Place` dropped: posTokens
- PetriNets.ecore: presence condition of the OCL invariant of `Place` dropped with the invariant (posTokens: Simple)
- PetriNets.ecore: OCL invariants of `Transition` dropped: isHierarchical
- PetriNets.ecore: presence condition of the OCL invariant of `Transition` dropped with the invariant (isHierarchical: Hierarchical)

### Naming attributes added (1)

- added `Place.name : EString [1..1]`, a key unique model-wide (base metamodel, Ecore iD); `Place` is the target of a non-containment reference and has no name/id-like attribute

### Container side of containment opposites dropped (3)

- PetriNets.ecore: `Place.net : PetriNet [1..1]` dropped: container side of the containment `PetriNet.places` (eOpposite); the container is implied by the containment, and opposites are outside the analysis
- PetriNets.ecore: `Token.place : Place [1..1]` dropped: container side of the containment `Place.tokens` (eOpposite); the container is implied by the containment, and opposites are outside the analysis
- PetriNets.ecore: `Transition.net : PetriNet [1..1]` dropped: container side of the containment `PetriNet.trans` (eOpposite); the container is implied by the containment, and opposites are outside the analysis

### Cardinality modifiers emulated by exclusive declarations (2)

- PetriNets.ecore: modifier on `Transition.input` (condition=StateMachine, min=1, max=1) emulated by two mutually exclusive declarations of `Transition.input`: [0..*] (source) when `!StateMachine`, [1..1] (modified) when `StateMachine`; identity is resolved per configuration
- PetriNets.ecore: modifier on `Transition.output` (condition=StateMachine, min=1, max=1) emulated by two mutually exclusive declarations of `Transition.output`: [0..*] (source) when `!StateMachine`, [1..1] (modified) when `StateMachine`; identity is resolved per configuration

### Inheritance modifiers kept at the source default (1)

- PetriNets.ecore: conditional inheritance modifier on class `Transition` (reduce=PetriNet, condition=not Hierarchical) not expressible; the supertypes as declared in the source file (the source default) are kept

## Modules

- `m_Object` when `Object`: Token, Place+(tokens)
- `m_Simple` when `Simple`: Place+(itokens)
- `m_c1` when `!StateMachine`: Transition+(input, output)
- `m_StateMachine` when `StateMachine`: Transition+(input, output)
