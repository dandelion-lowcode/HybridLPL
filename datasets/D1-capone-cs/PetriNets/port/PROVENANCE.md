# PetriNets (Capone-CS) — provenance

- **Source:** A. Garmendía, E. Guerra, J. de Lara. Product Lines of Graphical Modelling Languages. MODELS 2024, pp. 69-79, https://doi.org/10.1145/3640310.3674082
- **URL:** https://github.com/antoniogarmendia/capone-graphical-pl (folder capone-examples/)
- **License:** EPL-2.0
- **Upstream copy:** `corpus/upstream/capone-graphical-pl/capone-examples/PetriNets.pl.visualization/`
- **Files used:** `modules/Arcs/Arcs.capone`, `modules/Arcs/Arcs.ecore`, `modules/Arcs/Inhibitor/Inhibitor.capone`, `modules/Arcs/Inhibitor/Inhibitor.ecore`, `modules/Arcs/Read/Read.capone`, `modules/Arcs/Read/Read.ecore`, `modules/Arcs/Unweighted/Unweighted.capone`, `modules/Arcs/Unweighted/Unweighted.ecore`, `modules/Arcs/Weighted/Weighted.capone`, `modules/Arcs/Weighted/Weighted.ecore`, `modules/Places/Capacity/Capacity.capone`, `modules/Places/Capacity/Capacity.ecore`, `modules/Places/Places.capone`, `modules/Places/Places.ecore`, `modules/Tokens/IntTokens/IntTokens.capone`, `modules/Tokens/IntTokens/IntTokens.ecore`, `modules/Tokens/ObjectTokens/ObjectTokens.capone`, `modules/Tokens/ObjectTokens/ObjectTokens.ecore`, `modules/Tokens/Tokens.capone`, `modules/Tokens/Tokens.ecore`, `modules/Transitions/Delay/Delay.capone`, `modules/Transitions/Delay/Delay.ecore`, `modules/Transitions/Transitions.capone`, `modules/Transitions/Transitions.ecore`, `PetriNets.capone`, `PetriNets.ecore`, `PetriNets.xml`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 14 features, 0 cross-tree constraints, 64 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the root module's metamodel (base.ecore)
- one module per Capone module, activated by the feature of the same name; classes new in a module are imported, features added to classes of the base or of an ancestor module are module extensions
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### Naming attributes added (1)

- added `Place.name : EString [1..1]`, a key unique model-wide (base metamodel, Ecore iD); `Place` is the target of a non-containment reference and has no name/id-like attribute

## Modules

- `Arcs` when `Arcs`: no additions
- `Inhibitor` when `Inhibitor`: Transition+(inhibitorPlaces)
- `Read` when `Read`: Transition+(readPlaces)
- `Unweighted` when `Unweighted`: Transition+(inPlaces, outPlaces)
- `Weighted` when `Weighted`: Arc, Transition+(inPlaces, outPlaces)
- `Places` when `Places`: no additions
- `Capacity` when `Capacity`: Place+(capacity)
- `Tokens` when `Tokens`: no additions
- `IntTokens` when `IntTokens`: Place+(tokens)
- `ObjectTokens` when `ObjectTokens`: Token, Place+(tokens)
- `Transitions` when `Transitions`: no additions
- `Delay` when `Delay`: Transition+(delay), PetriNet+(time)
