# Results

The evaluation data behind every number, table, and figure of the paper. The files are kept exactly as the
runs wrote them.

| Folder | Content |
| --- | --- |
| `corpus/` | RQ1 and RQ2 on datasets D1–D6: one record per family (`families/`), aggregates (`per_source.csv`, `per_family.csv`), grammar compilation, the independent reference analysis (`reference.json`, `reference/`) |
| `rq1/` | specification reuse and editor operations |
| `rq2/` | per-configuration outcomes, property breakdowns, mutations, counterexample witnesses, the bounded-witness audit (`semantic_fragment/`) |
| `rq3/` | scalability measurements and benchmark definitions |
| `figures/` | the generated table bodies and plots of the paper |
| `screenshots/` | Figure 10 |
| `logs/` | run logs, progress files, and `environment.json` |

Family records above 50 MB are stored gzip-compressed (`*.json.gz`).

## Tables and figures

| Paper | Data | File |
| --- | --- | --- |
| Table 1, datasets | `corpus/per_source.csv` (`families`, `avg_source_features`, `avg_classes`) | — (written by hand) |
| Table 2, RQ1 reuse | `corpus/per_source.csv` | `figures/reuse.tex` |
| Table 3, RQ2 effectiveness | `corpus/per_source.csv` | `figures/effectiveness.tex` |
| Figure 10, workbench and editor | `screenshots/figure10/` | `screenshots/figure10/` (`bun run figure10` in `hybridlpl/workbench`) |
| Figure 11, violated properties | `corpus/per_source.csv` | `figures/properties.pdf` |
| Figure 12, scalability | `rq3/summary_measurements.csv`, `rq3/published_selection.json` | `figures/scalability.pdf` |

## Running example

From `corpus/families/constructed__sm_example.json`:

| Paper | Value | Field |
| --- | --- | --- |
| valid configurations | 92 | `valid_configurations` |
| compatible | 34 | `outcomes.COMPATIBLE` |
| yield no variant | 12 | `ill_formed` |
| cannot reference states with spaces | 10 | `failing_properties.addressability` |
| lack a notation for states or transitions | 20 | counted from `groups`, weighted by `configurations` |
| mishandle the guard | 16 | 46 − 20 − 10 (46 = 80 well-formed − 34 compatible) |

## RQ3 runs that did not complete

The exhaustive analysis of `corpus:merlin-a/StateMachines` is `timed_out` at its 900 s budget in
`rq3/run_status.json`. The exhaustive analysis of `corpus:merlin-tse/RoleBasedModelling` (attempted on 2026-12-13
under the same budget) is `failed` with no output. Figure 12 draws both at the budget.

## Environment

The paper's hardware (Windows 11 x64, Intel Core i7-1255U, 16 GB RAM) is recorded in `logs/environment.json`.
That file was written on 2026-12-06 and lists Python 3.11.9 and z3-solver 4.14.1. The reported runs (2026-12-12 and
2026-12-13) used Python 3.15.3 and z3-solver 5.5.0, the versions of the lock files.

## Paths inside the data

The files were written before the repository took its current layout, so the paths recorded inside them
use the earlier one:

| Recorded path | Current location |
| --- | --- |
| `results/ecmfa2027/…` | `results/…` |
| `e2e_lpl/results/semantic_fragment/` | `results/rq2/semantic_fragment/` |
| `e2e_lpl/results/corpus_reference/` | `results/corpus/reference/` |
| `e2e_lpl/results/<family>_manifest.json` and constraints | `hybridlpl/analyzer/generated-products/` |
| `e2e_lpl/generated-products-v9/` | `hybridlpl/analyzer/generated-products/` |
| `e2e_lpl/examples/<family>/` | `datasets/D6-constructed/<family>/` (or `hybridlpl/analyzer/tests/families/`) |
| `e2e_lpl/corpus/upstream/<repository>/` | `datasets/<dataset>/upstream/<repository>/` |
| `e2e_lpl/corpus/<source>/<family>/` | `datasets/<dataset>/<family>/port/` |
| `e2e_lpl/corpus-notations/<source>/<family>/` | `datasets/<dataset>/<family>/family/` |
| `e2e_lpl/corpus-adapted/<source>/<family>/` | `datasets/<dataset>/<family>/adapted/` |
| `e2e_lpl/workbench/` (`run_e2e_v12.ts`) | `hybridlpl/workbench/` (`run_e2e_editors.ts`) |
| `e2e_lpl/` (other code), `tests/test_v<N>_<name>.py` | `hybridlpl/analyzer/`, `tests/test_<name>.py` |
| `e2e_lpl/scripts/benchmark_scalability_v9.py` | `hybridlpl/analyzer/scripts/benchmark_scalability.py` |
| `formal/HybridPLCore/`, `formal/blueprint/` | `proofs/lean/HybridPLCore/`, `proofs/blueprint/` |

Sources map to datasets as `capone-cs` → `D1-capone-cs`, `capone-pl` → `D2-capone-pl`, `merlin-examples` →
`D3-merlin-examples`, `merlin-tse` → `D4-merlin-tse`, `merlin-a` → `D5-merlin-a`, and `constructed` →
`D6-constructed`.
