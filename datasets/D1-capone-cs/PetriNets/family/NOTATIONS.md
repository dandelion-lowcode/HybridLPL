# Capone-CS PetriNets: hand-adapted notations (corpus phase 2, DATASET D11)

Written by hand on 2026-12-10 in `corpus-adapted/capone-cs/PetriNets/` (`notations.hlpl`, `txt_*.langium`, this
file) and copied by `scripts/generate_notations.py` into `corpus-notations/capone-cs/PetriNets/`. The phase-2
`family.hlpl` is the phase-1 family of `corpus/capone-cs/PetriNets/` (unchanged; abstract syntax, feature model,
domain modules; provenance in `PROVENANCE.md`) followed by `notations.hlpl`. The notation features (N1), the
lexical modules (L1, L2), and the intention rules (I1-I3) are those of the generated families
(`corpus-notations/README.md`); the graphical and textual notations follow the published sources below instead of
the generator rules G1-G6 and T1-T4.

## Sources

| Notation | Source | Version | License | Files |
|---|---|---|---|---|
| Graphical | Capone-CS (A. Garmendía, E. Guerra, J. de Lara, MODELS 2024), https://github.com/antoniogarmendia/capone-graphical-pl, folder `capone-examples/PetriNets.pl.visualization/` | commit `fffd6989f070343d668c825b4f0655c66b163507` (2024-07-24) | EPL-2.0 (`sources/LICENSE-capone-graphical-pl`) | `PetriNets.odesign`, `modules/Arcs/{Inhibitor,Read,Unweighted,Weighted}/*.odesign`, `modules/Places/Capacity/Capacity.odesign`, `modules/Tokens/{IntTokens,ObjectTokens}/*.odesign`, `modules/Transitions/Delay/Delay.odesign` (copies in `sources/odesign/`) |
| Textual | NaoMod Petri-Nets, https://github.com/NaoMod/Petri-Nets/blob/5a25867ad44a48d42bf0831798d0bbd5e0b7ad96/src/petri-net.langium | commit `5a25867ad44a48d42bf0831798d0bbd5e0b7ad96` | MIT (`sources/LICENSE-NaoMod-Petri-Nets`) | `src/petri-net.langium` (copy in `sources/petri-net.langium`) |

The NaoMod grammar is a single (non-variable) Petri-net language; its concrete syntax (keywords, block
structure, reference style) is adapted to every product of the family.

## Counts

- Configurations: 64 (domain) x 10 (notation) = 640.
- Modules: 9 graphical, 11 textual, 1 identifier-names, 4 quoted-references, 5 intention modules (+ 4 top-level intentions).
- Graphical: 5 node mappings, 0 edge mappings, 3 extension mappings (labels of a module's attribute on a class mapped by another module), 6 reference edges.
- Textual: 10 rules, 3 extension rules (T2).
- Intentions: 4 represent, 5 addressability, 4 initialization.

## Graphical notation: mapping from the published diagrams

Diagram `PetriNetsDiagram` on `PetriNet` (the diagram class: a top-level object that holds the places and
transitions; it has no mapping of its own, as in the generated families).

| Published element (`.odesign`) | HLPL statement (module) | Notes |
|---|---|---|
| `PlaceNode` (node, `feature:places`, dot, label `'P'+index`) | `node Place_node for Place in PetriNet.places { shape ellipse label .name endpoint }` (`gra_Base`) | computed index label replaced by the `name` the port added (see Deviations) |
| `TransitionNode` (node, `feature:transitions`, black square, label `'T'+index`) | `node Transition_node for Transition in PetriNet.transitions { shape rectangle endpoint }` (`gra_Base`) | computed label dropped: `Transition` has no attribute |
| tool `PlaceCreation` (CreateInstance in `places`) | `create Place_node { .name from input STRING }` | initializes the added name (see Deviations) |
| tool `TransitionCreation` | `create Transition_node` | |
| (Sirius generic delete) | `delete Place_node`, `delete Transition_node` | the odesign defines no delete tools; Sirius's generic delete applies to every mapping |
| `Unweighted.odesign`: edge `PlaceToTransition` (relation-based, `TransitionNode` to `PlaceNode`, target finder `inPlaces`, source arrow) | `refedge PlaceToTransition for Transition.inPlaces { Transition_node -> Place_node }` (`gra_Unweighted`) | arrow decoration dropped |
| `Unweighted.odesign`: edge `TransitionToPlace` (target finder `outPlaces`) | `refedge TransitionToPlace for Transition.outPlaces { ... }` (`gra_Unweighted`) | |
| tools `PlaceToTransitionCreation`, `TransitionToPlaceCreation` (SetValue `inPlaces`/`outPlaces`, drawable in either direction) | `connect PlaceToTransition`, `connect TransitionToPlace`; `disconnect` for both (Sirius generic delete) | the direction switch of the tools is not modelled (a connect tool has no drawing direction) |
| `Weighted.odesign`: edge `GeneralArcPetriNet` (element-based, `Arc`, source finder `eContainer()`, target finder `target`, label `feature:weight`, conditional style for `outPlaces`) | `node ArcIn_node for Arc in Transition.inPlaces { shape anchor label .weight endpoint }`, `node ArcOut_node for Arc in Transition.outPlaces { ... }`, `refedge ArcIn_target` / `ArcOut_target for Arc.target` to `Place_node` (`gra_Weighted`) | see Deviations: element-based edge whose source is the container |
| tool `ArcCreation` (CreateInstance `Arc` in `inPlaces` or `outPlaces`, SetValue `target`) | `create ArcIn_node`, `create ArcOut_node` (no initialization of `target`), `connect ArcIn_target`, `connect ArcOut_target`; `delete`/`disconnect` (generic delete) | see Deviations |
| `Inhibitor.odesign`: edge `InhibitorArc` (relation-based, `inhibitorPlaces`, diamond source arrow), tool `InhibitorArcCreation` | `refedge InhibitorArc for Transition.inhibitorPlaces`, `connect InhibitorArc`, `disconnect InhibitorArc` (`gra_Inhibitor`) | arrow decoration dropped |
| `Read.odesign`: edge `ReadArc` (relation-based, `readPlaces`, gray), tool `ReadArcCreation` | `refedge ReadArc for Transition.readPlaces`, `connect ReadArc`, `disconnect ReadArc` (`gra_Read`) | colour dropped |
| `Capacity.odesign`: bordered node `PlaceNodeCapacity` on `PlaceNode` (label `'k='+capacity`) | `node PlaceNodeCapacity for Place in PetriNet.places { shape rectangle label .capacity }` (`gra_Capacity`) | extension mapping; bordered placement and the `'k='` prefix dropped |
| `IntTokens.odesign`: `PlaceNode` label `self.tokens`, conditional token icons for 0..4 tokens, bordered `LabelPlaceNode` (`'P'+index`) | `node PlaceNodeTokens for Place in PetriNet.places { shape ellipse label .tokens }` (`gra_IntTokens`) | extension mapping; icons and the bordered index label dropped |
| `ObjectTokens.odesign`: `PlaceNode` label `tokens->size()`, conditional token icons, bordered `LabelPlaceNode`; tool `TokenCreation` (generic tool, CreateInstance `Token` in `tokens` of the selected place) | `node Token_node for Token in Place.tokens { shape ellipse }`, `create Token_node`, `delete Token_node` (`gra_ObjectTokens`) | see Deviations: tokens drawn as dots in their place |
| `Delay.odesign`: bordered node `TransitionNodeLabel` on `TransitionNode` (label `'['+delay+']'`) | `node TransitionNodeLabel for Transition in PetriNet.transitions { shape rectangle label .delay }` (`gra_Delay`) | extension mapping; bordered placement and brackets dropped |

Module activations: `gra_Base` when `GraphicalCore`; every other graphical module when `GraphicalCore & M`
for its domain module `M` (the module of the published `.odesign`).

## Textual notation: mapping from the NaoMod grammar

| NaoMod rule | HLPL rule (grammar, module, activation) | Notes |
|---|---|---|
| `entry PetriNet: 'PetriNet' name=ID ':' (places+=Place \| transitions+=Transition)*` | `PetriNet: 'PetriNet' ':'` (`txt_Base.langium`, `txt_Base`, `TextualCore`) | `name` dropped (the family's `PetriNet` has none); the contained places and transitions are attached (T3), not nested |
| `Place: 'Place' name=NamePlace ':' 'Capacity' ':' maxCapacity=INT ',' 'Initial' 'token' 'number' ':' initialTokenNumber=INT 'end'` | `Place_Capacity_IntTokens` (the NaoMod block with `capacity`, `tokens`; `TextualCore & IntTokens & Capacity`), `Place_IntTokens` (without the `'Capacity'` clause; `TextualCore & IntTokens & !Capacity`), `Place_Capacity_ObjectTokens` (`'Place' name=ID ':' 'Capacity' ':' capacity=INT 'end'`; `TextualCore & ObjectTokens & Capacity`), `Place_ObjectTokens` (`'Place' name=ID ':' 'end'`; `TextualCore & ObjectTokens & !Capacity`), each in its own `txt_Place_*` module and grammar | one rule per combination of `Capacity` and the token alternative, so every product has exactly one Place block, as in NaoMod; `NamePlace` terminal replaced by `ID` |
| (object tokens; NaoMod has an integer token count only) | `Token: 'Token'` (`txt_ObjectTokens.langium`, `txt_ObjectTokens`, `TextualCore & ObjectTokens`), attached to `Place.tokens` (inferred) | ours: one keyword per token object inside the place |
| `Transition: 'Transition' name=NameTrans ':' ('From' sources+=Edge ('and' sources+=Edge)*)? ('To' destinations+=Edge ('and' destinations+=Edge)*)? 'end'` with `Edge: place=[Place:NamePlace] ',' 'weight' ':' weight=INT` | Unweighted: `Transition_Unweighted: 'Transition' ':' ('From' inPlaces+=[Place:ID] ('and' inPlaces+=[Place:ID])*)? ('To' outPlaces+=[Place:ID] ('and' outPlaces+=[Place:ID])*)? 'end'` (`txt_Unweighted`, `TextualCore & Unweighted`) | `name` dropped (the family's `Transition` has none); unweighted arcs are plain place references, so the `',' 'weight'` part of `Edge` is dropped |
| (same, weighted) | Weighted: `Transition_Weighted: 'Transition' ':' 'end'`; `Arc_From: 'From' target=[Place:ID] ',' 'weight' ':' weight=INT` attached to `Transition.inPlaces`; `Arc_To: 'To' target=[Place:ID] ',' 'weight' ':' weight=INT` attached to `Transition.outPlaces` (`txt_Weighted`, `TextualCore & Weighted`) | NaoMod's `Edge` with its `'From'`/`'To'` lead keyword; attachments written explicitly (two containments can hold `Arc`); one keyword per arc instead of the `'and'` separator, since the arcs are attached, not nested |
| (no inhibitor arcs, read arcs, or delays in NaoMod) | extension rules (T2): `Transition_Inhibitor: 'Transition' ':' 'Inhibitor' inhibitorPlaces+=[Place:ID] ('and' inhibitorPlaces+=[Place:ID])* 'end'` (`txt_Inhibitor`), `Transition_Read: ... 'Read' readPlaces+=... 'end'` (`txt_Read`), `Transition_Delay: 'Transition' ':' 'Delay' ':' delay=INT 'end'` (`txt_Delay`); each `TextualCore & M` | ours, in NaoMod's style (`'and'` lists, `'Kw' ':' INT`) |
| terminals `WS`, `ID`, `INT`, `ML_COMMENT`, `SL_COMMENT`; `NamePlace`, `NameTrans` | `WS`, `ID`, `STRING`, `INT`, `ML_COMMENT`, `SL_COMMENT` in every grammar | `NamePlace` (`/[_P][0-9]+/`) and `NameTrans` become `ID` (the importer accepts only the predefined name and reference terminals); `STRING` added for quoted references |

Every cross-reference is `[Place:ID]`, scoped globally and named by `Place.name` (implicit scope, T4).
Lexical modules: `ids_Base` (`lexical Place.name is ID`, `IdentifierNames`); `quo_Unweighted`,
`quo_Weighted`, `quo_Inhibitor`, `quo_Read` (`replace terminal <rule>.<reference> with STRING` for every
reference site, `QuotedReferences & M`).

## Deviations and simplifications

- **Added names become editable labels (disclosed).** The port added `Place.name : EString [1..1]` (Ecore iD)
  because `Place` is the target of cross-references. The published diagram labels places with the computed
  index `'P'+index` (and NaoMod names them by the `NamePlace` terminal `P0`, `P1`, ...); the adaptation shows the
  added name as the label of `Place_node`, with an edit tool, and `PlaceCreation` asks for it on creation. The
  published tool creates a place whose features are all set; initializing the added mandatory name keeps that
  property (judgment call: without it, initialization of `Place` would fail in every graphical-only product
  because of the port, not because of the published notation).
- **Computed labels.** `'P'+index` and `'T'+index` (index in the container), `'k='+capacity`,
  `'['+delay+']'`, `tokens->size()` cannot be expressed; the closest attribute label is used (`name`,
  `capacity`, `delay`, `tokens`), and the index label of transitions is dropped.
- **Styles, icons, conditional styles, bordered nodes.** Colours, arrow decorations (input arrow, diamond),
  edge widths, the token icons (`no-token.png` ... `four-token.png`) of IntTokens and ObjectTokens, and the
  `conditionnalStyles` of `PlaceNode` and `GeneralArcPetriNet` are not expressible. Bordered nodes
  (`PlaceNodeCapacity`, `LabelPlaceNode`, `TransitionNodeLabel`) become extension mappings of the same class
  and containment that carry the label (corpus variant G6), declared in the module that adds the attribute.
  Shapes: dot as `ellipse`, the transition bar as `rectangle`.
- **Element-based edge with the container as source (`GeneralArcPetriNet`).** The DSL's element-based edge
  (`edge ... { .r -> .r' }`) takes both ends from two cross-references of the edge class; `Arc` has one
  (`target`), and its source is its container (`eContainer()`, the transition). Each `Arc` is therefore an
  anchor node inside its transition (one mapping per containment, `inPlaces` and `outPlaces`, replacing the
  single mapping with a conditional style for `outPlaces`), labelled with `weight`, whose `target` is drawn as a
  reference edge to the place. `ArcCreation` creates the arc and sets `target` from the drawn edge's end; the
  DSL initializes references only from the ends of element-based edges, so `create ArcIn_node` /
  `create ArcOut_node` leave `target` unset and `connect` sets it in a second step.
- **Object tokens.** The published ObjectTokens diagram shows only the number of tokens (label and icons) and
  creates tokens with a generic tool on the selected place; a creation tool of the DSL needs a mapping, and a
  count cannot be expressed, so tokens are dots (`Token_node`) nested in their place, created by `create
  Token_node`.
- **Tools.** The odesign defines creation tools only. Sirius's generic delete is adapted as `delete` (nodes)
  and `disconnect` (reference edges). No direct-edit tools exist in the odesign (attributes are edited in
  Sirius's generic Properties view, which the DSL does not model), so the only edit tool is the one for the
  added name.
- **`PetriNet.time` (Delay) is unrepresented.** Neither the published diagram nor NaoMod shows it; `PetriNet`
  is the diagram class (no mapping, no coverage intention), so no intention requires it.
- **Textual blocks are attached, not nested** (corpus variant T3): the analyzers reach productions only through
  attachments, so places and transitions are attached to `PetriNet.places`/`PetriNet.transitions`, tokens to
  `Place.tokens`, and arcs to `Transition.inPlaces`/`outPlaces` instead of being called from NaoMod's
  `(places+=Place | transitions+=Transition)*` and `sources+=Edge` positions.
- **Extension rules (T2) for Inhibitor, Read, Delay.** A production belongs to one module and is all-or-nothing;
  writing every combination of the three optional modules with the arc alternative would need 16 Transition
  rules, so these features (absent from NaoMod) use the corpus's extension-rule variant: an extra
  `'Transition' ':' ... 'end'` block that sets them. The Place block, whose capacity and token clauses are
  NaoMod's own, is instead written once per combination (4 rules).
- **Same-named features (DATASET D12).** `Place.tokens` (IntTokens attribute, ObjectTokens containment) and
  `Transition.inPlaces`/`outPlaces` (Unweighted references, Weighted containments of `Arc`) are resolved by the
  kind the statement needs (attribute label, containment of a mapping or attachment, reference edge or site).

## Design intentions

Rules of `corpus-notations/README.md`:

- I1 coverage: `represent Place`, `represent Transition` (top level), `represent Arc` (`int_Weighted`),
  `represent Token` (`int_ObjectTokens`). `PetriNet` is the diagram class (no intention).
- I2 addressability: `address Transition.inPlaces, Transition.outPlaces at every site` (`int_Unweighted`),
  `Transition.inhibitorPlaces` (`int_Inhibitor`), `Transition.readPlaces` (`int_Read`), `Arc.target`
  (`int_Weighted`).
- I3 initialization: `initialize Place`, `initialize Transition by at least one operation` (top level), `initialize Arc`
  (`int_Weighted`), `initialize Token` (`int_ObjectTokens`).

Intention modules are active when their domain module is (`int_M` when `M`).

## Check (2026-12-10)

`adapted_check.py capone-cs/PetriNets`: loads, 640 configurations (exhaustive), product and symbolic analyses
agree on all (0 disagreements), no structural findings. Outcomes: 416 COMPATIBLE, 224 INCOMPATIBLE.

- Addressability (128 products: `TextualCore & !IdentifierNames & !QuotedReferences`): reference sites accept
  `ID` while `Place.name` admits any string; `IdentifierNames` or `QuotedReferences` repairs it. Follows from
  the published notations (NaoMod `ID`-like references; Sirius names as free strings).
- Initialization of `Place` (64 products: graphical-only with `IntTokens`): `PlaceCreation` does not set the
  mandatory `tokens : EInt [1..1]`, which declares no default. Follows from the published notation and
  metamodel (in EMF the primitive is 0; the analysis counts only declared defaults).
- Initialization of `Arc` (64 products: graphical-only with `Weighted`; 32 of them also fail on `Place`): the arc creation tools cannot set the
  mandatory `target`. Caused by the adaptation of the element-based edge (the published `ArcCreation` sets
  it), i.e., by the DSL limitation above, not by the published notation.
