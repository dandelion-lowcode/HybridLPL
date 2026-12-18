# Relational (Merlin-A) — provenance

- **Source:** J. de Lara, E. Guerra. Adaptive Modelling Languages: Abstract Syntax and Model Migration
- **URL:** https://github.com/jdelara/merlin-a (example projects)
- **License:** MIT (per the repository; the license file is not part of the downloaded example archives)
- **Upstream copy:** `corpus/upstream/merlin-a/x_adaptive_relational/`
- **Files used:** `AdaptiveRelationalSchemas/model.xml`, `AdaptiveRelationalSchemas/AdaptiveRelationalDDBB.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 16 features, 1 cross-tree constraints, 576 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): BasicType (enum), EBoolean
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### OCL invariants dropped (3)

- AdaptiveRelationalDDBB.ecore: OCL invariants of `Table` dropped: validPK
- AdaptiveRelationalDDBB.ecore: presence condition of the OCL invariant of `Table` dropped with the invariant (validPK: Primary)
- AdaptiveRelationalDDBB.ecore: OCL invariants of `ForeignKey` dropped: hasPrimaryKey

### Presence conditions of data types dropped (1)

- AdaptiveRelationalDDBB.ecore: presence condition `Closed` of EEnum `BasicType` dropped; it stays in the base metamodel (data types have no instances; attributes using it carry their own conditions)

## Modules

- `m_Indices` when `Indices`: Index, Schema+(indices)
- `m_Foreign` when `Foreign`: ForeignKey, Table+(foreignKeys)
- `m_Content` when `Content`: Record, RecordElement, Table+(content)
- `m_OpenObject` when `OpenObject`: Type, Schema+(types), Column+(type)
- `m_Primary` when `Primary`: Table+(keyColumns)
- `m_OpenSimple` when `OpenSimple`: Column+(stype)
- `m_Closed` when `Closed`: Column+(ctype)
- `m_NotNullSupport` when `NotNullSupport`: Column+(canBeNull)
- `m_UniqueSupport` when `UniqueSupport`: Column+(isUnique)
- `m_DefaultValueSupport` when `DefaultValueSupport`: Column+(default)
- `m_AutoIncrementSupport` when `AutoIncrementSupport`: Column+(autoIncrement)
