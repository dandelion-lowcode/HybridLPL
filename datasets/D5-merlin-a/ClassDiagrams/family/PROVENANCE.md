# ClassDiagrams (Merlin-A) — provenance

- **Source:** J. de Lara, E. Guerra. Adaptive Modelling Languages: Abstract Syntax and Model Migration
- **URL:** https://github.com/jdelara/merlin-a (example projects)
- **License:** MIT (per the repository; the license file is not part of the downloaded example archives)
- **Upstream copy:** `corpus/upstream/merlin-a/x_adaptive_class_diagrams/`
- **Files used:** `AdaptiveClassDiagrams/model.xml`, `AdaptiveClassDiagrams/AdaptiveClassDiagrams.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 17 features, 1 cross-tree constraints, 288 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): EBoolean, EBooleanObject
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### Lower bounds above 1 kept (1)

- AdaptiveClassDiagrams.ecore: `Association.roles` keeps lower bound 2 [2..2] (the analysis relaxes it and reports it)

### Notes (presence-condition consistency of the source, not changed) (1)

- type `Method` of `Association.methods` may be absent when the feature is present (source presence conditions kept as is)

## Modules

- `m_c1` when `Methods | Interfaces`: Method
- `m_Interfaces` when `Interfaces`: Interface, ClassDiagram+(interfaces), Class+(realizes)
- `m_FullAssoc` when `FullAssoc`: Association, ClassDiagram+(assocs)
- `m_Multi` when `Multi`: Class+(parents)
- `m_Single` when `Single`: Class+(parent)
- `m_c2` when `false`: Class+(iface)
- `m_Methods` when `Methods`: Class+(methods)
- `m_Ref` when `Ref`: Class+(references)
- `m_Navig` when `Navig`: Role+(navig)
- `m_Comp` when `Comp`: Role+(isComp)
- `m_Aggr` when `Aggr`: Role+(isAggr)
- `m_Card` when `Card`: Role+(min, max)
