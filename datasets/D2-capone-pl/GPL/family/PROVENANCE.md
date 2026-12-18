# GPL (Capone-pl) — provenance

- **Source:** J. de Lara, E. Guerra, P. Bottoni. Modular language product lines: concept, tool and analysis. Software and Systems Modeling 24:981-1010, 2025, https://doi.org/10.1007/s10270-024-01179-9
- **URL:** example projects of the Capone tool distributed with the paper (zip archives Automata, GPL, Networking, PetriNets, StateMachines; exact download URL not recorded in the local inventory)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/capone-pl/x_GPL/GPL/`
- **Files used:** `Graph.capone`, `Graph.ecore`, `Graph.xml`, `modules/Edges/Directed/Directed.capone`, `modules/Edges/Directed/Directed_Graph.ecore`, `modules/Edges/Edges.capone`, `modules/Edges/Edges.ecore`, `modules/Edges/Undirected/Undirected.capone`, `modules/Edges/Undirected/Undirected_Graph.ecore`, `modules/Edges/Weighted/Weighted.capone`, `modules/Edges/Weighted/Weighted_Graph.ecore`, `modules/Nodes/Hierarchy/Hierarchy.capone`, `modules/Nodes/Hierarchy/Hierarchy_Graph.ecore`, `modules/Nodes/Identified/Identified.capone`, `modules/Nodes/Identified/Identified_Graph.ecore`, `modules/Nodes/Nodes.capone`, `modules/Nodes/Nodes.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 9 features, 0 cross-tree constraints, 16 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the root module's metamodel (base.ecore)
- one module per Capone module, activated by the feature of the same name; classes new in a module are imported, features added to classes of the base or of an ancestor module are module extensions
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### Lower bounds above 1 kept (1)

- modules/Edges/Undirected/Undirected_Graph.ecore: `Edge.connections` keeps lower bound 2 [2..2] (the analysis relaxes it and reports it)

### Simulator runtime state removed (3)

- Graph.ecore: `Graph.visited : Visited [0..*]` removed: traversal record of the breadth-first traversal `BFTraversal.henshin`, which `Graph.capone` binds with the rules init, start, next (the Edges and Nodes modules extend `next`)
- Graph.ecore: class `Visited` (order : EInt [0..1], target : Node [1..1]) removed: a visited node and its visit order (`order`, `target`) recorded by `BFTraversal.henshin` (bound in `Graph.capone`)
- modules/Edges/Weighted/Weighted_Graph.ecore: `Graph.visitedWeight : EInt [0..1]` removed: weight accumulated by the traversal `modules/Edges/Weighted/Weighted_BFTraversal.henshin` (bound in `Weighted.capone`, extending `BFTraversal.henshin`'s next)

## Modules

- `Edges` when `Edges`: no additions
- `Directed` when `Directed`: Edge+(src, tar)
- `Undirected` when `Undirected`: Edge+(connections)
- `Weighted` when `Weighted`: Edge+(weight)
- `Nodes` when `Nodes`: no additions
- `Hierarchy` when `Hierarchy`: Node+(children)
- `Identified` when `Identified`: Node+(identifier)
