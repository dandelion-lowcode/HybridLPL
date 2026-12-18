# Automata (MERLIN (TSE)) — provenance

- **Source:** E. Guerra, J. de Lara, M. Chechik, R. Salay. Property Satisfiability Analysis for Product Lines of Modelling Languages. IEEE TSE 48(2):397-416, 2022
- **URL:** http://miso.es/tools/merlin/evaluation_tse (evaluation package of the paper)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/merlin-tse/Automata/`
- **Files used:** `model.xml`, `Automata.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 20 features, 2 cross-tree constraints, 2016 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): AcceptanceKind (enum), EBigDecimal, EBooleanObject
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### OCL invariants dropped (7)

- Automata.ecore: OCL invariants of `Automaton` dropped: connected
- Automata.ecore: presence condition of the OCL invariant of `Automaton` dropped with the invariant (connected: Connected)
- Automata.ecore: OCL invariants of `Alphabet` dropped: different
- Automata.ecore: OCL invariants of `State` dropped: isDeterministic, noIncoming, noOutgoing
- Automata.ecore: presence condition of the OCL invariant of `State` dropped with the invariant (isDeterministic: Deterministic)
- Automata.ecore: presence condition of the OCL invariant of `State` dropped with the invariant (noIncoming: NoIncomingTrans and Initial)
- Automata.ecore: presence condition of the OCL invariant of `State` dropped with the invariant (noOutgoing: NoOutgoingTrans and Final)

### Operations dropped (4)

- Automata.ecore: operation `Automaton.acceptanceCondition()` dropped (OCL body / behaviour)
- Automata.ecore: operation `State.adjacent()` dropped (OCL body / behaviour)
- Automata.ecore: operation `State.inTrans()` dropped (OCL body / behaviour)
- Automata.ecore: operation `State.outTrans()` dropped (OCL body / behaviour)

### Lower bounds above 1 kept (1)

- Automata.ecore: `Transition.stackPush` keeps lower bound 2 [2..2] (the analysis relaxes it and reports it)

### Naming attributes added (1)

- added `Transition.name : EString [1..1]`, a key unique model-wide (base metamodel, Ecore iD); `Transition` is the target of a non-containment reference and has no name/id-like attribute

## Modules

- `m_Hierarchical` when `Hierarchical`: HierarchicalState
- `m_Input` when `Input`: Automaton+(inputAlphabet), Transition+(input)
- `m_Output` when `Output`: Automaton+(outputAlphabet), Transition+(output)
- `m_Stack` when `Stack`: Automaton+(stackAlphabet, initialStackSymbol), Transition+(stackCheck, stackPush)
- `m_Probability` when `Probability`: Transition+(probability)
- `m_Initial` when `Initial`: State+(isInitial)
- `m_Final` when `Final`: State+(isFinal)
