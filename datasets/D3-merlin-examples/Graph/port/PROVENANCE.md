# Graph (MERLIN (examples)) — provenance

- **Source:** E. Guerra, J. de Lara, M. Chechik, R. Salay. Property Satisfiability Analysis for Product Lines of Modelling Languages. IEEE TSE 48(2):397-416, 2022 (tool examples)
- **URL:** http://miso.es/tools/merlin (example projects of the MERLIN tool)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/merlin-examples/x_graph/`
- **Files used:** `Graphs/model.xml`, `Graphs/Graphs.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 16 features, 0 cross-tree constraints, 512 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### OCL invariants dropped (8)

- Graphs.ecore: OCL invariants of `Graph` dropped: isAcyclic, isClique, isTree
- Graphs.ecore: presence condition of the OCL invariant of `Graph` dropped with the invariant (isAcyclic: Acyclic)
- Graphs.ecore: presence condition of the OCL invariant of `Graph` dropped with the invariant (isClique: Clique)
- Graphs.ecore: presence condition of the OCL invariant of `Graph` dropped with the invariant (isTree: Tree)
- Graphs.ecore: OCL invariants of `Node` dropped: always
- Graphs.ecore: OCL invariants of `Edge` dropped: isMultiGraphDirected, isMultiGraphUndirected
- Graphs.ecore: presence condition of the OCL invariant of `Edge` dropped with the invariant (isMultiGraphDirected: (not MultiGraph) and Directed)
- Graphs.ecore: presence condition of the OCL invariant of `Edge` dropped with the invariant (isMultiGraphUndirected: (not MultiGraph) and Undirected)

### Operations dropped (2)

- Graphs.ecore: operation `Node.outputs()` dropped (OCL body / behaviour)
- Graphs.ecore: operation `Node.inputs()` dropped (OCL body / behaviour)

### Lower bounds above 1 kept (1)

- Graphs.ecore: `Edge.ends` keeps lower bound 2 [2..2] (the analysis relaxes it and reports it)

### Cardinality modifiers emulated by exclusive declarations (3)

- Graphs.ecore: modifier on `Edge.src` (condition=Hyperedges, max=*) emulated by two mutually exclusive declarations of `Edge.src`: [1..1] (source) when `Directed & !Hyperedges`, [1..*] (modified) when `Directed & Hyperedges`; identity is resolved per configuration
- Graphs.ecore: modifier on `Edge.tar` (condition=Hyperedges, max=*) emulated by two mutually exclusive declarations of `Edge.tar`: [1..1] (source) when `Directed & !Hyperedges`, [1..*] (modified) when `Directed & Hyperedges`; identity is resolved per configuration
- Graphs.ecore: modifier on `Edge.ends` (condition=Hyperedges, max=*) emulated by two mutually exclusive declarations of `Edge.ends`: [2..2] (source) when `Undirected & !Hyperedges`, [2..*] (modified) when `Undirected & Hyperedges`; identity is resolved per configuration

## Modules

- `m_Hierarchy` when `Hierarchy`: CompositeNode
- `m_c1` when `EAttributed | NAttributed`: Attribute
- `m_Identified` when `Identified`: Node+(name)
- `m_NAttributed` when `NAttributed`: Node+(attribs)
- `m_EAttributed` when `EAttributed`: Edge+(attribs)
- `m_c2` when `Directed & !Hyperedges`: Edge+(src, tar)
- `m_c3` when `Directed & Hyperedges`: Edge+(src, tar)
- `m_c4` when `Undirected & !Hyperedges`: Edge+(ends)
- `m_c5` when `Undirected & Hyperedges`: Edge+(ends)
