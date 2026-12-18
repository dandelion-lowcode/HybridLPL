# ComponentLang (MERLIN (examples)) — provenance

- **Source:** E. Guerra, J. de Lara, M. Chechik, R. Salay. Property Satisfiability Analysis for Product Lines of Modelling Languages. IEEE TSE 48(2):397-416, 2022 (tool examples)
- **URL:** http://miso.es/tools/merlin (example projects of the MERLIN tool)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/merlin-examples/x_ComponentLang/`
- **Files used:** `ComponentLang/model.xml`, `ComponentLang/ComponentLang.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 8 features, 1 cross-tree constraints, 24 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): EBooleanObject
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### OCL invariants dropped (5)

- ComponentLang.ecore: OCL invariants of `Component` dropped: PortNamesUnique, BehaviourNotInComposedComponents
- ComponentLang.ecore: presence condition of the OCL invariant of `Component` dropped with the invariant (BehaviourNotInComposedComponents: ComponentBehaviour)
- ComponentLang.ecore: OCL invariants of `EncryptedPort` dropped: validProtocols
- ComponentLang.ecore: OCL invariants of `IOAutomaton` dropped: UniqueInitialStates
- ComponentLang.ecore: OCL invariants of `JavaExpression` dropped: GuardExprBoolean

### Naming attributes added (2)

- added `Connector.name : EString [1..1]`, a key unique model-wide (base metamodel, Ecore iD); `Connector` is the target of a non-containment reference and has no name/id-like attribute
- added `Guard.name : EString [1..1]`, a key unique model-wide (module `m_InputOutputAutomata`, Ecore iD in `ext_m_InputOutputAutomata.ecore`); `Guard` is the target of a non-containment reference and has no name/id-like attribute

## Modules

- `m_Encryption` when `Encryption`: EncryptedPort
- `m_ComponentBehaviour` when `ComponentBehaviour`: Behaviour, Component+(behaviour)
- `m_StructuredTextBehaviour` when `StructuredTextBehaviour`: StructuredTextBeh
- `m_InputOutputAutomata` when `InputOutputAutomata`: IOAutomaton, State, Transition, Guard
- `m_JavaExpression` when `JavaExpression`: JavaExpression
- `m_Autoconnect` when `Autoconnect`: Component+(innerAutoconnectStatements)
- `m_Replication` when `Replication`: Component+(replicationCondition)
