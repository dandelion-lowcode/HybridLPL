# PetriNets (Merlin-A) — provenance

- **Source:** J. de Lara, E. Guerra. Adaptive Modelling Languages: Abstract Syntax and Model Migration
- **URL:** https://github.com/jdelara/merlin-a (example projects)
- **License:** MIT (per the repository; the license file is not part of the downloaded example archives)
- **Upstream copy:** `corpus/upstream/merlin-a/x_adaptive_petri_nets/`
- **Files used:** `AdaptivePetriNets/model.xml`, `AdaptivePetriNets/PetriNets.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 14 features, 0 cross-tree constraints, 256 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): EDouble
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### OCL invariants dropped (3)

- PetriNets.ecore: OCL invariants of `Place` dropped: boundedTokensSimple, boundedTokensObject
- PetriNets.ecore: presence condition of the OCL invariant of `Place` dropped with the invariant (boundedTokensSimple: Bounded and Simple)
- PetriNets.ecore: presence condition of the OCL invariant of `Place` dropped with the invariant (boundedTokensObject: Bounded and Object)

## Modules

- `m_Object` when `Object`: Token, Place+(ctokens)
- `m_Weight` when `Weight`: Arc, ArcPT, ArcTP, PetriNet+(arcs)
- `m_Simple` when `Simple`: Place+(itokens)
- `m_Bounded` when `Bounded`: Place+(bound)
- `m_c1` when `false`: Place+(boundPlace)
- `m_Hierarchy` when `Hierarchy`: Transition+(contents)
- `m_c2` when `!Weight`: Transition+(ins, outs)
- `m_Inhibitor` when `Inhibitor`: Transition+(inh)
- `m_Read` when `Read`: Transition+(read)
- `m_Reset` when `Reset`: Transition+(reset)
- `m_Priority` when `Priority`: Transition+(priority)
