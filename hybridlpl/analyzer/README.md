# Analyzer

The Python side of HybridLPL: the `.hlpl` specification format, composition and derivation, the product and
family-based (symbolic) analyses, and editor generation.

| Folder | Content |
| --- | --- |
| `authoring/` | `.hlpl` parser, UVL and Langium importers |
| `composition/` | direct derivation, the lifted (150 %) model, product materialization |
| `analysis/` | capabilities, product analyzer, symbolic analyzer, constraint export, witness validation |
| `generators/` | editor descriptors and Langium grammars of a derived product |
| `models/`, `metamodels/` | Ecore registry and the canonical meta-models |
| `scripts/` | `hlpl` command line, corpus port, notation generator, workbench export |
| `generated-products/` | exported editor bundles read by the workbench |
| `tests/` | tests; `tests/families/` holds families used only by tests |

```sh
uv sync
uv run pytest                      # about 4 minutes
HLPL_SLOW_TESTS=1 uv run pytest    # also the 28 published families end to end and the analyzer agreement (hours)
uv run python -m scripts.hlpl analyze ../../datasets/D6-constructed/sm_example/family.hlpl --out out/sm
```
