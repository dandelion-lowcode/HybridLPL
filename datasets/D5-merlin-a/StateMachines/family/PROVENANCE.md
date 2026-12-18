# StateMachines (Merlin-A) — provenance

- **Source:** J. de Lara, E. Guerra. Adaptive Modelling Languages: Abstract Syntax and Model Migration
- **URL:** https://github.com/jdelara/merlin-a (example projects)
- **License:** MIT (per the repository; the license file is not part of the downloaded example archives)
- **Upstream copy:** `corpus/upstream/merlin-a/x_adaptive_state_machines/`
- **Files used:** `AdaptiveStateMachines/model.xml`, `AdaptiveStateMachines/StateMachinePL.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 21 features, 2 cross-tree constraints, 12288 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): EBoolean, EDouble
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### OCL invariants dropped (3)

- StateMachinePL.ecore: OCL invariants of `State` dropped: oneRegion
- StateMachinePL.ecore: presence condition of the OCL invariant of `State` dropped with the invariant (oneRegion: Hierarchical)
- StateMachinePL.ecore: OCL invariants of `AbstractTransition` dropped: noFinalSource, noInitialTarget

## Modules

- `m_Hierarchical` when `Hierarchical`: OrthogonalRegion, State+(nested)
- `m_Condition` when `Condition`: ConditionNode
- `m_ForkJoin` when `ForkJoin`: Fork, Join
- `m_History` when `History`: History
- `m_DeepHistory` when `DeepHistory`: DeepHistory
- `m_Events` when `Events`: EventTransition
- `m_Timed` when `Timed`: TimedTransition, StateMachine+(currentTime)
- `m_c1` when `Immediate | !Trigger`: ImmediateTransition
- `m_Executable` when `Executable`: StateMachine+(current)
- `m_EntryAction` when `EntryAction`: State+(entryAction)
- `m_ExitAction` when `ExitAction`: State+(exitAction)
- `m_DoAction` when `DoAction`: State+(doAction)
- `m_Guard` when `Guard`: AbstractTransition+(guard)
- `m_Actions` when `Actions`: AbstractTransition+(actions)
- `m_c2` when `false`: AbstractTransition+(beenProcessed)
