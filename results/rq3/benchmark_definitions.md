# RQ3 Benchmark Definitions (frozen before the final runs)

RQ3 asks how the cost of family-level compatibility analysis evolves with the size and variability of
a language family. Everything below was fixed before the final measurements.

## Benchmark families

Both families are the existing parametric benchmarks (`scripts/benchmark_scalability_v9.py`), unchanged.

- **ParametricHybrid(k)**: `k/2` independent pairs of a domain feature `D_j` and a representation
  feature `R_j`. Pair `j` needs a representation whenever its domain feature is selected. Compatible
  products: `3^(k/2)`.
- **SharedCoupledHybrid(k)**: `k-2` item reference modules share one target class, one uniqueness
  invariant, an identifier restriction, and a quoted-reference replacement. Compatible products:
  `3 * 2^(k-2) + 1`.

Neither family has cross-tree constraints, so the number of valid configurations is `2^k`. The
number is nevertheless taken from the feature model (model counting), not assumed, and recorded.

## Compared tasks and their end-to-end definitions

| Task | Stages included |
| --- | --- |
| **Symbolic analysis** | load, lift, capability extraction, obligation construction, solve |
| **Symbolic analysis with export** | the above plus constraint export |
| **Exhaustive analysis** | load, enumeration of valid configurations, grouping of the configurations by derived product, then per group: product derivation and product analysis (amendment 2026-12-10) |

`load` is identical in both: construction of the feature model (including its Z3 encoding) and of the
language-family models, measured as one stage. Editor generation is excluded from every task. Export
is never included in the symbolic figure unless the task is explicitly "with export". Speedups are
ratios of medians of the end-to-end figures and are reported only when both tasks completed for the
same instance.

## Measured stages

`load`, `lift`, `capabilities`, `obligations`, `solve`, `export`, `enumerate`, `group`, `derive` (summed over
all groups), `analyze` (summed over all groups). Raw measurements record the stage of
every repetition, so reviewers can recompute any end-to-end figure.

## Sizes

- ParametricHybrid: k = 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24.
- SharedCoupledHybrid: k = 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24.
- Exhaustive analysis is attempted for k <= 14; larger sizes are `not attempted`.
- Symbolic analysis and export are attempted for every size.

## Methodology

- One fresh process per (family, k, task); a monotonic high-resolution clock (`time.perf_counter`).
- Symbolic and export: 2 warm-up runs, then at least 10 measured repetitions.
- Exhaustive: 1 warm-up run, then 5 measured repetitions if the first measured run took less than
  2 s, 3 if it took less than 30 s, and 1 otherwise (a single run is reported without a spread).
- Statistics: median and interquartile range (Python `statistics.quantiles`, `n=4`, exclusive
  method) over the measured repetitions; the number of repetitions is always recorded.
- Timeouts per process, fixed in advance: symbolic 600 s, export 300 s, exhaustive 900 s. A process
  that exceeds the limit is killed and recorded as `timed_out`; its point is never plotted as zero,
  and nothing is extrapolated.
- Statuses: `completed`, `timed_out`, `failed`, `not_attempted`.
- Correctness is verified separately from timing: for every size the symbolic compatible-outcome
  formula is proved equivalent to an independently written Boolean oracle with Z3, and for sizes with
  exhaustive analysis both analyzers are compared on every configuration.

## Resources

- Peak resident set size (working set) of a dedicated process that runs the symbolic pipeline once,
  reported together with the baseline resident set size after imports; the difference is the
  pipeline's peak increment. Python heap (`tracemalloc`) is recorded separately and is not total
  memory; native Z3 allocations are included in the resident set size but not in the heap figure.
- Solver limits: Z3 default configuration; no per-query timeout; `unknown` is an error.

## Formula, export, and size statistics (per instance)

Number of obligations; Boolean variables occurring in the outcome formulas; outcome-formula size as a
tree (with repetition) and as a shared DAG; number of Z3 calls; exported clauses and literals;
whether export completed; whether the exported clauses are proved equivalent to the intended
constraint (attempted when export completed, with a 120 s limit).

Language-definition size of each instance (same units as the RQ1 counting policy): modules,
features, classes, attributes, references, mappings, productions, production calls, reference sites,
design intentions.

## Limits

The two families are synthetic and exercise specific dependency structures. Timing curves do not
establish polynomial or exponential complexity. Exported clause sets are locally minimal, not
globally minimal, and their number can itself grow quickly. The load stage combines feature-model and
language-family construction. No experiment varies language-definition size independently of the
number of features.

## Amendment (2026-12-10): grouped exhaustive baseline and published families

Decided with the dataset decisions (`scratchpad/DATASET_decisions.md`, D5) before the rerun.

- **Grouped exhaustive baseline.** The exhaustive task groups the enumerated configurations by derived
  product and derives and analyzes one product per group. The group key is the set of active modules: a
  derived product depends on the configuration only through that set (`derive_product_direct` evaluates the
  module activations and nothing else), so configurations with equal sets have equal products. The grouping
  is a measured stage (`group`) inside the end-to-end figure; the oracle comparison assigns each group's
  outcome to all of its configurations.
- **Published families.** After the parametric benchmarks, the published families with the most distinct
  derived products (active module sets, from `results/ecmfa2027/corpus/families/`; the three largest among
  the enumerated families) are measured with the symbolic, export, exhaustive, and memory tasks, under the
  same budgets and repetition rules, as one instance each (`--family corpus:<source>/<label>`; selection in
  `rq3/published_selection.json`). MERLIN-TSE RoleBasedModelling (320,993,280 configurations) is measured
  with the symbolic and export tasks only. A published family has no independent Boolean oracle.

## Amendment (2026-12-12): size sweep with stop rules

Replaces the fixed sizes, the per-process timeouts, and the symbolic repetition count above.

- **Sizes.** k = 1, 2, 3, ...; a benchmark is measured at k only when its feature model has exactly k
  features (ParametricHybrid: even k >= 2, since its features come in pairs; SharedCoupledHybrid: k >= 4).
- **Budget per run.** A run is one end-to-end analysis (warm-ups included). A worker reports every finished
  run; it is killed, and recorded as `timed_out`, when one run exceeds its budget (the first run's budget
  includes the process start): exhaustive 900 s,
  every other task 600 s.
- **Exhaustive stop.** Once an exhaustive analysis of either benchmark reaches 15 minutes (900 s), the
  exhaustive analysis is not attempted for any larger k (`not_attempted`).
- **Symbolic stop.** The sweep ends at the first k where a symbolic analysis (with or without export) of
  either benchmark reaches 100 s (median end-to-end time, or a timed-out run). That k is measured and
  reported as is; no larger k is measured. A safeguard ends the sweep at k = 200.
- **Symbolic repetitions.** 2 warm-up runs, then 10 measured repetitions if the first measured run took
  less than 10 s, and 3 otherwise.
- `run_status.json` records why the sweep ended (`sweep`: last k, last k with exhaustive analysis, reason).
- **Fast run (2026-12-12).** For speed, the current run uses lower stop thresholds: exhaustive 10 s and
  symbolic 1 s (`EXHAUSTIVE_STOP_SECONDS`, `SYMBOLIC_STOP_SECONDS` in `evaluation/rq3_scalability.py`);
  the budgets per run are unchanged.

## Amendment (2026-12-12, later): size grid and stop thresholds

Replaces the sizes, the stop thresholds, and the fast run of the previous amendment; budgets per run and
repetition rules are unchanged. Reason: under the planned thresholds (exhaustive 900 s, symbolic 100 s) at
every k, the sweep was estimated at 10 to 15 hours, and the symbolic stop would not be reached before the
safeguard (export time grows about with k^2: 1.04 s at k = 24, so 100 s near k = 235).

- **Sizes.** k = 1, 2, ..., 24, then powers of two and their halfway points: 32, 48, 64, 96, 128, 192, ...
  (`sizes` in `evaluation/rq3_scalability.py`); a benchmark is measured at k only when its feature model has
  exactly k features, as before.
- **Exhaustive stop.** Once an exhaustive analysis of either benchmark reaches 60 s, the exhaustive analysis
  is not attempted for any larger k.
- **Symbolic stop.** The sweep ends at the first size where a symbolic analysis (with or without export) of
  either benchmark reaches 10 s; that size is measured and reported. Safeguard: k = 1024.
- `run_status.json` records both thresholds in `sweep` (`exhaustive_stop_seconds`, `symbolic_stop_seconds`).
- Expected duration: about 45 minutes.
