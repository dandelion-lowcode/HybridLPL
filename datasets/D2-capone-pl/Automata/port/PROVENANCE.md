# Automata (Capone-pl) — provenance

- **Source:** J. de Lara, E. Guerra, P. Bottoni. Modular language product lines: concept, tool and analysis. Software and Systems Modeling 24:981-1010, 2025, https://doi.org/10.1007/s10270-024-01179-9
- **URL:** example projects of the Capone tool distributed with the paper (zip archives Automata, GPL, Networking, PetriNets, StateMachines; exact download URL not recorded in the local inventory)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/capone-pl/x_Automata/AutomataLPL/`
- **Files used:** `Automata.capone`, `Automata.ecore`, `Automata.xml`, `modules/Connected/Connected.capone`, `modules/Connected/Connected.ecore`, `modules/Memory/Memory.capone`, `modules/Memory/Memory.ecore`, `modules/Memory/Stack/Stack.capone`, `modules/Memory/Stack/Stack.ecore`, `modules/Memory/States/Final/Final.capone`, `modules/Memory/States/Final/Final.ecore`, `modules/Memory/States/Final/NoOutgoingTrans/NoOutgoingTrans.capone`, `modules/Memory/States/Final/NoOutgoingTrans/NoOutgoingTrans.ecore`, `modules/Memory/States/Hierarchical/Hierarchical.capone`, `modules/Memory/States/Hierarchical/Hierarchical.ecore`, `modules/Memory/States/Initial/Initial.capone`, `modules/Memory/States/Initial/Initial.ecore`, `modules/Memory/States/Initial/NoIncomingTrans/NoIncomingTrans.capone`, `modules/Memory/States/Initial/NoIncomingTrans/NoIncomingTrans.ecore`, `modules/Memory/States/States.capone`, `modules/Memory/States/States.ecore`, `modules/Transitions/Input/Deterministic/Deterministic.capone`, `modules/Transitions/Input/Deterministic/Deterministic.ecore`, `modules/Transitions/Input/Input.capone`, `modules/Transitions/Input/Input.ecore`, `modules/Transitions/Lambda/Lambda.capone`, `modules/Transitions/Lambda/Lambda.ecore`, `modules/Transitions/Output/Output.capone`, `modules/Transitions/Output/Output.ecore`, `modules/Transitions/Probability/Probability.capone`, `modules/Transitions/Probability/Probability.ecore`, `modules/Transitions/Transitions.capone`, `modules/Transitions/Transitions.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 16 features, 1 cross-tree constraints, 1440 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the root module's metamodel (base.ecore)
- one module per Capone module, activated by the feature of the same name; classes new in a module are imported, features added to classes of the base or of an ancestor module are module extensions
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): AcceptanceKind (enum), EBooleanObject, EDouble
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### OCL invariants dropped (6)

- Automata.ecore: OCL invariants of `Alphabet` dropped: different
- modules/Connected/Connected.ecore: OCL invariants of `Automaton` dropped: connected
- modules/Memory/States/Final/NoOutgoingTrans/NoOutgoingTrans.ecore: OCL invariants of `State` dropped: noOutgoing
- modules/Memory/States/Initial/NoIncomingTrans/NoIncomingTrans.ecore: OCL invariants of `State` dropped: noIncoming
- modules/Transitions/Input/Deterministic/Deterministic.ecore: OCL invariants of `State` dropped: deterministic
- modules/Transitions/Probability/Probability.ecore: OCL invariants of `Transition` dropped: correctProbability

### Operations dropped (3)

- Automata.ecore: operation `State.adjacent()` dropped (OCL body / behaviour)
- Automata.ecore: operation `State.inTrans()` dropped (OCL body / behaviour)
- Automata.ecore: operation `State.outTrans()` dropped (OCL body / behaviour)

### Naming attributes added (3)

- added `Transition.name : EString [1..1]`, a key unique model-wide (base metamodel, Ecore iD); `Transition` is the target of a non-containment reference and has no name/id-like attribute
- added `InputElement.name : EString [1..1]`, a key unique model-wide (module `Input`, Ecore iD in `ext_Input.ecore`); `InputElement` is the target of a non-containment reference and has no name/id-like attribute
- added `OutputElement.name : EString [1..1]`, a key unique model-wide (module `Output`, Ecore iD in `ext_Output.ecore`); `OutputElement` is the target of a non-containment reference and has no name/id-like attribute

### Simulator runtime state removed (4)

- Automata.ecore: `Automaton.current : State [0..1]` removed: current state of a run of the simulator `Automata_sim.henshin`, which `Automata.capone` binds with the rules init, move, accept, reject; an automaton is defined by its states and transitions, not by its current state
- modules/Memory/Stack/Stack.ecore: `Automaton.stack : Stack [1..1]` removed: run-time stack of a pushdown automaton, manipulated by stack_move and stack_accept of `modules/Memory/Stack/Stack.henshin` (bound in `Stack.capone`); the stack alphabet, initial stack symbol, and the transitions' stack operations, which define the automaton, are kept
- modules/Memory/Stack/Stack.ecore: class `Stack` (first : StackElement [0..1], last : StackElement [0..1]) removed: the stack contents (`first`/`last` of a linked list of `StackElement`) of a run of `modules/Memory/Stack/Stack.henshin` (bound in `Stack.capone`)
- modules/Memory/Stack/Stack.ecore: class `StackElement` (symbol : Symbol [1..1], next : StackElement [0..1]) removed: a cell of the run-time stack (`symbol`, `next`) of `modules/Memory/Stack/Stack.henshin` (bound in `Stack.capone`)

## Modules

- `Connected` when `Connected`: no additions
- `Memory` when `Memory`: no additions
- `Stack` when `Stack`: Automaton+(stackAlphabet, initialStackSymbol), Transition+(stackCheck, stackPush1, stackPush2)
- `States` when `States`: no additions
- `Final` when `Final`: State+(isFinal)
- `NoOutgoingTrans` when `NoOutgoingTrans`: no additions
- `Hierarchical` when `Hierarchical`: HierarchicalState
- `Initial` when `Initial`: State+(isInitial)
- `NoIncomingTrans` when `NoIncomingTrans`: no additions
- `Transitions` when `Transitions`: no additions
- `Input` when `Input`: InputElement, Automaton+(inputAlphabet, input), Transition+(input)
- `Deterministic` when `Deterministic`: no additions
- `Lambda` when `Lambda`: LambdaTransition
- `Output` when `Output`: OutputElement, Automaton+(outputAlphabet, output), Transition+(output)
- `Probability` when `Probability`: Transition+(probability)
