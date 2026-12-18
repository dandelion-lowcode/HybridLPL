# Datasets

The language product lines of the evaluation.

| Dataset | Source | Topics | Families |
| --- | --- | --- | --- |
| `D1-capone-cs` | Capone-CS | state machines, Petri nets, networks, factories | 4 |
| `D2-capone-pl` | Capone | automata, graphs, networks, Petri nets, state machines | 5 |
| `D3-merlin-examples` | MERLIN (examples) | components, e-commerce, graphs, Petri nets | 5 |
| `D4-merlin-tse` | MERLIN (TSE) | automata, database schemas, graphs, graph algorithms, processes, roles, state machines | 8 |
| `D5-merlin-a` | Merlin-A | class diagrams, meta-modeling, Petri nets, processes, relational schemas, state machines | 6 |
| `D6-constructed` | this paper, including the running example `sm_example` | state machines, project workloads, workflows | 8 |

Each published family (D1–D5) has up to three layers:

- `port/`: abstract syntax, feature model, and modules ported from the original artifacts in the dataset's
  `upstream/` folder (`scripts/port_corpus.py`; [`PORT.md`](PORT.md) lists every family and deviation).
- `family/`: the evaluated family, with generated or hand-adapted notations
  (`scripts/generate_notations.py`; [`NOTATIONS.md`](NOTATIONS.md) lists the rules).
- `adapted/`: hand-written notations, where a family has them.

Both scripts are in `hybridlpl/analyzer` and are deterministic; the tests check that their output matches the
files here.
