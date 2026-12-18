# Capone-CS Factories: hand-adapted notations (corpus phase 2, DATASET D11)

Written by hand on 2026-12-10 in `corpus-adapted/capone-cs/Factories/` (`notations.hlpl`, `txt_*.langium`, this
file) and copied by `scripts/generate_notations.py` into `corpus-notations/capone-cs/Factories/`. The phase-2
`family.hlpl` is the phase-1 family of `corpus/capone-cs/Factories/` (unchanged; abstract syntax, feature model,
domain modules; provenance in `PROVENANCE.md`) followed by `notations.hlpl`. The notation features (N1), the
lexical modules (L1, L2), and the intention rules (I1-I3) are those of the generated families
(`corpus-notations/README.md`); the graphical notation follows the published source below instead of the
generator rules G1-G6, and the textual notation is ours.

## Sources

| Notation | Source | Version | License | Files |
|---|---|---|---|---|
| Graphical | Capone-CS (A. Garmendía, E. Guerra, J. de Lara, MODELS 2024), https://github.com/antoniogarmendia/capone-graphical-pl, folder `capone-examples/factories.pl.visualization/` | commit `fffd6989f070343d668c825b4f0655c66b163507` (2024-07-24) | EPL-2.0 (`sources/LICENSE-capone-graphical-pl`) | `Factories.odesign`, `modules/{Capacities,LinkSpill,RichLinks,SimpleLinks,Summary,Time}/*.odesign`, `modules/Breakdown/{ConveyorBreak,MachineBreak}/*.odesign` (copies in `sources/odesign/`) |
| Textual | ours (decision "Networking and Factories (T ours)", FIX_LEAN2 corpus decisions): no public textual notation of the family exists | - | - | `txt_*.langium` of this directory |

The textual notation uses keyword-led blocks in the style of the PetriNets adaptation (NaoMod Petri-Nets:
`'Kw' name ':' ... 'end'`, `'From'`/`'To'` lists separated by `'and'`, `'kw' ':' value` clauses); where the
diagram shows a value with a prefix, the keyword repeats it (`'max' '='` for `'max='+capacity`, `'%'` after
the loss probability).

## Counts

- Configurations: 96 (domain) x 10 (notation) = 960.
- Modules: 8 graphical, 8 textual, 1 identifier-names, 3 quoted-references, 2 intention modules (+ 6 top-level intentions).
- Graphical: 5 node mappings, 0 edge mappings, 8 extension mappings (labels of a module's attribute on a class mapped by another module), 4 reference edges.
- Textual: 7 rules, 8 extension rules (T2).
- Intentions: 4 represent, 3 addressability, 4 initialization.

## Graphical notation: mapping from the published diagrams

Diagram `FactoriesDiagram` on `Factory` (the diagram class: a top-level object that holds the elements; it has
no mapping of its own, as in the generated families). The module odesign `SimpleLinks` adapts the port's
module `SimpleLink`.

| Published element (`.odesign`) | HLPL statement (module) | Notes |
|---|---|---|
| `ConveyorContainer` (container, `feature:elements`, vertical stack) with sub-containers `ConveyorHeader`/`ConveyorHeaderLabel` (label `'Conveyor: '+name`) and `ConveyorParts` | `node ConveyorContainer for Conveyor in Factory.elements { shape rectangle label .name endpoint }` (`gra_Base`) | header and parts compartments are layout; the label prefix is dropped |
| `MachineContainer` with `MachineHeader` (`MachineIcon` image, `MachineHeaderLabel` `'Machine: '+name`) and `MachineParts` | `node MachineContainer for Machine in Factory.elements { shape rectangle label .name endpoint }` (`gra_Base`) | icon and label prefix dropped |
| `PartContainerConveyor`, `PartContainerMachine` (sub-containers, `feature:parts`, rounded, label `self.name`) | `node PartContainer for Part in FElement.parts { shape rounded label .name }` (`gra_Base`) | one mapping: both published mappings use the containment `FElement.parts`, which a DSL mapping names (it cannot distinguish the owner's subclass) |
| tools `ConveyorCreation`, `MachineCreation` (CreateInstance in `elements`) | `create ConveyorContainer`, `create MachineContainer` | no initialization, as published |
| tool `PartCreation` (CreateInstance in `parts`, `name := 'newPart'+parts->size()`) | `create PartContainer { .name = "newPart" }` | the computed name becomes the constant prefix |
| (Sirius generic delete) | `delete` for every created mapping | the odesign defines no delete tools; Sirius's generic delete applies to every mapping |
| `SimpleLinks.odesign`: edges `MachineInputs` (relation-based, `MachineContainer` to `ConveyorContainer`, target finder `inps`, constant label `input`, input arrow) and `MachineOutputs` (`outs`, label `out`) | `refedge MachineInputs for Machine.inps { MachineContainer -> ConveyorContainer }`, `refedge MachineOutputs for Machine.outs { ... }` (`gra_SimpleLink`) | constant labels and arrows dropped (a reference-edge label must be an attribute of the target) |
| tools `MachineInputCreation`, `MachineOutputCreation` (SetValue `inps`/`outs`) | `connect MachineInputs`, `connect MachineOutputs`; `disconnect` (generic delete) | |
| `RichLinks.odesign`: edge `RichLink` (element-based, `Link`, source finder `eContainer()`, target finder `to`, label `eContainingFeature().name`, conditional style for `inps`) | `node LinkIn for Link in Machine.inps { shape anchor endpoint }`, `node LinkOut for Link in Machine.outps { ... }`, `refedge LinkIn_to` / `LinkOut_to for Link.to` to `ConveyorContainer` (`gra_RichLinks`) | see Deviations: element-based edge whose source is the container |
| tools `CreateInputRichLink`, `CreateOutputRichLink` (CreateInstance `Link` in `inps`/`outps`, SetValue `to`) | `create LinkIn`, `create LinkOut` (no initialization of `to`), `connect LinkIn_to`, `connect LinkOut_to`; `delete`/`disconnect` (generic delete) | see Deviations |
| `LinkSpill.odesign`: node `LossProbNode` for `Link` (dot, light red, label `lossProb+'%'`), edges `RichLink` (machine to `LossProbNode`) and `RichLinkToConveyor` (`LossProbNode` to conveyor, `to`) | `node LossProbNodeIn for Link in Machine.inps { shape ellipse label .lossProb }`, `node LossProbNodeOut for Link in Machine.outps { ... }` (`gra_LinkSpill`) | extension mappings of the `RichLinks` link nodes: the published LinkSpill diagram also draws the link as a node between machine and conveyor; the `'%'` suffix and colour are dropped |
| `Time.odesign`: sub-containers `ConveyorDelay`, `MachineDelay` (label `'delay: '+delay+'s'`), Part label `'(t='+timeStamp+')'` | `node ConveyorDelay for Conveyor in Factory.elements { shape rectangle label .delay }`, `node MachineDelay for Machine ...`, `node PartTimeStamp for Part in FElement.parts { shape rounded label .timeStamp }` (`gra_Time`) | extension mappings; prefixes and suffixes dropped |
| `Capacities.odesign`: bordered node `ConveyorCapacity` (square, label `'max='+capacity`) | `node ConveyorCapacity for Conveyor in Factory.elements { shape rectangle label .capacity }` (`gra_Capacities`) | extension mapping |
| `Capacities.odesign`: sub-container `ConveyorCapacityContainer` (precondition `capacity > parts->size()`, label `(capacity - parts->size())+' empty'`) | none | computed and conditional (see Deviations) |
| `MachineBreak.odesign`, `ConveyorBreak.odesign`: `MappingBasedDecoration` on the container (icon `cancel.png`, precondition `self.broken`) | `node MachineContainerDecorator for Machine in Factory.elements { shape rectangle label .broken }` (`gra_MachineBreak`), `node ConveyorContainerDecorator for Conveyor ...` (`gra_ConveyorBreak`) | see Deviations: decoration as a label |
| `Summary.odesign`: `MachineParts`/`ConveyorParts` labelled `parts->size()+' part(s)'` | none | computed label of no attribute; `Summary` adds no abstract syntax (see Deviations) |

Module activations: `gra_Base` when `GraphicalCore`; every other graphical module when `GraphicalCore & M`
for its domain module `M`.

## Textual notation (ours)

| Class / module | Rule (grammar, module, activation) |
|---|---|
| `Factory` | `Factory: 'Factory' ':'` (`txt_Base.langium`, `txt_Base`, `TextualCore`); top level; elements and parts are attached (T3) |
| `Conveyor` | `Conveyor: 'Conveyor' name=ID ':' 'end'` (`txt_Base`); attached to `Factory.elements` (inferred) |
| `Part` | `Part: 'Part' name=ID` (`txt_Base`); attached to `FElement.parts` (inferred) |
| `Machine`, SimpleLink | `Machine_SimpleLink: 'Machine' name=ID ':' ('From' inps+=[Conveyor:ID] ('and' inps+=[Conveyor:ID])*)? ('To' outs+=[Conveyor:ID] ('and' outs+=[Conveyor:ID])*)? 'end'` (`txt_SimpleLink`, `TextualCore & SimpleLink`) |
| `Machine`, RichLinks | `Machine_RichLinks: 'Machine' name=ID ':' 'end'`; `Link_From: 'From' to=[Conveyor:ID]` attached to `Machine.inps`; `Link_To: 'To' to=[Conveyor:ID]` attached to `Machine.outps` (`txt_RichLinks`, `TextualCore & RichLinks`; attachments explicit, two containments can hold `Link`) |
| LinkSpill (`Link.lossProb`) | extension rules `Link_From_LinkSpill: 'From' to=[Conveyor:ID] ',' 'loss' ':' lossProb=NUMBER '%'` (to `Machine.inps`) and `Link_To_LinkSpill` (to `Machine.outps`) (`txt_LinkSpill`, `TextualCore & LinkSpill`) |
| Time (`FElement.delay`, `Part.timeStamp`) | extension rules `Machine_Time`, `Conveyor_Time` (`'Machine'`/`'Conveyor' name=ID ':' 'delay' ':' delay=NUMBER 'end'`), `Part_Time` (`'Part' name=ID 'timestamp' ':' timeStamp=NUMBER`) (`txt_Time`, `TextualCore & Time`) |
| Capacities | extension rule `Conveyor_Capacities: 'Conveyor' name=ID ':' 'max' '=' capacity=INT 'end'` (`txt_Capacities`) |
| MachineBreak, ConveyorBreak | extension rules `Machine_MachineBreak`, `Conveyor_ConveyorBreak` (`... ':' 'broken' ':' broken=BOOLEAN 'end'`) (`txt_MachineBreak`, `txt_ConveyorBreak`) |

Terminals: `WS`, `ID`, `STRING`, `INT`, `ML_COMMENT`, `SL_COMMENT` in every grammar; `NUMBER` for the
`EDouble`/`EDoubleObject` attributes and `BOOLEAN` for `broken` (opaque datatypes use terminal rules, as in
the generated families). Every cross-reference is `[Conveyor:ID]`, scoped globally and named by the inherited
`FElement.name` (implicit scope, T4). Lexical modules: `ids_Base` (`lexical FElement.name is ID`,
`lexical Part.name is ID`; `IdentifierNames`); `quo_SimpleLink`, `quo_RichLinks`, `quo_LinkSpill`
(`replace terminal <rule>.<reference> with STRING` for every reference site; `QuotedReferences & M`).

Design choices of the textual notation: the machine block of the mandatory link alternative carries the links
(`SimpleLink`: reference lists, as NaoMod's transition; `RichLinks`: one `'From'`/`'To'` block per link object,
as NaoMod's weighted `Edge`), so no extra modules are needed for the alternative; the optional modules
(`Time`, `Capacities`, `MachineBreak`, `ConveyorBreak`, `LinkSpill`) use the corpus's extension-rule variant
(T2), since a production is all-or-nothing and one Machine block per combination would need 8 rules (and 8
for Conveyor). In an extension rule the module's clause is mandatory (the block that sets the feature); the
base rule writes the feature unset.

## Deviations and simplifications

- **Computed labels.** `'Conveyor: '+name`, `'Machine: '+name`, `'max='+capacity`, `'delay: '+delay+'s'`,
  `'(t='+timeStamp+')'`, `lossProb+'%'` become the plain attribute labels; the edge label
  `eContainingFeature().name` of `RichLink` and the constant labels `input`/`out` of the SimpleLinks edges are
  not expressible and are dropped (the two containments, resp. references, remain distinct mappings).
- **Summary module.** Its only notation is the computed part count of the parts compartments; it adds no
  abstract syntax, so the adaptation has no `Summary` notation module.
- **Capacity fill indicator.** `ConveyorCapacityContainer` (shown when `capacity > parts->size()`, label the
  number of empty slots) is computed and conditional; dropped.
- **Breakdown decorations as labels (judgment call).** The published diagrams show `broken` as a decoration
  (an icon when `broken` is true); the DSL has no decorations, and the closest way to display an attribute is
  a label, so `broken` labels an extension mapping of the container. Without it, `Machine.broken` and
  `Conveyor.broken` would lack a representation in graphical products although the published diagram shows them.
- **Styles, icons, layout.** Container compartments (header, parts; vertical and horizontal stacks), the
  machine icon, tool icons, colours, arrows, and bordered placement are not expressible; containers are
  `rectangle` nodes, parts `rounded`, the LinkSpill link node `ellipse`. Bordered nodes and sub-containers that
  only add a label of a module's attribute become extension mappings (corpus variant G6), declared in the module
  that adds the attribute.
- **Element-based edge with the container as source (`RichLink`).** The DSL's element-based edge takes both
  ends from two cross-references of the edge class; `Link` has one (`to`), and its source is its container
  (`eContainer()`, the machine). Each `Link` is therefore an anchor node inside its machine (one mapping per
  containment, `inps` and `outps`) whose `to` is drawn as a reference edge to the conveyor. With `LinkSpill`,
  the published diagram itself draws the link as a node (`LossProbNode`) between the machine and the conveyor,
  which the extension mappings `LossProbNodeIn`/`Out` label. The published creation tools create the link and
  set `to` from the drawn edge's end; the DSL initializes references only from the ends of element-based edges,
  so `create LinkIn`/`create LinkOut` leave `to` unset and `connect` sets it in a second step.
- **Part creation name.** `'newPart'+count` is computed; the constant `"newPart"` (an identifier, so it also
  satisfies `IdentifierNames`) is the closest initialization. `Part.name` is optional and not a key (DATASET
  D6), so the constant affects no outcome.
- **Tools.** The odesign defines creation tools only; Sirius's generic delete is adapted as `delete` (nodes) and
  `disconnect` (reference edges). There are no direct-edit tools in the odesign (attributes are edited in
  Sirius's generic Properties view, which the DSL does not model), and the port added no names to this family,
  so the adaptation has no edit tools.
- **Same-named features (DATASET D12).** `Machine.inps` (SimpleLink references to `Conveyor`, RichLinks
  containments of `Link`) is resolved by the kind the statement needs (reference edge or site vs. containment of
  a mapping or attachment).
- **Textual blocks are attached, not nested** (corpus variant T3), as in all corpus families.

## Design intentions

Rules of `corpus-notations/README.md`:

- I1 coverage: `represent Machine`, `represent Conveyor`, `represent Part` (top level), `represent Link`
  (`int_RichLinks`). `Factory` is the diagram class (no intention).
- I2 addressability: `address Machine.inps, Machine.outs at every site` (`int_SimpleLink`),
  `Link.to` (`int_RichLinks`).
- I3 initialization: `initialize Machine`, `initialize Conveyor`, `initialize Part by at least one operation` (top level),
  `initialize Link` (`int_RichLinks`).

Intention modules are active when their domain module is (`int_M` when `M`).

## Check (2026-12-10)

`adapted_check.py capone-cs/Factories`: loads, 960 configurations (exhaustive), product and symbolic analyses
agree on all (0 disagreements), no structural findings. Outcomes: 64 COMPATIBLE, 128 INCOMPATIBLE, 768
UNDETERMINED.

- Undetermined (all 768 products with `TextualCore`): `Conveyor.name` (inherited `FElement.name`) is optional
  and not unique, so no reference site to a conveyor is guaranteed addressable (naming presence not forced,
  no global uniqueness). Caused by the domain, ported as published (DATASET D6); in addition, without
  `IdentifierNames`/`QuotedReferences`, sites accept `ID` while the name admits any string.
- Initialization of `Link` (128 products: graphical-only with `RichLinks`): the link creation tools cannot set
  the mandatory `to`. Caused by the adaptation of the element-based edge (the published tools set it), i.e., by
  the DSL limitation above, not by the published notation.
- Compatible: the 64 graphical-only products with `SimpleLink`.
