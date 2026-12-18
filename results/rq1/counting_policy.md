# RQ1 Counting Policy (frozen before the first measurement)

This experiment compares the amount of authored language-definition structure of a **modular
specification** of a language family with that of **separately specified language products** for the
same set of products. It measures specification size. It does not measure developer effort,
usability, or the effort of writing a feature model.

The policy was written before any count was computed. Rules were not adjusted after inspecting results.

## 1. What is counted

Counting is done over the models (Ecore instances of the canonical meta-models), never over
serialized text. One *unit* is one semantically distinct element with the key given below. Names and
identifiers that exist only for serialization (ids, fragment names, source URIs, generated suffixes)
are not part of keys. Two elements of one language with the same key count once.

### 1.1 Language-definition elements (LD)

| Cat. | Unit | Key |
| --- | --- | --- |
| AS1 | class | class name |
| AS2 | attribute | `Class.attribute` |
| AS3 | reference | `Class.reference` |
| AS4 | invariant | kind (unique key or lexical domain) and `Class.attribute` |
| GR1 | node mapping | domain class, containment reference, style |
| GR2 | edge mapping | domain class, containment reference, source and target features |
| GR3 | label mapping | owning mapping key and attribute |
| GR4 | editing tool | tool kind (create, edit, delete), owning mapping key, edited feature (edit tools) |
| GR5 | initialization binding | owning tool key, initialized feature |
| TX1 | production | production name and semantic type |
| TX2 | attribute assignment | production and attribute |
| TX3 | reference site | production, reference, and target class |
| TX4 | production call | calling production and called production (rule calls and containment calls) |
| TX5 | keyword | production, keyword value, and position within the production |
| TX6 | terminal declaration | terminal name. Only terminals referenced by an assignment or a reference site (or, on the modular side, by a refinement) are counted; hidden whitespace and comment terminals are lexer infrastructure and are not counted |
| IN1 | document attachment | owner class, containment reference, entry production |
| IN2 | scope binding | site key (production and reference) and naming attribute |
| IN3 | presentation binding | mapping key and attachment key |

Not counted in LD: rendering details other than the style listed above, source locations, input
binding domains (they are properties of an initialization binding, not separate elements), generated
infrastructure of any kind, runtime code, derived capability or compatibility models, and serialized
metadata.

Attributes and references contributed by a domain extension (an `ExtendClass`) are counted as
`Class.feature` of the extended class; the extension carrier class itself is not a unit.

### 1.2 Variability and analysis elements (modular side only)

| Cat. | Unit | Count |
| --- | --- | --- |
| VO1 | feature | every feature of the feature model except the root |
| VO2 | cross-tree constraint | every constraint of the feature model |
| VO3 | module activation | one per activation (presence condition) |
| VO4 | module dependency | one per `requires` relation between modules |
| VO5 | refinement | one per conditional refinement |
| VO6 | extension binding | one per `ExtendClass` contribution |
| AN1 | design intention | one per intention |

VO1-VO6 are variability overhead. AN1 is analysis-specific: it is needed to analyze compatibility,
not to define a language.

## 2. Product sets

For each family:

1. *Valid configurations*: configurations satisfying the feature model.
2. *Composed configurations*: valid configurations whose composition succeeds.
3. *Compatible configurations*: composed configurations whose product analysis outcome is
   COMPATIBLE. (Undetermined and unsupported products are not counted as compatible.)
4. *Distinct compatible products*: compatible configurations grouped by the set of LD keys of their
   derived language. Configurations deriving the same LD key set are one product.

The comparison is over exactly the distinct compatible products (principal result) and, separately,
over the compatible configurations (configuration-based result, each configuration counted with its
own separate specification, which inflates the baseline whenever configurations derive equal
languages and is reported only as a secondary figure).

## 3. Sizes

- `Separate` = the sum, over the distinct compatible products, of the LD units of the product's
  derived language (counted on the derived product model).
- `Modular relevant` = LD units of the authored family restricted to the base module and the
  modules active in at least one compatible product (union, deduplicated by key).
- `Modular full` = LD units of the whole authored family.
- `Overhead` = VO1 to VO6 of the whole family (not restricted to relevant modules).
- `Intentions` = AN1 of the whole family (modular side) or of each product (separate side).

Three reductions are reported, each as `1 - modular / separate`:

1. **Direct**: `Modular relevant` vs. `Separate` (language-definition elements only).
2. **With overhead**: `Modular relevant + Overhead` vs. `Separate`.
3. **With overhead and intentions**: `Modular relevant + Overhead + Intentions` vs.
   `Separate + (intentions of each distinct compatible product)`.

A reduction is reported only if the denominator is positive; negative and small reductions are kept.

## 4. Validity cross-check of the counting implementation

For every compatible product, the LD key set of the derived product must equal the LD key set of
the union of its active modules, except for TX6, where the product's terminals must be a subset of
the modular terminals of those modules (refinements may change which terminal an assignment uses).
A violation means the key rules are not symmetric and the implementation is corrected before any
result is reported.

## 5. Limitations of the metric

Counts are not effort. Keywords, productions, and mappings differ in authoring cost; every unit
counts as 1. The separate baseline is the family's own derived products, an upper bound of what an
independent author would write. The feature model is counted only as overhead units, not as
authoring effort. Reductions say how much definition structure is shared across products.

## Amendment (2026-12-06): product equivalence

Section 2, item 4 grouped compatible configurations by their set of LD counting keys, excluding TX6.
That relation is inadequate: it identified products that differ only in the terminal of a reference
site (for example identifier-only versus quoted references), which is exactly the lexical difference
that reference-site addressability is about, and a set of counting keys does not determine a language
definition (it need not distinguish attribute types, multiplicities, scope policies, initialization
values, terminal patterns, or grammar structure).

From this amendment on, counting and equivalence are separate:

- **Counting metric** (unchanged): sections 1 and 3 define the size of a specification.
- **Product equivalence**: two compatible configurations derive the same product iff the canonical
  forms of their complete derived language definitions are equal
  (`e2e_lpl/composition/canonical_language.py`). The canonical form is read reflectively from the
  derived product: every classifier and structural feature of the product package with all its
  properties, the semantic constraints, every graphical mapping, label, tool, and initialization
  binding, every terminal (with pattern) and production (with its full body tree), and every
  attachment, scope binding, and presentation binding. Only serialization artifacts are excluded
  (identifiers, source locations, fragment names, and the product package's name, namespace URI, and
  prefix), plus the configuration, diagnostics, outcomes, and design intentions, which are not part
  of the language. Order is kept for grammar sequences and alternatives and enum literals; other
  collections are multisets.

The counting keys are no longer used as an equivalence oracle. They serve only as a consistency check:
canonically equal products must have equal counting keys (otherwise the run is rejected). Counting rules, product sets 1 to 3, sizes, and the reductions are unchanged.

Modular size (second correction, same date): the modular side counts **authored occurrences**: each
module's own units, summed over the modules (`Modular relevant`: base module and modules active in a
compatible product; `Modular full`: every module). Deduplicating by key across modules would merge
elements that are authored independently in different modules (for instance a terminal declared in each
grammar file) and understate the modular size. The key-deduplicated sizes are kept as
`modular_relevant_keys` and `modular_full_keys`. The separate side is unchanged: each distinct product is
one language, counted once per key. Both full and relevant reductions are reported.


## Amendment (2026-12-09): authored refinement statements

The running example moved from `lexical State.name is ID` to `restrict State.name to ID`, and a
`restrict node m.f to D` statement now refines every input binding of the node feature (creation and
label editing). Two counting rules make the implementation follow section 1 for these authoring forms;
the section 4 cross-check required the first one:

- A lexical-domain restriction (`restrict C.a to D`, a `RestrictLexicalDomain` refinement) is the
  authored source of the product's lexical-domain invariant, exactly as `lexical C.a is D` is. It is
  counted as the AS4 unit (`lexical`, `C.a`) of its module, and not as a VO5 refinement.
- VO5 counts authored refinement statements: the refinement objects that one `restrict node`
  statement creates for the inputs of one node feature count once.

No other family uses `restrict C.a to D`. Every other count is unchanged by these rules.
