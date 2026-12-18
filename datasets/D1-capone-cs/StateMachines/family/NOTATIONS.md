# Capone-CS StateMachines: hand-adapted notations (corpus phase 2, DATASET D11)

Written by hand on 2026-12-10 in `corpus-adapted/capone-cs/StateMachines/` (`notations.hlpl`, nine `txt_*.langium`
grammars, this file) and appended unchanged to the phase-1 family of `corpus/capone-cs/StateMachines/`
(`family.hlpl`, `base.ecore`, `ext_*.ecore`, `PROVENANCE.md`); `family.uvl` gets the global notation features
(N1 of `corpus-notations/README.md`). The graphical notation adapts the published Capone-CS diagrams; the
textual notation adapts the Langium statemachine example. The design intentions follow the default rules
I1-I3, as for every family.

- Domain modules: 10; configurations: 48 (domain) x 10 (notation) = 480.
- Modules: 10 graphical, 12 textual, 1 identifier-names, 5 quoted-references, 2 intention modules (+ 6 top-level intentions).
- Graphical: 6 node mappings (`CompositeStateContainer` declared in two mutually exclusive modules), 1 edge mapping, 3 extension node mappings, 4 extension edge mappings, 0 reference edges.
- Textual: 5 rules, 6 extension rules.

## Sources

| Notation | Source | Version | License | Files |
|---|---|---|---|---|
| Graphical | Capone-CS (A. Garmendía, E. Guerra, J. de Lara, MODELS 2024), https://github.com/antoniogarmendia/capone-graphical-pl, folder `capone-examples/StateMachines.pl.visualization/` | commit `fffd6989f070343d668c825b4f0655c66b163507` (clone in `scratchpad/upstream/capone-graphical-pl`) | EPL-2.0 (`sources/LICENSE-capone-graphical-pl`) | `StateMachines.odesign`; `modules/States/StateEvents/StateEvents.odesign`; `modules/States/Hierarchy/Parallel/Parallel.odesign`; `modules/States/Hierarchy/Sequential/Sequential.odesign`; `modules/Transitions/{Events,Timed,Immediate,Triggered}/*.odesign` (copied to `sources/odesign/`; the `Hierarchy`, `States`, and `Transitions` modules have no diagram) |
| Graphical (merge semantics) | same repository, `capone-examples/StateMachines.pl.visualization/products/product000NN/StateMachines.odesign` | same commit | EPL-2.0 | the 48 merged product diagrams Capone derived from the modules (read, not copied): they fix how module diagrams combine (see "Module merge") |
| Textual | Langium statemachine example, https://github.com/eclipse-langium/langium/blob/dc0cf2be7698ee6ad3e5c6f80c74886c212687ac/examples/statemachine/src/language-server/statemachine.langium | commit `dc0cf2be7698ee6ad3e5c6f80c74886c212687ac` | MIT (`sources/LICENSE-langium`) | `sources/statemachine.langium` |

## Module merge (published products)

Capone derives a product diagram by overlaying the module diagrams on the base diagram, element by name.
The 48 published products show the outcome, which the adaptation follows:

- the transition edge has one center label: `self.event` when `Events` is selected, otherwise `'tm(' + time + ')'` when `Timed` is, otherwise `'[' + trigger + ']'` when `Triggered` is (otherwise the base `'T<index>'`, or no label in `Hierarchy` products, whose module edge styles have no label expression). The extension edge mappings that label `time` and `trigger` are therefore active only when the overriding modules are not (`GraphicalCore & Timed & !Events`, `GraphicalCore & Triggered & !Events & !Timed`).
- `Immediate`'s conditional style (dotted green line when `isImmediate`) is kept in every product with `Immediate`.
- `StateEvents` replaces the `StateNode` label (`'State <index>'`) by `self.event`; the conditional styles for `isInitial` and `isFinal` remain.
- `Parallel` and `Sequential` add the precondition `oclIsTypeOf(State)` to `StateNode` and add `CompositeStateContainer` as source and target mapping of the transition edge; the `StateCreation` tool keeps the base operation (the modules restate it with an empty operation, which the merge ignores), and `TransitionCreation` gets the modules' operation (a switch that stores the transition in the state machine).

## Graphical notation (Capone-CS Sirius diagrams)

Shapes: Sirius `dot` (bundled image) is `ellipse`; flat containers with rounded corners are `rounded`.

| Published element | Adapted as | Module (activation) |
|---|---|---|
| Diagram `StateMachinesDiagram` of `StateMachine` | `StateMachine` is the diagram class: no mapping (top-level object; README "Top-level classes") | - |
| `nodeMappings StateNode` (State, `feature:states`, dot; label `'State <index>'`; conditional styles: images `initial_state.png` when `isInitial`, `final_state.png` when `isFinal`) | `node StateNode for State in StateMachine.states { shape ellipse label .name label .isInitial label .isFinal endpoint }` | `gra_Base` (`GraphicalCore`) |
| tool `StateCreation` (CreateInstance `State` in `states`) | `create StateNode { .name from input STRING }` | `gra_Base` |
| `edgeMappings TransitionElementEdge` (element-based, `domainClass Transition`, `feature:transitions`, source finder `self.from`, target finder `self.to`, source and target mapping `StateNode`; label `'T<index>'`) | `edge TransitionElementEdge for Transition in StateMachine.transitions { .from -> .to }` (endpoints: the `endpoint` node mappings) | `gra_Base` |
| tool `TransitionCreation` (CreateInstance `Transition` in the state machine's `transitions`; `from := source`, `to := target`) | `create TransitionElementEdge { .from -> .to }` | `gra_Base` |
| Parallel: `containerMappings CompositeStateContainer` (CompositeState, `feature:states` of the diagram, rounded flat container; label `'Composite State <index>'`), source and target of `TransitionElementEdge` | `node CompositeStateContainer for CompositeState in StateMachine.states { shape rounded label .name endpoint }` | `gra_Parallel` (`GraphicalCore & Parallel`) |
| Parallel: tool `CompositeStateContainer` (CreateInstance `CompositeState` in `states`) | `create CompositeStateContainer { .name from input STRING }` | `gra_Parallel` |
| Parallel: `subContainerMappings OrthogonalRegionContainer` (OrthogonalRegion, `feature:regions`; label `'Region <index>'`) | `node OrthogonalRegionContainer for OrthogonalRegion in CompositeState.regions { shape rounded }` | `gra_Parallel` |
| Parallel: tool `OrthogonalRegionCreation` (CreateInstance `OrthogonalRegion` in `regions`) | `create OrthogonalRegionContainer` | `gra_Parallel` |
| Parallel: `OrthogonalRegionContainer reusedNodeMappings StateNode` (states of a region; `StateCreation` creates them in the region's `states`) | `node StateNode_in_OrthogonalRegion for State in OrthogonalRegion.states { ... as StateNode ... }` and `create StateNode_in_OrthogonalRegion { .name from input STRING }` | `gra_Parallel` |
| Sequential: `containerMappings CompositeStateContainer` (as in Parallel; label `'Composite State ' + eContainer().nodes->indexOf(self)`) and its creation tool | `node CompositeStateContainer ...` and `create CompositeStateContainer { .name from input STRING }` (same name as in `gra_Parallel`: the modules are mutually exclusive) | `gra_Sequential` (`GraphicalCore & Sequential`) |
| Sequential: `CompositeStateContainer reusedNodeMappings StateNode` (substates; `StateCreation` creates them in the composite state's `states`) | `node StateNode_in_CompositeState for State in CompositeState.states { ... as StateNode ... }` and `create StateNode_in_CompositeState { .name from input STRING }` | `gra_Sequential` |
| Parallel, Sequential: tool `TransitionCreation` (switch on the source's container; the transition goes to the state machine) | covered by `create TransitionElementEdge` (the transition is stored in `StateMachine.transitions` in both) | `gra_Base` |
| StateEvents: `StateNode` label `self.event` | extension node mappings labelling `event`: `StateNode_StateEvents` (in `StateMachine.states`), `StateNode_in_OrthogonalRegion_StateEvents`, `StateNode_in_CompositeState_StateEvents` (the reused `StateNode` in the region and composite containers) | `gra_StateEvents` (`GraphicalCore & StateEvents`), `gra_Parallel_StateEvents` (`... & Parallel & StateEvents`), `gra_Sequential_StateEvents` (`... & Sequential & StateEvents`) |
| Events: `TransitionElementEdge` center label `self.event` (gray) | extension edge mapping `TransitionElementEdge_Events { label .event }` | `gra_Events` (`GraphicalCore & Events`) |
| Timed: center label `'tm(' + self.time + ')'` | `TransitionElementEdge_Timed { label .time }` | `gra_Timed` (`GraphicalCore & Timed & !Events`) |
| Immediate: conditional style (dotted green line) when `self.isImmediate` | `TransitionElementEdge_Immediate { label .isImmediate }` | `gra_Immediate` (`GraphicalCore & Immediate`) |
| Triggered: center label `'[' + self.trigger + ']'` | `TransitionElementEdge_Triggered { label .trigger }` | `gra_Triggered` (`GraphicalCore & Triggered & !Events & !Timed`) |

Every node and edge mapping has a `delete` tool; names have an `edit` tool (see the deviations).

## Textual notation (Langium statemachine example)

The Langium grammar: `Statemachine: 'statemachine' name=ID ('events' events+=Event+)? ('commands' commands+=Command+)? 'initialState' init=[State] states+=State*`; `State: 'state' name=ID ('actions' '{' actions+=[Command]+ '}')? transitions+=Transition* 'end'`; `Transition: event=[Event] '=>' state=[State]`; `Event: name=ID`; `Command: name=ID`; terminals `ID`, hidden `WS`, `ML_COMMENT`, `SL_COMMENT`.

| Langium element | Adapted as (grammar) | Module (activation) |
|---|---|---|
| `Statemachine` entry rule (`'statemachine' name=ID ...`) | `Statemachine returns StateMachine: 'statemachine';` (`txt_Base.langium`), attached at top level (inferred); its states and transitions are attached blocks | `txt_Base` (`TextualCore`) |
| `State: 'state' name=ID ... 'end'`; `'initialState' init=[State]` | `State returns State: 'state' name=ID ('initial' isInitial=BOOLEAN)? ('final' isFinal=BOOLEAN)? 'end';` attached to `StateMachine.states` | `txt_Base` |
| `Transition: event=[Event] '=>' state=[State]` (nested in its source state) | `Transition returns Transition: 'transition' from=[State:ID] '=>' to=[State:ID];` attached to `StateMachine.transitions` (inferred) | `txt_Base` |
| (no counterpart: composite states) | `CompositeState returns CompositeState: 'composite' 'state' name=ID ('initial' isInitial=BOOLEAN)? ('final' isFinal=BOOLEAN)? 'end';` attached to `StateMachine.states` | `txt_Hierarchy` (`TextualCore & Hierarchy`) |
| (no counterpart: regions) | `Region returns OrthogonalRegion: 'region' 'end';` attached to `CompositeState.regions` (inferred); `State` and `CompositeState` attached to `OrthogonalRegion.states` | `txt_Parallel` (`TextualCore & Parallel`) |
| (no counterpart: substates) | `State` and `CompositeState` attached to `CompositeState.states` | `txt_Sequential` (`TextualCore & Sequential`) |
| state events (no counterpart; Langium events are names, `ID`) | extension rules `State_StateEvents` (`... 'event' event=ID 'end'`, `txt_StateEvents.langium`) and `CompositeState_StateEvents` (`txt_Hierarchy_StateEvents.langium`), attached to each containment that can hold them | `txt_StateEvents` (`TextualCore & StateEvents`), `txt_Hierarchy_StateEvents` (`... & Hierarchy & StateEvents`), `txt_Sequential_StateEvents`, `txt_Parallel_StateEvents` |
| `event=[Event] '=>' state=[State]` | extension rule `Transition_Events: 'transition' from=[State:ID] event=ID '=>' to=[State:ID];` | `txt_Events` (`TextualCore & Events`) |
| (no counterpart: time; written as the published edge label) | `Transition_Timed: 'transition' from=[State:ID] '=>' to=[State:ID] 'tm' '(' time=INT ')';` | `txt_Timed` (`TextualCore & Timed`) |
| (no counterpart: immediate flag) | `Transition_Immediate: 'transition' from=[State:ID] '=>' to=[State:ID] 'immediate' isImmediate=BOOLEAN;` | `txt_Immediate` (`TextualCore & Immediate`) |
| (no counterpart: trigger; written as the published edge label) | `Transition_Triggered: 'transition' from=[State:ID] '=>' to=[State:ID] '[' trigger=STRING ']';` | `txt_Triggered` (`TextualCore & Triggered`) |
| terminals `ID`, `WS`, `ML_COMMENT`, `SL_COMMENT` | the same, plus `STRING`, `INT`, `BOOLEAN` | every grammar |
| cross-references `[State]` (default `ID`) | `[State:ID]`, scoped globally by `State.name` (implicit scope) | - |

## Lexical notation modules (rules L1, L2)

- `ids_Base` (`IdentifierNames`): `lexical State.name is ID`.
- `quo_Base` (`QuotedReferences`), `quo_Events`, `quo_Timed`, `quo_Immediate`, `quo_Triggered` (`QuotedReferences & <module>`): `replace terminal <rule>.from with STRING` and `<rule>.to` for each transition rule.

## Design intentions (rules I1-I3)

- I1 coverage: `represent State`, `represent Transition` (top level); `represent CompositeState` (`int_Hierarchy`, `Hierarchy`); `represent OrthogonalRegion` (`int_Parallel`, `Parallel`). `StateMachine` is a diagram class (no intention).
- I2 addressability: `address Transition.from, Transition.to at every site` (top level).
- I3 initialization: `initialize State by at least one operation`, `initialize Transition by at least one operation` (top level); `initialize CompositeState by at least one operation` (`int_Hierarchy`); `initialize OrthogonalRegion by at least one operation` (`int_Parallel`).

## Simplifications and deviations

Graphical:

- **Computed labels.** The index labels `'State <index>'`, `'T<index>'`, `'Composite State <index>'`, `'Region <index>'` use no attribute and have no counterpart; `'tm(' + time + ')'` and `'[' + trigger + ']'` become labels of `time` and `trigger`. The Sequential container label refers to a nonexistent feature `nodes` (an AQL error in the source); adapted like the Parallel one.
- **Added names become editable labels (disclosed).** The port added the key `State.name` (PROVENANCE "Naming attributes added"); state and composite-state mappings label it, have an `edit ... from input STRING` tool, and their creation tools take it from input. The published creation tools initialize nothing (the source has no name); without the input, every graphical-only product would fail initialization only because of the added key.
- **Conditional styles of Boolean attributes become labels.** The images for `isInitial` / `isFinal` and the dotted green line for `isImmediate` show the attribute's value; the DSL has no conditional styles, so these attributes are labels. The published `CompositeStateContainer` has no such styles, so it labels only `name`.
- **Edit and delete tools.** The published diagrams define no direct-edit tools: only the added names are editable (the Sirius Properties view, which edits any attribute, is not modelled). Sirius deletes any diagram element by default: every node and edge mapping has a `delete` tool.
- **Reused node mappings.** A Sirius mapping reused in containers (`StateNode` in `OrthogonalRegionContainer` and in the Sequential `CompositeStateContainer`) is one DSL node mapping per containment (`StateNode_in_OrthogonalRegion`, `StateNode_in_CompositeState`), with the same labels and creation tool.
- **Label overlays.** The DSL cannot change another module's mapping: each module's label is an extension mapping of the same class and containment (G6), active exactly when the published product shows that label (see "Module merge").
- **Precondition `oclIsTypeOf(State)`.** Expressed by class: a mapping for `State` does not represent its subclass `CompositeState`, which has its own mapping.
- **Not drawn (as published).** Composite states inside a region (`OrthogonalRegion.states`) or inside a composite state (`CompositeState.states`): the reused `StateNode` excludes them and the containers do not reuse themselves, so they have no mapping and no creation tool. Styles, colours, sizes, icons, `childrenPresentation="VerticalStack"`, and the layer structure are not represented.

Textual:

- **No names for the state machine, no events or commands.** The family's `StateMachine` has no name; Langium's `events`/`commands` declarations, `Event`, `Command`, and state `actions` have no counterpart in the abstract syntax and are dropped. `'initialState' init=[State]` becomes the state flag `('initial' isInitial=BOOLEAN)?`, with a matching `('final' isFinal=BOOLEAN)?`.
- **Transitions are not nested in states.** In the family, transitions belong to the state machine and store their source, so the rule names it: `'transition' from=[State:ID] '=>' to=[State:ID]` (the keyword `transition` is added; `'=>'` is Langium's). Langium's transition event (`event=[Event]`, an `ID`) is the string attribute `event=ID`.
- **Attached blocks instead of nested rule calls** (README "Nested containment blocks"): Langium's `states+=State*` is replaced by attachments of the `State` rule (and the composite and region rules) to each containment that can hold them.
- **Features without a Langium counterpart** are written as the published edge label when there is one (`'tm' '(' time=INT ')'`, `'[' trigger=STRING ']'`), otherwise as a keyword clause (`'event' event=ID`, `'immediate' isImmediate=BOOLEAN`), following Langium's keyword-led `'state' ... 'end'` blocks for composite states and regions (`'composite' 'state'`, `'region'`).
- **Extension rules** (README T2): a production cannot be extended by another module, so each module that adds a feature to `State` or `Transition` has a complete rule with it, the feature mandatory (the base rule writes elements without it). A product with several transition modules has several transition rules (e.g., with `Events` and `Timed`, a transition has an event or a time, not both); the rules share their leading keyword (`'transition'`, `'state'`), as alternatives of one language would.
- **Booleans** use the terminal `BOOLEAN` (`isInitial=BOOLEAN`), not Langium's `?=` (the importer rejects keyword assignments).

## Findings (`adapted_check.py capone-cs/StateMachines`, 480 configurations, exhaustive, 2026-12-10)

Outcomes: 336 COMPATIBLE, 80 INCOMPATIBLE, 64 UNDETERMINED; the product-level and symbolic analyses agree on every configuration; no structural or unsupported findings.

- **Addressability (32 INCOMPATIBLE, 64 UNDETERMINED).** In textual products without `IdentifierNames` and `QuotedReferences`, the `[State:ID]` references cannot address every `State.name` (an `EString`): 2 notation configurations per domain configuration. In the 32 domain configurations with `Hierarchy`, the inheritance `CompositeState -> State` is outside the exact fragment, so the same failure is UNDETERMINED.
- **Coverage from the published label overlay (48 INCOMPATIBLE).** In graphical-only products, `Transition.trigger` is not shown when `Events` or `Timed` is also selected (36 configurations), and `Transition.time` is not shown when `Events` is (24; 48 distinct): the published product diagrams keep one center label (see "Module merge"). This follows from the published notation.
