# DDBBSchema (MERLIN (TSE)) — provenance

- **Source:** E. Guerra, J. de Lara, M. Chechik, R. Salay. Property Satisfiability Analysis for Product Lines of Modelling Languages. IEEE TSE 48(2):397-416, 2022
- **URL:** http://miso.es/tools/merlin/evaluation_tse (evaluation package of the paper)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/merlin-tse/DDBBSchema/`
- **Files used:** `model.xml`, `RelationalDDBB.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 10 features, 0 cross-tree constraints, 24 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): BasicType (enum)
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### Presence conditions of data types dropped (1)

- RelationalDDBB.ecore: presence condition `Closed` of EEnum `BasicType` dropped; it stays in the base metamodel (data types have no instances; attributes using it carry their own conditions)

## Modules

- `m_Foreign` when `Foreign`: ForeignKey, Table+(foreignKeys)
- `m_Content` when `Content`: Record, RecordElement, Table+(content)
- `m_OpenObject` when `OpenObject`: Type, Schema+(types), Column+(type)
- `m_Primary` when `Primary`: Table+(keyColumns)
- `m_OpenSimple` when `OpenSimple`: Column+(stype)
- `m_Closed` when `Closed`: Column+(ctype)
