# StateMachines (MERLIN (TSE)) — provenance

- **Source:** E. Guerra, J. de Lara, M. Chechik, R. Salay. Property Satisfiability Analysis for Product Lines of Modelling Languages. IEEE TSE 48(2):397-416, 2022
- **URL:** http://miso.es/tools/merlin/evaluation_tse (evaluation package of the paper)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/merlin-tse/StateMachines/`
- **Files used:** `model.xml`, `StateMachinePL.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 4 features, 1 cross-tree constraints, 5 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): EBigDecimal
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### Naming attributes added (1)

- added `State.name : EString [1..1]`, a key unique model-wide (base metamodel, Ecore iD); `State` is the target of a non-containment reference and has no name/id-like attribute

## Modules

- `m_Executable` when `Executable`: Initial, Final, FSM+(current)
- `m_Timed` when `Timed`: State+(time)
- `m_Hierarchical` when `Hierarchical`: State+(nested)
