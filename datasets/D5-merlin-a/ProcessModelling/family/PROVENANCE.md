# ProcessModelling (Merlin-A) — provenance

- **Source:** J. de Lara, E. Guerra. Adaptive Modelling Languages: Abstract Syntax and Model Migration
- **URL:** https://github.com/jdelara/merlin-a (example projects)
- **License:** MIT (per the repository; the license file is not part of the downloaded example archives)
- **Upstream copy:** `corpus/upstream/merlin-a/x_adaptive_process_modelling/`
- **Files used:** `AdaptiveProcessModelling/model.xml`, `AdaptiveProcessModelling/AdaptiveProcessModelling.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 21 features, 0 cross-tree constraints, 1920 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### OCL invariants dropped (3)

- AdaptiveProcessModelling.ecore: OCL invariants of `ProcessModel` dropped: mandatoryFinalTasks, mandatoryInitialTasks
- AdaptiveProcessModelling.ecore: presence condition of the OCL invariant of `ProcessModel` dropped with the invariant (mandatoryFinalTasks: FTMandatory)
- AdaptiveProcessModelling.ecore: presence condition of the OCL invariant of `ProcessModel` dropped with the invariant (mandatoryInitialTasks: ITMandatory)

### Operations dropped (1)

- AdaptiveProcessModelling.ecore: operation `ProcessModel.terminatingTasks()` dropped (OCL body / behaviour)

### Naming attributes pulled up (1)

- `Node.name : EString [0..1]` pulled up from the subclass attribute(s) `Task.name : EString [0..1]`, which are removed and now inherited; `Node` is the target of a non-containment reference and has no name/id-like attribute. Multiplicity: every pulled attribute is optional [0..1] in the source, so the pulled-up attribute stays optional [0..1] (not made mandatory). A key, unique model-wide (base metamodel, Ecore iD). Classes that gain an optional name with the pull-up: `ExclusiveChoice`, `FinalTask`, `InitialTask`, `MultiChoice`, `Node`, `ParallelSplit`, `SimpleMerge`, `Synchronization`.

## Modules

- `m_ParallelSplit` when `ParallelSplit`: ParallelSplit
- `m_Synchronization` when `Synchronization`: Synchronization
- `m_SimpleMerge` when `SimpleMerge`: SimpleMerge
- `m_ExclusiveChoice` when `ExclusiveChoice`: ExclusiveChoice
- `m_MultiChoice` when `MultiChoice`: MultiChoice
- `m_FinalTasks` when `FinalTasks`: FinalTask
- `m_InitialTasks` when `InitialTasks`: InitialTask
- `m_Object` when `Object`: FlowEdge, ProcessModel+(edges)
- `m_Simple` when `Simple`: Node+(next)
- `m_c1` when `false`: Node+(replacement)
- `m_Hierarchical` when `Hierarchical`: Task+(subProcess)
