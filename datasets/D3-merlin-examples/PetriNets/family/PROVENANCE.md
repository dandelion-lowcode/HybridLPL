# PetriNets (MERLIN (examples)) — provenance

- **Source:** E. Guerra, J. de Lara, M. Chechik, R. Salay. Property Satisfiability Analysis for Product Lines of Modelling Languages. IEEE TSE 48(2):397-416, 2022 (tool examples)
- **URL:** http://miso.es/tools/merlin (example projects of the MERLIN tool)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/merlin-examples/x_PetriNets/`
- **Files used:** `PetriNets/model.xml`, `PetriNets/PetriNets.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 9 features, 0 cross-tree constraints, 32 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): EDouble
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### OCL invariants dropped (2)

- PetriNets.ecore: OCL invariants of `Place` dropped: boundedTokens
- PetriNets.ecore: presence condition of the OCL invariant of `Place` dropped with the invariant (boundedTokens: Bounded)

### Operations dropped (1)

- PetriNets.ecore: operation `Place.tokens()` dropped (OCL body / behaviour)

### Naming attributes added (1)

- added `Place.name : EString [1..1]`, a key unique model-wide (base metamodel, Ecore iD); `Place` is the target of a non-containment reference and has no name/id-like attribute

### Container side of containment opposites dropped (2)

- PetriNets.ecore: `Place.net : PetriNet [1..1]` dropped: container side of the containment `PetriNet.places` (eOpposite); the container is implied by the containment, and opposites are outside the analysis
- PetriNets.ecore: `Transition.net : PetriNet [1..1]` dropped: container side of the containment `PetriNet.trans` (eOpposite); the container is implied by the containment, and opposites are outside the analysis

## Modules

- `m_Object` when `Object`: Token, Place+(ctokens)
- `m_Simple` when `Simple`: Place+(itokens)
- `m_Bounded` when `Bounded`: Place+(bound)
- `m_Inhibitor` when `Inhibitor`: Transition+(inh)
- `m_Read` when `Read`: Transition+(read)
- `m_Priority` when `Priority`: Transition+(priority)
