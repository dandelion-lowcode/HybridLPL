# StateMachines (Capone-pl) — provenance

- **Source:** J. de Lara, E. Guerra, P. Bottoni. Modular language product lines: concept, tool and analysis. Software and Systems Modeling 24:981-1010, 2025, https://doi.org/10.1007/s10270-024-01179-9
- **URL:** example projects of the Capone tool distributed with the paper (zip archives Automata, GPL, Networking, PetriNets, StateMachines; exact download URL not recorded in the local inventory)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/capone-pl/x_StateMachines/StateMachines/`
- **Files used:** `modules/States/Hierarchy/Hierarchy.capone`, `modules/States/Hierarchy/Hierarchy.ecore`, `modules/States/Hierarchy/Parallel/Parallel.capone`, `modules/States/Hierarchy/Parallel/Parallel.ecore`, `modules/States/Hierarchy/Sequential/Sequential.capone`, `modules/States/Hierarchy/Sequential/Sequential.ecore`, `modules/States/StateEvents/StateEvents.capone`, `modules/States/StateEvents/StateEvents.ecore`, `modules/States/States.capone`, `modules/States/States.ecore`, `modules/Transitions/Events/Events.capone`, `modules/Transitions/Events/Events.ecore`, `modules/Transitions/Immediate/Immediate.capone`, `modules/Transitions/Immediate/Immediate.ecore`, `modules/Transitions/Timed/Timed.capone`, `modules/Transitions/Timed/Timed.ecore`, `modules/Transitions/Transitions.capone`, `modules/Transitions/Transitions.ecore`, `modules/Transitions/Triggered/Triggered.capone`, `modules/Transitions/Triggered/Triggered.ecore`, `StateMachines.capone`, `StateMachines.ecore`, `StateMachines.xml`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 12 features, 0 cross-tree constraints, 48 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the root module's metamodel (base.ecore)
- one module per Capone module, activated by the feature of the same name; classes new in a module are imported, features added to classes of the base or of an ancestor module are module extensions
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): EBoolean
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### Naming attributes added (1)

- added `State.name : EString [1..1]`, a key unique model-wide (base metamodel, Ecore iD); `State` is the target of a non-containment reference and has no name/id-like attribute

### Simulator runtime state removed (2)

- StateMachines.ecore: `StateMachine.currents : State [0..*]` removed: active states of a run of the simulator `StateMachines.henshin`, which `StateMachines.capone` binds with the rules step, step_autonomous; a state machine is defined by its states (`isInitial`), transitions, and events, not by its active states
- modules/Transitions/Timed/Timed.ecore: `StateMachine.currentTime : EInt [0..1]` removed: simulation clock (default 0) advanced by the step rules of `modules/Transitions/Timed/Timed.henshin`, which Capone-pl's `modules/Transitions/Timed/Timed.capone` binds; a timed state machine is defined by its transitions' `time`, not by the current time

### Abstract-flag changes not expressible (3)

- module `Events` declares `Transition` as concrete (abstract in its origin); a module cannot change the abstract flag, the origin's flag is kept
- module `Timed` declares `Transition` as concrete (abstract in its origin); a module cannot change the abstract flag, the origin's flag is kept
- module `Immediate` declares `Transition` as concrete (abstract in its origin); a module cannot change the abstract flag, the origin's flag is kept

## Modules

- `States` when `States`: no additions
- `Hierarchy` when `Hierarchy`: CompositeState
- `Parallel` when `Parallel`: OrthogonalRegion, CompositeState+(regions)
- `Sequential` when `Sequential`: CompositeState+(states)
- `StateEvents` when `StateEvents`: State+(event)
- `Transitions` when `Transitions`: no additions
- `Events` when `Events`: Transition+(event)
- `Timed` when `Timed`: Transition+(time)
- `Immediate` when `Immediate`: Transition+(isImmediate)
- `Triggered` when `Triggered`: Transition+(trigger)
