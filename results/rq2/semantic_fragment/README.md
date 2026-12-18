# Corpus applicability and bounded witness audit

Run from the repository root with the installed e2e environment.

```powershell
impl/e2e_lpl/.venv/Scripts/python.exe impl/e2e_lpl/scripts/audit_semantic_fragment.py
```

The script uses the existing Ecore loader, UVL enumerator, direct composer, and prototype product analyzer. It emits `Corpus.lean` containing explicit mathematical language values and evaluates the existing core checkers through `lake env lean --run`. `products.json` records every configuration, projected language, prototype diagnostics, core outcome, and finite witness object graph. `summary.json` aggregates the measurements. `execution.log` contains the evaluator's output. No timed scalability measurements are changed by this audit.

## Projection and interpretation

Class names are qualified locally by the family. Feature identifiers include their owning class to preserve distinct same-named features. The adapter maps distinct Ecore class and feature identities, concrete/abstract flags, mandatory presence, containment and singleton bounds, scalar typed cross-references, explicit `defaultValueLiteral`, EString/EInt domains, active lexical restrictions, and root-scoped UniqueNameConstraint declarations. Ecore's collection-element `unique` flag is not an attribute key. Unknown semantic constraints, inheritance, unsupported multiplicities, opposite references, custom used terminals, and unsupported intention forms reject translation.

Graphical mappings retain their classes, containments, labels, and endpoints. Create tools retain individual input and reference footprints. Edit/delete tools and rendering fields are outside compatibility footprints. Declared class construction requirements map to at-least-one-constructor intentions. Textual productions retain semantic types, calls, assignments, and reference sites. Collection of assignments/sites must equal the definite constructor footprint, otherwise the projection rejects optional/alternative initialization. Auxiliary terminals outside ID/STRING/INT are erased only when unused by assignments and sites; used unsupported terminals reject translation. Keywords do not alter the fixed lexical abstraction. Attachments map to the entry production populating the stated owner's containment, including root-hosted element documents. These map to containment attachments, whose entry type is the element type. Scopes retain the site and naming attribute.

All 272 configurations translated. The adapter is experimental and has no general preservation proof for arbitrary Ecore inputs. Applicability and guarantees concern the explicitly projected language values. The saved inputs and results make that boundary inspectable.

## Measured results

- 240 domain schemas satisfy FlatRealizableSchema.
- 220 full languages satisfy ExactFragment.
- 20 languages fail structural well-formedness. All have inactive Guard definitions with active Guard notation, and all are rejected by the prototype.
- Among the remaining 252 languages, the core reports 98 compatible, 151 incompatible, and 3 undetermined outcomes.
- The 3 outcome disagreements are nested guarded-workflow products rejected lexically by the prototype. The core conservatively returns undetermined outside flat containment.
- 108 site-specific witness models are constructed across 58 configurations. Sizes range from 3 to 5 objects. Each satisfies the schema-dependent bound.
- An independent Python finite-graph check validates every emitted witness's conformance and failure of unique global resolution. Constructors and branch conditions follow the generic lexical and repeatable-role collision lemmas. The corpus has no omission witnesses or multiple singleton-role collision cases; those remain covered by separate theorem examples.

WF failures are not passed off as semantically compatible raw-analyzer outcomes. Outcome disagreement counts compare well-formed projected products. Structural disagreements are recorded separately. A configuration with several sites can have several witnesses. A missing site or declaration is a definition-level failure and does not require an object graph.
