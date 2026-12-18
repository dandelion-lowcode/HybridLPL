# PetriNets (Capone-pl) — provenance

- **Source:** J. de Lara, E. Guerra, P. Bottoni. Modular language product lines: concept, tool and analysis. Software and Systems Modeling 24:981-1010, 2025, https://doi.org/10.1007/s10270-024-01179-9
- **URL:** example projects of the Capone tool distributed with the paper (zip archives Automata, GPL, Networking, PetriNets, StateMachines; exact download URL not recorded in the local inventory)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/capone-pl/x_PetriNets/PetriNets/`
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

### Operations dropped (6)

- PetriNets.ecore: operation `Place.tokens()` dropped (OCL body / behaviour)
- PetriNets.ecore: operation `Transition.weightFrom()` dropped (OCL body / behaviour)
- PetriNets.ecore: operation `Transition.weightTo()` dropped (OCL body / behaviour)
- modules/Tokens/Tokens.ecore: operation `Place.tokens()` dropped (OCL body / behaviour)
- modules/Tokens/IntTokens/IntTokens.ecore: operation `Place.tokens()` dropped (OCL body / behaviour)
- modules/Tokens/ObjectTokens/ObjectTokens.ecore: operation `Place.tokens()` dropped (OCL body / behaviour)

### Naming attributes added (2)

- added `Place.name : EString [1..1]`, a key unique model-wide (base metamodel, Ecore iD); `Place` is the target of a non-containment reference and has no name/id-like attribute
- added `Arc.name : EString [1..1]`, a key unique model-wide (module `Weighted`, Ecore iD in `ext_Weighted.ecore`); `Arc` is the target of a non-containment reference and has no name/id-like attribute

### Simulator runtime state removed (8)

- PetriNets.ecore: `PetriNet.enabled : Transition [0..1]` removed: a firing marker of the simulator `PetriNetSim.henshin`, which `PetriNets.capone` binds with the rules enable, firing_start, marking_remove, removing_start, removing, erase_remove_markers, removing_ends, marking_add, adding_start, adding, erase_add_markers, firing_ends (the reference is named after a firing phase and points to the transition being fired; the Arcs and Tokens modules extend these rules)
- PetriNets.ecore: `PetriNet.marking_remove : Transition [0..1]` removed: a firing marker of the simulator `PetriNetSim.henshin`, which `PetriNets.capone` binds with the rules enable, firing_start, marking_remove, removing_start, removing, erase_remove_markers, removing_ends, marking_add, adding_start, adding, erase_add_markers, firing_ends (the reference is named after a firing phase and points to the transition being fired; the Arcs and Tokens modules extend these rules)
- PetriNets.ecore: `PetriNet.removing : Transition [0..1]` removed: a firing marker of the simulator `PetriNetSim.henshin`, which `PetriNets.capone` binds with the rules enable, firing_start, marking_remove, removing_start, removing, erase_remove_markers, removing_ends, marking_add, adding_start, adding, erase_add_markers, firing_ends (the reference is named after a firing phase and points to the transition being fired; the Arcs and Tokens modules extend these rules)
- PetriNets.ecore: `PetriNet.marking_add : Transition [0..1]` removed: a firing marker of the simulator `PetriNetSim.henshin`, which `PetriNets.capone` binds with the rules enable, firing_start, marking_remove, removing_start, removing, erase_remove_markers, removing_ends, marking_add, adding_start, adding, erase_add_markers, firing_ends (the reference is named after a firing phase and points to the transition being fired; the Arcs and Tokens modules extend these rules)
- PetriNets.ecore: `PetriNet.adding : Transition [0..1]` removed: a firing marker of the simulator `PetriNetSim.henshin`, which `PetriNets.capone` binds with the rules enable, firing_start, marking_remove, removing_start, removing, erase_remove_markers, removing_ends, marking_add, adding_start, adding, erase_add_markers, firing_ends (the reference is named after a firing phase and points to the transition being fired; the Arcs and Tokens modules extend these rules)
- PetriNets.ecore: `PetriNet.marked_to_remove : TokenChanger [0..1]` removed: records, during a firing of `PetriNetSim.henshin` (bound in `PetriNets.capone`), how many tokens to remove from or add to which place (`marked_to_remove`/`marked_to_add`; reset by erase_remove_markers/erase_add_markers)
- PetriNets.ecore: `PetriNet.marked_to_add : TokenChanger [0..1]` removed: records, during a firing of `PetriNetSim.henshin` (bound in `PetriNets.capone`), how many tokens to remove from or add to which place (`marked_to_remove`/`marked_to_add`; reset by erase_remove_markers/erase_add_markers)
- PetriNets.ecore: class `TokenChanger` (number : EInt [0..1], target : Place [0..1]) removed: records, during a firing of `PetriNetSim.henshin` (bound in `PetriNets.capone`), how many tokens to remove from or add to which place (`marked_to_remove`/`marked_to_add`; reset by erase_remove_markers/erase_add_markers)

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
