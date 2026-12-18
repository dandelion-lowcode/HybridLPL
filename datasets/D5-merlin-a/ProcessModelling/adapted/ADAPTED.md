# Merlin-A ProcessModelling: hand-adapted notations (corpus phase 2, DATASET D11)

Written by hand on 2026-12-10 in `corpus-adapted/merlin-a/ProcessModelling/` (`notations.hlpl`, 17 `.langium`
grammars, this file) and appended unchanged to the phase-1 family `corpus/merlin-a/ProcessModelling/`
(abstract syntax, feature model, and domain modules from the Merlin-A presence conditions; see
`PROVENANCE.md`). The notation features (`GraphicalCore`, `TextualCore`, `IdentifierNames`,
`QuotedReferences`, constraint `QuotedReferences => TextualCore`) and the design-intention rules I1-I3 are
the same as for the generated families (`corpus-notations/README.md`). The graphical notation is adapted
from the Obeo Flow Sirius designer, the textual notation from the GLSP workflow grammar; neither source
models processes with the family's concepts, so the adaptation works by analogy, and every analogy is
listed below.

## Sources

| Notation | Source | Location | Commit / file | License | Files used |
|---|---|---|---|---|---|
| graphical | Obeo "Flow" Sirius designer sample, in the Graphite repository | https://github.com/epsilonlabs/graphite, `languages/flowDesignerDsl/fr.obeo.dsl.designer.sample.flow.design/description/flow.odesign` (metamodel from the same sample, `flow.ecore`) | `ba4406d0470d1e9a2222c4d2ff1811fb20e95976` (local clone `scratchpad/upstream/graphite/`) | EPL-2.0 (`sources/LICENSE-graphite`) | `sources/flow.odesign`, `sources/flow.ecore` |
| textual | GLSP workflow example grammar of the TU Wien GLSP-Langium theses (Jaeger, Lencses) | https://github.com/glsp-extensions/glsplangium-jaeger-lencses, `examples-al/workflow/server-blended-modeling/src/language-server/workflow.langium` | `daa5da977b3e9e582281b2e378bf2c147a8c4bdf` | MIT (`sources/LICENSE-glsplangium-jaeger-lencses`) | `sources/workflow.langium` |

Only the `Topography` diagram (viewpoint `Exchanges`) of `flow.odesign` and two elements of its `Dependencies
Control` diagram are used. The other representations (the `Temperature` and `Power` layers, the `Simplified
Topography` diagram, the `matrix` cross table, the `table` edition table, the `Performance` viewpoint, and
the property-view extensions) show flow concepts with no counterpart in the family and are not adapted.

## Overview

- Domain modules: 11 (phase 1); configurations: 1920 (domain) x 10 (notation) = 19200.
- Modules: 39 graphical (`gra_`), 17 textual (`txt_`), 1 identifier-names (`ids_`), 9 quoted-references
  (`quo_`), 10 intention modules (`int_`), and 2 top-level intentions.
- Graphical: 9 node mappings, 1 edge mapping, 64 reference edges; 9 node and 1 edge creation tools, 8 edit
  tools, 10 delete tools, 64 connect and 64 disconnect tools.
- Textual: 18 rules in 17 grammars; every rule is attached by inference (one containment can hold each class).
- Activation: graphical modules `GraphicalCore & <domain condition>`, textual `TextualCore & ...`,
  `ids_names` `IdentifierNames`, quoted references `QuotedReferences & ...`, intentions the domain
  condition only. Every module's activation entails the domain modules of the classes and features it uses.

The family's abstract syntax: `ProcessModel` holds `nodes : Node*` and, with `Object`, `edges : FlowEdge*`;
the abstract `Node` (optional key `name`, pulled up in phase 1, DATASET D10) has the concrete subclasses
`Task` (base), `InitialTask`, `FinalTask` (subclasses of `Task`), and the gateways `ParallelSplit`,
`Synchronization`, `SimpleMerge`, `ExclusiveChoice`, `MultiChoice`; flows are either `Node.next : Node*`
(`Simple`) or `FlowEdge` objects with `input`/`output : Node [1]` (`Object`; the alternative group makes
exactly one present); with `Hierarchical`, `Task.subProcess` contains a `ProcessModel`.

## Graphical notation: from `flow.odesign`

| Source element (flow.odesign) | Adapted as (HLPL) | Module, activation |
|---|---|---|
| Diagram description `Topography`, `domainClass="flow::System"` | the diagram of a top-level `ProcessModel` (diagram class: not drawn as a node) | - |
| Sub node mapping `Processor` (domain class `Processor` in `System.elements`, image `cpu.svg`, default label `name`) | `node Task_node for Task in ProcessModel.nodes { shape rounded label .name endpoint }` | `gra_tasks`, `GraphicalCore` |
| Node mapping `Data Source` (domain class `DataSource` in `System.elements`, image `sensor.svg`, label `aql:self.name+' : '+self.volume`) | `node InitialTask_node for InitialTask in ProcessModel.nodes { shape ellipse label .name endpoint }` | `gra_initial`, `GraphicalCore & InitialTasks` |
| (no counterpart; drawn like `Processor`) | `node FinalTask_node for FinalTask ... { shape ellipse ... }` | `gra_final`, `GraphicalCore & FinalTasks` |
| (no counterpart; drawn like `Processor`, whose conditional styles switch to the `chipset*.svg` images for other processor kinds) | `node ParallelSplit_node`, `Synchronization_node`, `SimpleMerge_node`, `ExclusiveChoice_node`, `MultiChoice_node` (`shape rectangle`, `label .name`, `endpoint`) | `gra_parallelSplit`, `gra_synchronization`, `gra_simpleMerge`, `gra_exclusiveChoice`, `gra_multiChoice`, `GraphicalCore & <gateway feature>` |
| Container mapping `System` (composite processors in `System.elements`; `reusedNodeMappings` `Data Source`; style `FlatContainerStyleDescription`, rounded corners, label `aql:self.name`), tool `Sub Topography` (opens a `Topography` diagram on it) | `node ProcessModel_node for ProcessModel in Task.subProcess { shape rounded endpoint }`; its nodes are drawn by the node mappings above, which apply to every `ProcessModel.nodes` (the counterpart of the reused mappings) | `gra_subprocess`, `GraphicalCore & Hierarchical` |
| Edge mappings `Data Source to Processor` and `Processor  to Processor` (domain class `DataFlow`, `sourceFinderExpression="feature:source"`, `targetFinderExpression="feature:target"`, center label `aql:self.load + '/' + self.capacity`) | `edge FlowEdge_edge for FlowEdge in ProcessModel.edges { .input -> .output }` | `gra_flows`, `GraphicalCore & Object` |
| Edge mapping `Dependency` of the `Dependencies Control` diagram (relation-based: no domain class, target finder over references) | `refedge next_<A>_to_<B> for Node.next { <A>_node -> <B>_node }`, one per ordered pair of the 8 node mappings (64) | `gra_next_*` (29 modules), `GraphicalCore & <features of A and B> & Simple` |
| Node creation tools `Processor`, `Data Source` (`CreateInstance` in `elements`, `SetValue name` to a computed default, `SetValue status`, `volume`) | `create <K>_node { .name from input STRING }` for every node mapping | with the mapping |
| Container creation tool `Composite Processor` | `create ProcessModel_node` | `gra_subprocess` |
| Edge creation tool `Flow` (creates a `DataFlow`, `source`/`target` from the edge ends, `capacity = 6`, `load = 6`; `extraTargetMappings` `System`) | `create FlowEdge_edge { .input -> .output }` | `gra_flows` |
| Edge creation tool `Indirect Dependencies` (for `Dependency`) | `connect next_<A>_to_<B>` | with the reference edge |
| Direct-edit tools `Edit Name and Capacity` (Processor, System), `Edit Name and Volume` (Data Source) | `edit <K>_node.name from input STRING` | with the mapping |
| Default Sirius deletion (and the explicit `Component Delete` tool of `Dependencies Control`) | `delete <K>_node`, `delete ProcessModel_node`, `delete FlowEdge_edge`, `disconnect next_<A>_to_<B>` | with the mapping |

## Textual notation: from `workflow.langium`

| Source rule (workflow.langium) | Adapted as (rule, grammar) | Module, activation |
|---|---|---|
| `entry Model: (nodes+=Node \| edges+=Edge \| metaInfos+=MetaInfo)*` | `Model returns ProcessModel: 'Model' ';'` (`txt_model.langium`), attached explicitly at top level: the document of a top-level `ProcessModel` (added by the coordinator after the D1 check: without it, no `ProcessModel` can be written as a top-level object); the node rules are attached (inferred) to `ProcessModel.nodes`, the edge rule to `ProcessModel.edges` | `txt_model`, `TextualCore` |
| `TaskNode: 'TaskNode' name=ID label=STRING? (expanded?='expanded')? duration=NUMBER? taskType=TaskType? ';'` | `Task: 'TaskNode' name=ID ';'` (`txt_tasks.langium`) | `txt_tasks`, `TextualCore & Object` |
| idem, with `Simple` flows | `Task_next: 'TaskNode' name=ID ('->' next+=[Node:ID] (',' next+=[Node:ID])*)? ';'` (`txt_tasks_next.langium`) | `txt_tasks_next`, `TextualCore & Simple` |
| `TaskNode` with a marker at the position of `taskType` | `InitialTask: 'TaskNode' name=ID 'initial' ';'`, `FinalTask: 'TaskNode' name=ID 'final' ';'`, and their `_next` variants | `txt_initial`, `txt_final` (`& Object`), `txt_initial_next`, `txt_final_next` (`& Simple`) |
| `ActivityNode: 'ActivityNode' name=ID (nodeType=NodeType)? ';'` with `NodeType returns string: 'decision' \| 'fork' \| 'join' \| 'merge'` | one rule per gateway class, the node type as a keyword: `ParallelSplit: 'ActivityNode' name=ID 'fork' ';'`, `Synchronization: ... 'join'`, `SimpleMerge: ... 'merge'`, `ExclusiveChoice: ... 'decision'`, `MultiChoice: ... 'multichoice'`, and their `_next` variants | `txt_<gateway>` (`TextualCore & <gateway> & Object`), `txt_<gateway>_next` (`TextualCore & <gateway> & Simple`) |
| `Edge: (source=[Node:ID] '->' (target=[Node:ID])? ';') \| ((source=[Node:ID])? '->' target=[Node:ID] ';') \| WeightedEdge` | `FlowEdge: input=[Node:ID] '->' output=[Node:ID] ';'` (in `txt_tasks.langium`) | `txt_tasks`, `TextualCore & Object` |
| `Category: 'Category' name=ID label=STRING? ('{' children=Model '}')? ';'` | `ProcessModel: 'Category' '{' '}' ';'` (`txt_category.langium`), attached (inferred) to `Task.subProcess`; the sub-process's nodes and edges are written with the rules above, attached to its `nodes` and `edges` | `txt_category`, `TextualCore & Hierarchical` |
| `terminal ID: /[_a-zA-Z@][\w_\-@\/#]*/` | `terminal ID: /[_a-zA-Z][\w_]*/` (see deviations) | every grammar |
| `terminal STRING: /"[^"]*"\|'[^']*'/` | `terminal STRING: /"(\\.\|[^"\\])*"\|'(\\.\|[^'\\])*'/` (see deviations), used by the quoted references | every grammar |
| `hidden terminal WS`, `ML_COMMENT`, `SL_COMMENT` | unchanged | every grammar |
| `[Node:ID]` cross-references | implicit global scopes named by `Node.name` (T4) | - |
| (Q17 lexical features) | `lexical Node.name is ID` | `ids_names`, `IdentifierNames` |
| (Q17 lexical features) | `replace terminal FlowEdge.input with STRING`, `FlowEdge.output`; `replace terminal <K>_next.next with STRING` for the 8 `_next` rules | `quo_flows` (`QuotedReferences & Object`), `quo_<kind>_next` (`QuotedReferences & <feature> & Simple`) |

## Analogies

- **Process model = flow system.** The `Topography` diagram is defined on `System` (the container of all flow
  elements); a top-level `ProcessModel` plays that role (diagram class), and `ProcessModel.nodes` plays
  `System.elements`.
- **Task = Processor.** A processor is a flow element with incoming and outgoing flows, as a task is.
- **Initial task = Data Source.** A data source starts flows (it is a `FlowSource` and not a `FlowTarget`), as
  an initial task starts a process.
- **Final task, gateways: no flow counterpart.** Drawn like `Processor` (one node mapping, a creation tool,
  a direct-edit tool for the name each), as the flow designer gives each kind of flow element held by
  `System.elements` its own mapping and creation tool; distinguished by shape only (see the next section).
- **Sub-process = composite processor.** A `CompositeProcessor` is an element that is itself a `System`
  holding elements, drawn by the `System` container mapping and opened in its own diagram by `Sub
  Topography`; a hierarchical task holds a sub-process `ProcessModel`, drawn as a container node inside the
  task.
- **FlowEdge = DataFlow.** Both are domain-element edges with a source and a target reference
  (`input`/`output` for `source`/`target`).
- **`Node.next` = `Dependency`.** `Simple` flows are references without an edge object; the flow designer's
  relation-based edge (`Dependency`, `Dependencies Control` diagram, created with `Indirect Dependencies`)
  is the closest counterpart.
- **Textual tasks and gateways.** `TaskNode` for `Task`, `InitialTask`, `FinalTask`; `ActivityNode` with its
  node type for the gateways: `fork` = `ParallelSplit`, `join` = `Synchronization`, `merge` =
  `SimpleMerge`, `decision` = `ExclusiveChoice` (the workflow-pattern meaning of each GLSP node type).
- **Textual `Simple` flows.** `Node.next` is a feature of the node, not an object, so it cannot be a separate
  `Edge` statement; it is written in the node's statement after `'->'`, the workflow edge's arrow, with the
  node itself as the source: `TaskNode a -> b, c;`.
- **Sub-process = `Category`.** A workflow `Category` is a node whose braces hold a nested `Model`; the
  family's sub-process is the `ProcessModel` that a hierarchical task contains.

## Simplifications and deviations

- **Images and styles.** The workspace images (`cpu.svg`, `sensor.svg`, the `chipset*`/`cpu_*` images
  chosen by conditional styles), colors, label formats, sizes (`sizeComputationExpression`), the `Liquid`
  container background, edge line styles and arrows, the `Hide lightweight elements` filter, and the
  `VSMElementCustomization`s cannot be expressed. The DSL shape stands for the image, chosen only to keep
  the kinds apart: `rounded` for `Task` (Processor) and the sub-process container (rounded flat container),
  `ellipse` for initial and final tasks, `rectangle` for gateways.
- **Computed labels.** `Data Source` shows `name : volume`, flow edges `load/capacity`; the family has no
  `volume`, `capacity`, or `load`, so node labels are `name` only and edges have no label. The container's
  label `aql:self.name` belongs to the composite processor; in the family the name belongs to the enclosing
  task (drawn by `Task_node`), so `ProcessModel_node` has no label.
- **Names on creation.** The creation tools compute a default name (`'Processor' + count`, `'DataSource' +
  count`), which the DSL cannot express; the adaptation reads the name from input (`.name from input
  STRING`), and the direct-edit tools edit it as a string. The constant settings `status = active`, `volume =
  6`, `capacity = 6`, `load = 6` have no counterpart.
- **Direct edit with masks.** `Edit Name and Volume` (mask `{0} : {1}`) and `Edit Name and Capacity` (a Java
  service) edit two values from one label; adapted as editing `name` only.
- **Edge endpoints.** The flow designer restricts flows by mapping (`Data Source to Processor`, `Processor
  to Processor`: a data source is never a target) because `DataSource` is not a `FlowTarget` in flow's
  metamodel; the DSL edge mapping has no source or target mapping, and the family's `FlowEdge.output` and
  `Node.next` may target any node, initial tasks included, so `FlowEdge_edge` connects any two endpoint
  nodes and reference edges are written for all 64 ordered pairs of node mappings (Sirius lists several
  source and target mappings in one edge mapping; the DSL takes one of each, hence the pairwise expansion).
  The `Flow` tool's precondition `preSourceView <> preTargetView` (no self-flows) cannot be expressed.
- **Containment of flows.** A `DataFlow` is contained in its source (`FlowSource.outgoingFlows`); a
  `FlowEdge` in `ProcessModel.edges`. The edge creation tool creates it in the diagram's process model.
- **Sub-process container.** `extraTargetMappings="System"` of the `Flow` tool is kept as `endpoint` on
  `ProcessModel_node`; it has no effect on the analysis (a `ProcessModel` conforms to no reference type of
  an edge). `Sub Topography` (a separate diagram for the composite) is adapted as nesting, since the DSL has
  no diagram-creation tools.
- **Tools not expressible.** `ChangeSourceAndTargetEdge` (reconnect wizard), `MoveElementsFromProcessorToOther`
  (selection wizard), `OpenPropertiesViewInDialog`, drop tools, and the double-click actions.
- **Workflow features without counterpart.** `label=STRING?`, `expanded?='expanded'`, `duration=NUMBER?`,
  `taskType` (`automated`/`manual`), `WeightedEdge` and `Weight`, `MetaInfo` (`Size`, `Position`), and
  `Category`'s `name` and `label` are dropped (the family has no such features; a sub-process has no name).
- **Partial edges.** The workflow `Edge` allows a missing source or target (GLSP's dangling edges); the family's
  `FlowEdge.input` and `output` are mandatory, so both are required.
- **Datatype rules.** `TaskType`, `NodeType`, and `Weight` are datatype rules (`returns string`), which the
  grammar importer rejects; the node type is written as a keyword of each gateway rule instead, where the
  gateway class carries what the `nodeType` value carried.
- **Invented keywords.** `MultiChoice` (an OR-split) has no workflow node type: the keyword `multichoice` (the
  workflow-pattern name) is added to the node types. `InitialTask` and `FinalTask` have no workflow
  counterpart: the markers `initial` and `final` take the position of `taskType`.
- **Nested `Model` in `Category`.** `children=Model` would be a containment assignment calling the entry rule,
  which the importer and the analyzers do not reach (README, "Nested containment blocks"); the
  `ProcessModel` rule is attached to `Task.subProcess` instead, and the contents are written with the node
  and edge rules attached to `ProcessModel.nodes`/`edges`; the braces of the `Category` rule stay empty.
- **One rule per variant.** A hand-written grammar has one `TaskNode` rule per language variant: the rules
  without `next` are active with `Object`, the `_next` rules with `Simple` (mutually exclusive, since `Flows`
  is an alternative group), instead of the generated base rule plus extension rule (T2).
- **Terminals.** The workflow grammar's `ID` (`/[_a-zA-Z@][\w_\-@\/#]*/`, which also admits `@`, `-`, `/`,
  and `#`) and `STRING` (`/"[^"]*"|'[^']*'/`, no escapes) are outside the analyzers' supported lexical
  fragment (`analysis/supported_fragment.py` recognizes a fixed set of identifier, string, and integer
  patterns). With them, every textual product is `UNSUPPORTED` ("Unrecognized terminal 'ID' assigning
  'name'", "Unrecognized terminal 'STRING' at reference site ..."; measured on the 400-configuration
  sample: 267 UNSUPPORTED, 133 COMPATIBLE, 0 disagreements). The adaptation uses Langium's standard `ID`
  and the recognized string pattern that keeps both quote styles; both are proper subsets of the
  originals, and the analysis distinguishes only identifier and string lexical classes. `NUMBER` is
  unused and dropped.
- **Grouping.** The reference edges are grouped in one module per set of domain modules they need (29 modules,
  `Task` being in the base); quoted references and intentions in one module per domain condition.

## Design intentions

Default rules of `corpus-notations/README.md`:

- **I1 coverage** (every concrete class represented wherever a rule for it is attached, except diagram
  classes): `represent Task` (top level); `represent InitialTask`, `FinalTask`, `ParallelSplit`,
  `Synchronization`, `SimpleMerge`, `ExclusiveChoice`, `MultiChoice` (modules `int_<kind>`, activated by the
  class's feature); `represent ProcessModel` (`int_subprocess`, `Hierarchical`: only there can a
  containment hold it; a top-level `ProcessModel` is the diagram class); `represent FlowEdge`
  (`int_flows`, `Object`).
- **I2 addressability** (every textual cross-reference, `at every site`):
  `address FlowEdge.input, FlowEdge.output at every site` (`int_flows`, `Object`);
  `address Node.next at every site` (`int_next`, `Simple`).
- **I3 initialization** (every class with a creation tool or rule, `by at least one operation`): `initialize Task`
  (top level), `initialize <kind>` for the seven optional node kinds (`int_<kind>`), `initialize ProcessModel`
  (`int_subprocess`), `initialize FlowEdge` (`int_flows`).

## Check (2026-12-10)

`uv run python <scratchpad>/adapted_check.py merlin-a/ProcessModelling --n N` (from `impl/e2e_lpl`): the
family loads and lifts; product-level and symbolic analyses agree on every sampled configuration.

| Sample | COMPATIBLE | UNDETERMINED | INCOMPATIBLE | UNSUPPORTED | Disagreements | Structural findings |
|---|---|---|---|---|---|---|
| 400 (seeded) | 133 | 267 | 0 | 0 | 0 | 0 |
| 2000 (seeded) | 580 | 1420 | 0 | 0 | 0 | 0 |

Findings (on the 400-configuration sample the outcome counts equal those of the generated notation):

- **Graphical-only products are COMPATIBLE.** Every concrete class present has a node or edge mapping with a
  creation tool that sets its mandatory features (`FlowEdge.input`/`output` from the edge ends), so I1 and
  I3 hold; there are no textual cross-references, so I2 is vacuous.
- **Every product with `TextualCore` is UNDETERMINED**, for a domain reason: `Node.name` is the optional
  `[0..1]` key pulled up in phase 1 (DATASET D10; the source's `Task.name` is optional), so naming presence
  is not forced and the addressability of `Node.next` (`Simple`) and `FlowEdge.input`/`output` (`Object`)
  at every site cannot be decided ("naming presence not forced for 'Node.name'").
- **Lexical mismatch, without `IdentifierNames` or `QuotedReferences`.** The reference sites accept `ID`, but
  `Node.name` admits any string (graphical creation and edit tools read a `STRING`), so a name with spaces
  cannot be written in a reference ("site ... accepts 'ID' but 'Node.name' admits 'STRING'"); reported
  together with the naming-presence finding, so the outcome stays UNDETERMINED. `IdentifierNames` or
  `QuotedReferences` remove it.
- No structural (ill-formed) findings, no coverage or initialization failures.
