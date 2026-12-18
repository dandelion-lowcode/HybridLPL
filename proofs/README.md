# Proofs

Detailed proofs of the paper's theoretical core and their Lean 4 mechanization.

- [`blueprint/print/print.pdf`](blueprint/print/print.pdf): definitions and step-by-step proofs. The results
  keep the paper's numbers, titles, and wording. Source: [`blueprint/src/content.tex`](blueprint/src/content.tex).
- [`lean/HybridPLCore/`](lean/HybridPLCore/): the Lean development, with no `sorry` and only Lean's standard
  axioms ([`AXIOM_AUDIT.txt`](lean/AXIOM_AUDIT.txt); `lake build` prints the same axiom lines).

| Result | Main Lean declarations (namespace `HybridPLCore`) |
| --- | --- |
| Composition Equivalence and Order Independence | `specialize_checked_eq_direct`, `compose_order_independent`, `failure_perm`, `validComposition_unique` |
| Family-Based Correspondence | `symbolic_conflict_iff_failure`, `evalCheckedFamily_direct`, `eval_analyzeFamilySym_eq_analyzeProduct` |
| Exact Addressability | `exact_site_addressability`, `bounded_site_counterexample` |
| Semantic Soundness and Restricted Exactness | `checked_positive`, `checked_export_never_excludes`, `checked_exact`, `checked_weakest_restriction` |

The blueprint maps every definition and result, and lists where the Lean statements differ in
form from the paper.

```sh
cd lean && lake build                                        # needs elan; toolchain pinned in lean-toolchain
cd .. && uv run --project blueprint python blueprint/checkdecls.py   # every Lean name of the blueprint exists
```

To rebuild the blueprint (TeX Live): `cd blueprint/src && latexmk -pdf -outdir=../print print.tex`.
