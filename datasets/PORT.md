# Published language product lines in HLPL format (corpus phase 1)

The 28 published language product lines (Capone-CS, Capone-pl, MERLIN, Merlin-A), ported to the
prototype's specification format: `family.hlpl` (modules and activations), `family.uvl` (feature model),
`base.ecore` (unconditional abstract syntax with `urn:hlpl:domain` annotations), and one
`ext_<module>.ecore` per module that adds classes or features. Phase 1 contains no notations and no
intentions. Each family's `PROVENANCE.md` lists the source, license, what was taken unchanged, and every
deviation with its reason.

Regenerate (deterministic) from the upstream copies in `<dataset>/upstream/`:

```
uv run python -m scripts.port_corpus  # from hybridlpl/analyzer
```

Checked by `tests/test_corpus_port.py` (every family loads, lifts, and its UVL model has the
source model's number of configurations).

Deviation kinds: `ocl` OCL invariants dropped; `operation` operations dropped; `opposite` eOpposite dropped;
`container-opposite` container side of a containment opposite dropped (e.g., `Place.net`);
`runtime-state` simulator runtime state removed (e.g., `Automaton.current`, `TokenChanger`);
`lower-bound` lower bound above 1 kept; `added-name` `name : EString [1..1]` added to a reference target;
`pulled-name` optional subclass names pulled up to a reference target, kept optional `[0..1]`;
`abstract-change`/`supertype-change`/`redefinition` module changes that HLPL cannot express (origin kept);
`cardinality-modifier` MERLIN cardinality modifier emulated by two mutually exclusive declarations of the
same feature; `modifier` MERLIN inheritance modifier not expressible (the source default is kept);
`enum-condition` data-type presence condition dropped;
`condition-conjunction` feature activation conjoined with its owner's condition; `derived` derived flags kept.

| Source | Family | Features | Classes | Modules | Configurations | Deviations | Status |
|---|---|---|---|---|---|---|---|
| Capone-CS | [StateMachines](D1-capone-cs/StateMachines/port/PROVENANCE.md) | 12 | 5 | 10 | 48 | abstract-change 2, added-name 1, runtime-state 1 | converted |
| Capone-CS | [PetriNets](D1-capone-cs/PetriNets/port/PROVENANCE.md) | 14 | 5 | 12 | 64 | added-name 1 | converted |
| Capone-CS | [Networking](D1-capone-cs/Networking/port/PROVENANCE.md) | 9 | 4 | 7 | 32 | added-name 1 | converted |
| Capone-CS | [Factories](D1-capone-cs/Factories/port/PROVENANCE.md) | 11 | 6 | 9 | 96 | none | converted |
| Capone-pl | [Automata](D2-capone-pl/Automata/port/PROVENANCE.md) | 16 | 9 | 15 | 1440 | added-name 3, ocl 6, operation 3, runtime-state 4 | converted |
| Capone-pl | [GPL](D2-capone-pl/GPL/port/PROVENANCE.md) | 9 | 3 | 7 | 16 | lower-bound 1, runtime-state 3 | converted |
| Capone-pl | [Networking](D2-capone-pl/Networking/port/PROVENANCE.md) | 9 | 4 | 7 | 24 | added-name 1 | converted |
| Capone-pl | [PetriNets](D2-capone-pl/PetriNets/port/PROVENANCE.md) | 14 | 5 | 12 | 64 | added-name 2, operation 6, runtime-state 8 | converted |
| Capone-pl | [StateMachines](D2-capone-pl/StateMachines/port/PROVENANCE.md) | 12 | 6 | 10 | 48 | abstract-change 3, added-name 1, runtime-state 2 | converted |
| MERLIN (TSE) | [Automata](D4-merlin-tse/Automata/port/PROVENANCE.md) | 20 | 6 | 7 | 2016 | added-name 1, lower-bound 1, ocl 7, operation 4 | converted |
| MERLIN (TSE) | [DDBBSchema](D4-merlin-tse/DDBBSchema/port/PROVENANCE.md) | 10 | 7 | 6 | 24 | enum-condition 1 | converted |
| MERLIN (TSE) | [GPL](D4-merlin-tse/GPL/port/PROVENANCE.md) | 38 | 16 | 22 | 840 | added-name 2, modifier 4, ocl 7 | converted |
| MERLIN (TSE) | [GraphAlgorithms](D4-merlin-tse/GraphAlgorithms/port/PROVENANCE.md) | 15 | 4 | 7 | 192 | cardinality-modifier 3, lower-bound 1, ocl 2, operation 2 | converted |
| MERLIN (TSE) | [ProcessModelling](D4-merlin-tse/ProcessModelling/port/PROVENANCE.md) | 18 | 11 | 7 | 960 | modifier 1, ocl 3, operation 1, pulled-name 1 | converted |
| MERLIN (TSE) | [RoleBasedModelling](D4-merlin-tse/RoleBasedModelling/port/PROVENANCE.md) | 48 | 39 | 22 | 32099328 | added-name 4, container-opposite 4, enum-condition 1, modifier 9, name-not-added 1 | converted |
| MERLIN (TSE) | [StateMachines](D4-merlin-tse/StateMachines/port/PROVENANCE.md) | 4 | 5 | 3 | 5 | added-name 1 | converted |
| MERLIN (TSE) | [RunningExample](D4-merlin-tse/RunningExample/port/PROVENANCE.md) | 8 | 4 | 4 | 16 | added-name 1, cardinality-modifier 2, container-opposite 3, modifier 1, ocl 4 | converted |
| MERLIN (examples) | [ComponentLang](D3-merlin-examples/ComponentLang/port/PROVENANCE.md) | 8 | 12 | 7 | 24 | added-name 2, ocl 5 | converted |
| MERLIN (examples) | [ECommerce](D3-merlin-examples/ECommerce/port/PROVENANCE.md) | 10 | 5 | 7 | 52 | added-name 3 | converted |
| MERLIN (examples) | [Graph](D3-merlin-examples/Graph/port/PROVENANCE.md) | 16 | 5 | 9 | 512 | cardinality-modifier 3, lower-bound 1, ocl 8, operation 2 | converted |
| MERLIN (examples) | [PetriNets](D3-merlin-examples/PetriNets/port/PROVENANCE.md) | 9 | 4 | 6 | 32 | added-name 1, container-opposite 2, ocl 2, operation 1 | converted |
| MERLIN (examples) | [PetriNetsSimple](D3-merlin-examples/PetriNetsSimple/port/PROVENANCE.md) | 6 | 4 | 4 | 8 | added-name 1, cardinality-modifier 2, container-opposite 3, modifier 1, ocl 4 | converted |
| Merlin-A | [ClassDiagrams](D5-merlin-a/ClassDiagrams/port/PROVENANCE.md) | 17 | 7 | 12 | 288 | lower-bound 1 | converted |
| Merlin-A | [Metamodelling](D5-merlin-a/Metamodelling/port/PROVENANCE.md) | 26 | 8 | 5 | 27648 | container-opposite 1, lower-bound 1, ocl 18, opposite 2, pulled-name 1 | converted |
| Merlin-A | [PetriNets](D5-merlin-a/PetriNets/port/PROVENANCE.md) | 14 | 7 | 11 | 256 | ocl 3 | converted |
| Merlin-A | [ProcessModelling](D5-merlin-a/ProcessModelling/port/PROVENANCE.md) | 21 | 11 | 11 | 1920 | ocl 3, operation 1, pulled-name 1 | converted |
| Merlin-A | [Relational](D5-merlin-a/Relational/port/PROVENANCE.md) | 16 | 8 | 11 | 576 | enum-condition 1, ocl 3 | converted |
| Merlin-A | [StateMachines](D5-merlin-a/StateMachines/port/PROVENANCE.md) | 21 | 16 | 15 | 12288 | ocl 3 | converted |
