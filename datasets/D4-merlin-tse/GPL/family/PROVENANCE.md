# GPL (MERLIN (TSE)) — provenance

- **Source:** E. Guerra, J. de Lara, M. Chechik, R. Salay. Property Satisfiability Analysis for Product Lines of Modelling Languages. IEEE TSE 48(2):397-416, 2022
- **URL:** http://miso.es/tools/merlin/evaluation_tse (evaluation package of the paper)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/merlin-tse/GPL/`
- **Files used:** `model.xml`, `GPL.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 38 features, 16 cross-tree constraints, 840 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): EBoolean, EBooleanObject
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### OCL invariants dropped (7)

- GPL.ecore: OCL invariants of `Vertex` dropped: validColor
- GPL.ecore: presence condition of the OCL invariant of `Vertex` dropped with the invariant (validColor: Cycle)
- GPL.ecore: OCL invariants of `RegionWorkSpace` dropped: counterValue
- GPL.ecore: OCL invariants of `CycleWorkSpace` dropped: colorValues
- GPL.ecore: OCL invariants of `NumberWorkSpace` dropped: counterValue
- GPL.ecore: OCL invariants of `FinishTimeWorkSpace` dropped: counterValue
- GPL.ecore: OCL invariants of `WorkSpaceTranspose` dropped: counterValue

### Naming attributes added (2)

- added `Neighbor.name : EString [1..1]`, a key unique model-wide (module `m_c5`, Ecore iD in `ext_m_c5.ecore`); `Neighbor` is the target of a non-containment reference and has no name/id-like attribute
- added `Graph.name : EString [1..1]`, a key unique model-wide (module `m_c3`, Ecore iD in `ext_m_c3.ecore`); `Graph` is the target of a non-containment reference and has no name/id-like attribute

### Inheritance modifiers kept at the source default (4)

- GPL.ecore: conditional inheritance modifier on class `Vertex` (condition=DirectedOnlyVertices or UndirectedOnlyVertices, extend=EdgeIfc NeighborIfc) not expressible; the supertypes as declared in the source file (the source default) are kept
- GPL.ecore: conditional inheritance modifier on class `Neighbor` (condition=DirectedWithNeighbors or UndirectedWithNeighbors, extend=EdgeIfc NeighborIfc) not expressible; the supertypes as declared in the source file (the source default) are kept
- GPL.ecore: conditional inheritance modifier on class `Neighbor` (condition=UndirectedWithEdges, extend=NeighborIfc) not expressible; the supertypes as declared in the source file (the source default) are kept
- GPL.ecore: conditional inheritance modifier on class `Edge` (condition=WeightedWithEdges, reduce=Neighbor EdgeIfc) not expressible; the supertypes as declared in the source file (the source default) are kept

### Notes (presence-condition consistency of the source, not changed) (1)

- supertype `Neighbor` of `Edge` may be absent when `Edge` is present (source presence conditions kept as is)

## Modules

- `m_c1` when `Base | WeightedOnlyVertices | WeightedWithEdges | WeightedWithNeighbors`: EdgeIfc
- `m_Base` when `Base`: EdgeIter, NeighborIfc, VertexIter
- `m_c2` when `BFS | Connected | Cycle | DFS | DirectedWithEdges | DirectedWithNeighbors | MSTKruskal | MSTPrim | Number | StronglyConnected | UndirectedOnlyVertices | UndirectedWithEdges | UndirectedWithNeighbors | WeightedOnlyVertices | WeightedWithNeighbors`: Vertex
- `m_c3` when `BFS | Connected | Cycle | DFS | DirectedOnlyVertices | DirectedWithEdges | DirectedWithNeighbors | MSTKruskal | MSTPrim | Number | StronglyConnected | Transpose | UndirectedOnlyVertices | UndirectedWithEdges | UndirectedWithNeighbors | WeightedOnlyVertices | WeightedWithNeighbors`: Graph
- `m_BFS` when `BFS`: GlobalVarsWrapper
- `m_c4` when `BFS | DFS`: WorkSpace, Vertex+(visited)
- `m_Connected` when `Connected`: RegionWorkSpace, Vertex+(componentNumber)
- `m_Cycle` when `Cycle`: CycleWorkSpace, Vertex+(VertexCycle, VertexColor)
- `m_c5` when `DirectedWithEdges | DirectedWithNeighbors | UndirectedWithEdges | UndirectedWithNeighbors | WeightedWithNeighbors`: Neighbor
- `m_c6` when `DirectedWithEdges | UndirectedWithEdges | WeightedWithEdges`: Edge
- `m_Number` when `Number`: NumberWorkSpace, Vertex+(VertexNumber)
- `m_StronglyConnected` when `StronglyConnected`: FinishTimeWorkSpace, WorkSpaceTranspose, Vertex+(finishTime, strongComponentNumber)
- `m_TestProg` when `TestProg`: Main
- `m_c7` when `DirectedOnlyVertices | UndirectedOnlyVertices`: Vertex+(adjacentVertices)
- `m_c8` when `DirectedOnlyVertices | DirectedWithEdges | DirectedWithNeighbors | UndirectedOnlyVertices | UndirectedWithEdges | UndirectedWithNeighbors`: Vertex+(name), Graph+(vertices, isDirected)
- `m_c9` when `DirectedWithEdges | UndirectedWithEdges`: Vertex+(neighbors), Graph+(edges), Neighbor+(end, edge), Edge+(start)
- `m_c10` when `DirectedWithNeighbors | UndirectedWithNeighbors`: Vertex+(adjacentNeighbors), Neighbor+(neighbor)
- `m_MSTKruskal` when `MSTKruskal`: Vertex+(representative, members)
- `m_MSTPrim` when `MSTPrim`: Vertex+(pred, akey)
- `m_WeightedOnlyVertices` when `WeightedOnlyVertices`: Vertex+(weightsList)
- `m_WeightedWithNeighbors` when `WeightedWithNeighbors`: Neighbor+(weight)
- `m_WeightedWithEdges` when `WeightedWithEdges`: Edge+(weight)
