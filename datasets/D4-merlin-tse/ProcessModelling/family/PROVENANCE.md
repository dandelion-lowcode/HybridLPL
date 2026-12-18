# ProcessModelling (MERLIN (TSE)) — provenance

- **Source:** E. Guerra, J. de Lara, M. Chechik, R. Salay. Property Satisfiability Analysis for Product Lines of Modelling Languages. IEEE TSE 48(2):397-416, 2022
- **URL:** http://miso.es/tools/merlin/evaluation_tse (evaluation package of the paper)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/merlin-tse/ProcessModelling/`
- **Files used:** `model.xml`, `ProcessModelling.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 18 features, 0 cross-tree constraints, 960 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### OCL invariants dropped (3)

- ProcessModelling.ecore: OCL invariants of `ProcessModel` dropped: mandatoryFinalTasks, mandatoryInitialTasks
- ProcessModelling.ecore: presence condition of the OCL invariant of `ProcessModel` dropped with the invariant (mandatoryFinalTasks: FTMandatory)
- ProcessModelling.ecore: presence condition of the OCL invariant of `ProcessModel` dropped with the invariant (mandatoryInitialTasks: ITMandatory)

### Operations dropped (1)

- ProcessModelling.ecore: operation `ProcessModel.terminatingTasks()` dropped (OCL body / behaviour)

### Naming attributes pulled up (1)

- `Node.name : EString [0..1]` pulled up from the subclass attribute(s) `Task.name : EString [0..1]`, which are removed and now inherited; `Node` is the target of a non-containment reference and has no name/id-like attribute. Multiplicity: every pulled attribute is optional [0..1] in the source, so the pulled-up attribute stays optional [0..1] (not made mandatory). A key, unique model-wide (base metamodel, Ecore iD). Classes that gain an optional name with the pull-up: `ExclusiveChoice`, `FinalTask`, `InitialTask`, `MultiChoice`, `Node`, `ParallelSplit`, `SimpleMerge`, `Synchronization`.

### Inheritance modifiers kept at the source default (1)

- ProcessModelling.ecore: conditional inheritance modifier on class `Task` (extends=ProcessModel, condition=Hierarchical) not expressible; the supertypes as declared in the source file (the source default) are kept

## Modules

- `m_ParallelSplit` when `ParallelSplit`: ParallelSplit
- `m_Synchronization` when `Synchronization`: Synchronization
- `m_SimpleMerge` when `SimpleMerge`: SimpleMerge
- `m_ExclusiveChoice` when `ExclusiveChoice`: ExclusiveChoice
- `m_MultiChoice` when `MultiChoice`: MultiChoice
- `m_FinalTasks` when `FinalTasks`: FinalTask
- `m_InitialTasks` when `InitialTasks`: InitialTask
