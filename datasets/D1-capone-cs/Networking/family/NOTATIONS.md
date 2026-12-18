# Capone-CS Networking: hand-adapted notations (corpus phase 2, DATASET D11)

Written by hand on 2026-12-10 in `corpus-adapted/capone-cs/Networking/` (`notations.hlpl`, eight `txt_*.langium`
grammars, this file) and appended unchanged to the phase-1 family of `corpus/capone-cs/Networking/`
(`family.hlpl`, `base.ecore`, `ext_*.ecore`, `PROVENANCE.md`); `family.uvl` gets the global notation features
(N1 of `corpus-notations/README.md`). The graphical notation adapts the published Capone-CS diagrams. The family
has no public textual notation: the textual notation is ours ("Networking and Factories (T ours)",
`scratchpad/FIX_LEAN2_decisions.md`), written in the style of the Capone-CS StateMachines adaptation of the
Langium statemachine example. The design intentions follow the default rules I1-I3, as for every family.

- Domain modules: 7; configurations: 32 (domain) x 10 (notation) = 320.
- Modules: 7 graphical, 8 textual, 1 identifier-names, 7 quoted-references, 2 intention modules (+ 7 top-level intentions).
- Graphical: 2 node mappings, 1 edge mapping, 2 extension node mappings, 2 extension edge mappings, 4 reference edges.
- Textual: 4 rules, 6 extension rules.

## Sources

| Notation | Source | Version | License | Files |
|---|---|---|---|---|
| Graphical | Capone-CS (A. Garmendía, E. Guerra, J. de Lara, MODELS 2024), https://github.com/antoniogarmendia/capone-graphical-pl, folder `capone-examples/networking.visualization/` | commit `fffd6989f070343d668c825b4f0655c66b163507` (clone in `scratchpad/upstream/capone-graphical-pl`) | EPL-2.0 (`sources/LICENSE-capone-graphical-pl`) | `Networking.odesign`; `modules/{Ack,CommFailures,NodeFailures,RichLink,SimpleLink,Speed,TimeStamped}/*.odesign` (copied to `sources/odesign/`) |
| Graphical (merge semantics) | same repository, `capone-examples/networking.visualization/products/product000NN/*.odesign` | same commit | EPL-2.0 | the 32 merged product diagrams Capone derived from the modules (read, not copied): they fix how module diagrams combine (see "Module merge") |
| Textual | ours (no public textual notation), modelled on `corpus-adapted/capone-cs/StateMachines/` (Langium statemachine example, MIT) | - | - | - |

## Module merge (published products)

Capone derives a product diagram by overlaying the module diagrams on the base diagram, element by name.
The 32 published products show the outcome, which the adaptation follows:

- the `RichLink` edge has one center label: `'Prob: ' + lossProb` when `CommFailures` is selected, otherwise `'Speed: ' + speed` when `Speed` is; `Speed`'s dash-dot line style remains in both cases. The extension edge mapping that labels `speed` is therefore active only when `GraphicalCore & Speed & !CommFailures`.
- `NodeFailures` replaces the `Message` style, label `'Broken: ' + self.broken`, and drops `Ack`'s conditional style: the extension mapping that labels `isAck` is active only when `GraphicalCore & Ack & !NodeFailures`.
- `TimeStamped` appends `'TimeStamp: ' + timeStamp` to the `Message` label in every product with `TimeStamped`.

## Graphical notation (Capone-CS Sirius diagrams)

Shapes: flat containers and `SquareDescription` nodes are `rectangle`.

| Published element | Adapted as | Module (activation) |
|---|---|---|
| Diagram `NetworkingDiagram` of `Network` | `Network` is the diagram class: no mapping (top-level object; README "Top-level classes") | - |
| `containerMappings NodeContainer` (Node, `feature:nodes`, flat container with icon; label `'NetworkNode: <index>'`) | `node NodeContainer for Node in Network.nodes { shape rectangle label .name endpoint }` | `gra_Base` (`GraphicalCore`) |
| tool `Node Creation` (CreateInstance `Node` in `nodes`) | `create NodeContainer { .name from input STRING }` | `gra_Base` |
| `subNodeMappings Message` of `NodeContainer` (Message, candidates `diagram.target.messages->select(m \| m.at = self)`, square; label `'Message: <index>'`) | `node Message for Message in Network.messages { shape rectangle }` (Messages are contained in `Network.messages`; the nesting shows `at`) | `gra_Base` |
| nesting of a message in the node of its `at` | `refedge MessageAt for Message.at { Message -> NodeContainer }` (no tool: no published tool changes `at` after creation) | `gra_Base` |
| tool `MessageCreation` (in the container node: CreateInstance `Message` in the network's `messages`; `at := container`, `from := container`) | `create Message` (no initialization: the DSL initializes references only from edge endpoints) | `gra_Base` |
| `edgeMappings EdgeMessageFrom` (relation-based: `Message` -> `NodeContainer`, target finder `if from <> at then from else null`; source arrow; constant label `from`) | `refedge EdgeMessageFrom for Message.from { Message -> NodeContainer }` | `gra_Base` |
| tool `CreateEdgeMessageFrom` (`from := target`) | `connect EdgeMessageFrom` (and `disconnect EdgeMessageFrom`) | `gra_Base` |
| `edgeMappings EdgeMessageTo` (relation-based: `Message` -> `NodeContainer`, target finder `self.to`; constant label `to`) and tool `CreateEdgeMessageTo` (`to := target`) | `refedge EdgeMessageTo for Message.to { Message -> NodeContainer }`, `connect EdgeMessageTo`, `disconnect EdgeMessageTo` | `gra_Base` |
| RichLink: `edgeMappings RichLink` (element-based, `domainClass Link`, `feature:links`, `NodeContainer` -> `NodeContainer`, source finder `self.from`, target finder `self.to`; no label) | `edge RichLink for Link in Network.links { .from -> .to }` | `gra_RichLink` (`GraphicalCore & RichLink`) |
| RichLink: tool `LinkedToCreation` (CreateInstance `Link` in the network's `links`; `from := source`, `to := target`) | `create RichLink { .from -> .to }` | `gra_RichLink` |
| CommFailures: `RichLink` center label `'Prob: ' + self.lossProb` | extension edge mapping `RichLink_CommFailures { label .lossProb }` | `gra_CommFailures` (`GraphicalCore & CommFailures`) |
| Speed: `RichLink` dash-dot line, center label `'Speed: ' + self.speed` | `RichLink_Speed { label .speed }` | `gra_Speed` (`GraphicalCore & Speed & !CommFailures`) |
| SimpleLink: `edgeMappings LinkedTo` (relation-based: `NodeContainer` -> `NodeContainer`, target finder `self.linkedTo`) and tool `LinkedToCreation` "Create Link to Node" (`linkedTo := target` on the source) | `refedge LinkedTo for Node.linkedTo { NodeContainer -> NodeContainer }`, `connect LinkedTo`, `disconnect LinkedTo` | `gra_SimpleLink` (`GraphicalCore & SimpleLink`) |
| Ack: `Message` conditional style (blue instead of gray) when `isAck = false` | extension node mapping `Message_Ack { label .isAck }` | `gra_Ack` (`GraphicalCore & Ack & !NodeFailures`) |
| TimeStamped: `Message` label `'TimeStamp: ' + self.timeStamp` | extension node mapping `Message_TimeStamped { label .timeStamp }` | `gra_TimeStamped` (`GraphicalCore & TimeStamped`) |
| NodeFailures: `Message` label `'Broken: ' + self.broken` | not adapted (see the deviations): `Node.broken` is not shown graphically | - |

Every node and element-based edge mapping has a `delete` tool; names have an `edit` tool (see the deviations).

## Textual notation (ours)

Same style as the StateMachines adaptation: blocks led by a keyword and closed by `'end'` for the named elements
(nodes, like states), one-line arrows for the connecting elements (messages and links, like transitions),
cross-references `[Node:ID]`, terminals `ID`, `STRING`, `INT` (plus `BOOLEAN`, `NUMBER` where used), hidden `WS`,
`ML_COMMENT`, `SL_COMMENT`.

| Class / feature | Rule (grammar) | Module (activation) |
|---|---|---|
| `Network` | `Network returns Network: 'network';` (`txt_Base.langium`), attached at top level (inferred); its nodes, messages, and links are attached blocks | `txt_Base` (`TextualCore`) |
| `Node` | `Node returns Node: 'node' name=ID 'end';` attached to `Network.nodes` (inferred) | `txt_Base` |
| `Message` | `Message returns Message: 'message' from=[Node:ID] '=>' to=[Node:ID] 'at' at=[Node:ID];` attached to `Network.messages` (inferred) | `txt_Base` |
| `Node.broken` | extension rule `Node_NodeFailures: 'node' name=ID 'broken' broken=BOOLEAN 'end';` | `txt_NodeFailures` (`TextualCore & NodeFailures`) |
| `Node.linkedTo` | extension rule `Node_SimpleLink: 'node' name=ID 'linkedTo' linkedTo+=[Node:ID] (',' linkedTo+=[Node:ID])* 'end';` | `txt_SimpleLink` (`TextualCore & SimpleLink`) |
| `Message.isAck` | extension rule `Message_Ack: 'message' ... 'at' at=[Node:ID] 'ack' isAck=BOOLEAN;` | `txt_Ack` (`TextualCore & Ack`) |
| `Message.size`, `Message.timeStamp` | extension rule `Message_TimeStamped: 'message' ... ('size' size=INT)? 'timeStamp' timeStamp=NUMBER;` | `txt_TimeStamped` (`TextualCore & TimeStamped`) |
| `Link` | `Link returns Link: 'link' from=[Node:ID] '=>' to=[Node:ID];` attached to `Network.links` (inferred) | `txt_RichLink` (`TextualCore & RichLink`) |
| `Link.lossProb` | extension rule `Link_CommFailures: 'link' ... 'prob' lossProb=NUMBER;` (keyword from the published label `'Prob: '`) | `txt_CommFailures` (`TextualCore & CommFailures`) |
| `Link.speed` | extension rule `Link_Speed: 'link' ... 'speed' speed=NUMBER;` | `txt_Speed` (`TextualCore & Speed`) |

## Lexical notation modules (rules L1, L2)

- `ids_Base` (`IdentifierNames`): `lexical Node.name is ID`.
- `quo_Base` (`QuotedReferences`): `Message.from`, `.to`, `.at` with `STRING`; `quo_Ack`, `quo_TimeStamped` (the same for `Message_Ack`, `Message_TimeStamped`); `quo_RichLink`, `quo_CommFailures`, `quo_Speed` (`Link`, `Link_CommFailures`, `Link_Speed`: `from`, `to`); `quo_SimpleLink` (`Node_SimpleLink.linkedTo`); each `QuotedReferences & <module>`.

## Design intentions (rules I1-I3)

- I1 coverage: `represent Node`, `represent Message` (top level); `represent Link` (`int_RichLink`, `RichLink`). `Network` is a diagram class (no intention).
- I2 addressability: `address Message.from, Message.to, Message.at at every site` (top level); `Link.from`, `Link.to` (`int_RichLink`); `Node.linkedTo` (`int_SimpleLink`, `SimpleLink`).
- I3 initialization: `initialize Node by at least one operation`, `initialize Message by at least one operation` (top level); `initialize Link by at least one operation` (`int_RichLink`).

## Simplifications and deviations

Graphical:

- **Computed labels.** `'NetworkNode: <index>'` and `'Message: <index>'` use no attribute and have no counterpart; `'Prob: ' + lossProb`, `'Speed: ' + speed`, `'TimeStamp: ' + timeStamp` become labels of those attributes. The constant edge labels `from` and `to` are not represented (reference edges carry no constant labels).
- **Added names become editable labels (disclosed).** The port added the key `Node.name` (PROVENANCE "Naming attributes added"); `NodeContainer` labels it, has an `edit ... from input STRING` tool, and its creation tool takes it from input. The published tool initializes nothing (the source has no name); without the input, every graphical-only product would fail initialization only because of the added key.
- **Conditional style of a Boolean attribute becomes a label.** `Ack`'s colour for `isAck = false` shows the attribute's value; the DSL has no conditional styles, so `isAck` is a label (active where the published products keep the style).
- **Messages nested by `at`.** Sirius draws a message inside the node container of its `at` (a semantic-candidates expression, not a containment: messages are contained in `Network.messages`). DSL node mappings follow containments, so the message is a node of the diagram and the nesting is the reference edge `MessageAt` (no connect tool: the published diagram sets `at` only at creation).
- **Message creation.** The published tool sets `at` and `from` to the container node; DSL node creation tools cannot initialize references from the context (the graphical metamodel has a `CONTEXT_OWNER` initialization source, but the DSL has no syntax for it), so `create Message` initializes nothing. The published tool leaves the mandatory `to` unset as well, so no published graphical operation initializes a message completely.
- **Conditional target finder.** `EdgeMessageFrom` is drawn only when `from <> at`; the reference edge is drawn always (the DSL has no edge conditions).
- **NodeFailures.** The published module labels the `Message` sub-node with `'Broken: ' + self.broken`, but `broken` is an attribute of `Node`, not of `Message` (the published products keep this label on `Message`, where it cannot be evaluated). A DSL label must be an attribute of the mapped class, and putting it on `NodeContainer` would correct the source, so `Node.broken` is not represented graphically (textually it is).
- **Not shown (as published).** `Message.size` has no published label or style.
- **Edit and delete tools.** The published diagrams define no direct-edit tools: only the added name is editable (the Sirius Properties view, which edits any attribute, is not modelled). Sirius deletes any diagram element by default: node and element-based edge mappings have `delete`, reference edges `disconnect` (unset the reference).
- **Label overlays.** The DSL cannot change another module's mapping: each module's label is an extension mapping of the same class and containment (G6), active exactly when the published product shows it (see "Module merge"). Styles, colours, arrows, line styles, icons, and the layer structure are not represented.

Textual:

- **Ours.** No published or public textual notation exists; keywords follow the attribute names and, for `lossProb`, the published label (`'prob'`).
- **Attached blocks instead of nested rule calls** (README "Nested containment blocks"): the network's contents are attached blocks.
- **Mandatory endpoints of links.** `Link.from` and `Link.to` are optional (`[0..1]`), but the rule requires both, as the graphical edge does.
- **Extension rules** (README T2): each module that adds features to `Node`, `Message`, or `Link` has a complete rule with them, its features mandatory except `size` (which `TimeStamped` adds together with `timeStamp`); a product with `NodeFailures` and `SimpleLink` writes a node with `broken` or with `linkedTo`, not both.
- **Booleans and reals** use the terminals `BOOLEAN` and `NUMBER` (`EDouble` is an opaque datatype for the analysis).

## Findings (`adapted_check.py capone-cs/Networking`, 320 configurations, exhaustive, 2026-12-10)

Outcomes: 192 COMPATIBLE, 128 INCOMPATIBLE, 0 UNDETERMINED; the product-level and symbolic analyses agree on every configuration; no structural or unsupported findings.

- **Addressability (64 INCOMPATIBLE).** In textual products without `IdentifierNames` and `QuotedReferences`, the `[Node:ID]` references (`Message.from/to/at`, `Link.from/to`, `Node.linkedTo`) cannot address every `Node.name` (an `EString`): 2 notation configurations per domain configuration.
- **Message initialization (64 INCOMPATIBLE: every graphical-only product).** No graphical operation initializes the mandatory references `from`, `to`, `at` of `Message`: the published tool sets only `at` and `from` (from the context, which the DSL cannot express) and never `to`. Follows from the published notation.
- **Coverage in graphical-only products (same 64 configurations).** `Node.broken` (32: the published label is on the wrong class), `Message.size` (32: not shown), `Message.isAck` with `NodeFailures` (16: the published merge drops `Ack`'s style), `Link.speed` with `CommFailures` (16: the published merge keeps only the `lossProb` label). All follow from the published notation.
