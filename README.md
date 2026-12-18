<div align="center">

<img src=".github/assets/icon.svg" alt="HybridLPL icon" width="96">

# HybridLPL

*Family-based compatibility analysis of product lines of hybrid graphical and textual modeling languages*

[![CI](https://github.com/dandelion-lowcode/HybridLPL/actions/workflows/ci.yml/badge.svg)](https://github.com/dandelion-lowcode/HybridLPL/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE.md)
![Python 3.15](https://img.shields.io/badge/python-3.15-blue.svg)
![Bun](https://img.shields.io/badge/bun-1.x-black.svg)
![Lean 4](https://img.shields.io/badge/lean-4.36-purple.svg)

[Overview](#overview) • [Getting started](#getting-started) • [Usage](#usage) • [Reproducing the evaluation](#reproducing-the-evaluation) • [Repository layout](#repository-layout)

</div>

## Overview

A *hybrid language product line* defines a family of modeling languages that combine graphical and textual
notations over a shared abstract syntax. A feature model selects language modules: abstract syntax (Ecore),
graphical and textual syntax (Langium grammars), syntax bindings, design intentions, and refinements.

HybridLPL analyzes the whole family without enumerating its products:

- **Compatibility analysis.** It decides which configurations yield a *compatible* product, one that satisfies
  representational coverage, initialization adequacy, and reference-site addressability.
- **Derived constraints.** It exports the result as constraints that augment the feature model.
- **Counterexamples.** For an incompatible configuration, it shows a validated counterexample model.
- **Editor generation.** It generates a synchronized graphical and textual editor for a compatible product.

This repository contains the implementation, the evaluation, and the detailed proofs of the theoretical core
of the paper *Family-Based Compatibility Analysis of Product Lines for Hybrid Modeling Languages* (Francisco
Martínez-Lasaca), submitted to ECMFA 2027.

## Getting started

Requirements: [uv](https://docs.astral.sh/uv/) with Python 3.15, [Bun](https://bun.sh/), and, for the proofs,
[elan](https://github.com/leanprover/elan). Exact versions are in the lock files.

```sh
cd hybridlpl/analyzer && uv sync
cd ../workbench && bun install
cd ../../evaluation && uv sync
```

## Usage

### Workbench

```sh
cd hybridlpl/workbench
bun run start        # then open http://127.0.0.1:4400
```

It opens on the running example. Its tabs show the feature graph, the UVL model with the derived constraints,
and all configurations. For an incompatible configuration, the right panel shows the problems, a
counterexample, and a repair. **Open synchronized editor** opens the generated editor of a compatible one.

> [!TIP]
> `bun run offline` builds a single self-contained HTML file of the running example's editor, which opens
> without a server.

### Command line

From `hybridlpl/analyzer`:

```sh
uv run python -m scripts.hlpl check   ../../datasets/D6-constructed/sm_example/family.hlpl
uv run python -m scripts.hlpl analyze ../../datasets/D6-constructed/sm_example/family.hlpl --out out/sm
uv run python -m scripts.hlpl derive  ../../datasets/D6-constructed/sm_example/family.hlpl --config cfg.json --out out/p --generate
```

`analyze` writes the outcome formulas and the derived constraints; `derive` builds one product and, with
`--generate`, its editor.

### Tests

```sh
cd hybridlpl/analyzer && uv run pytest     # specification, composition, analysis, generation
cd evaluation && uv run pytest             # evaluation code and stored data
cd hybridlpl/workbench && bun run typecheck && bun run test
cd hybridlpl/workbench && bun run browser  # generated editors in the browser
cd proofs/lean && lake build               # Lean proofs
```

## Reproducing the evaluation

```sh
cd evaluation
uv run corpus      # every family of datasets D1–D6
uv run rq1         # specification reuse
uv run rq2         # effectiveness, derived constraints, focused examples
uv run rq3         # scalability
```

Every step writes to [`results/`](results/);
[`results/README.md`](results/README.md) maps each table and figure to its data. The workbench screenshots are captured with `bun run figure10` in
`hybridlpl/workbench`.

> [!IMPORTANT]
> RQ3 measures run times and takes about an hour. Run it on an idle machine, or use `uv run rq3 --quick` for a
> smoke test.

## Repository layout

| Folder | Content |
| --- | --- |
| [`hybridlpl/analyzer/`](hybridlpl/analyzer/) | specification format, composition, analyses, editor generation (Python) |
| [`hybridlpl/workbench/`](hybridlpl/workbench/) | configurator and generated editors (TypeScript) |
| [`datasets/`](datasets/) | the 28 published families (D1–D5) and 8 constructed ones (D6) |
| [`evaluation/`](evaluation/) | RQ1–RQ3 and the paper's tables and plots |
| [`results/`](results/) | the data behind every number, table, and figure |
| [`proofs/`](proofs/) | detailed proofs ([`print.pdf`](proofs/blueprint/print/print.pdf)) and their Lean 4 mechanization |

The running example of the paper is [`datasets/D6-constructed/sm_example/`](datasets/D6-constructed/sm_example/).

The proofs are about the formal model of the paper. The Python implementation is checked against that
model by tests and by agreement on the datasets; it is not itself verified.
