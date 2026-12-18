# ECommerce (MERLIN (examples)) — provenance

- **Source:** E. Guerra, J. de Lara, M. Chechik, R. Salay. Property Satisfiability Analysis for Product Lines of Modelling Languages. IEEE TSE 48(2):397-416, 2022 (tool examples)
- **URL:** http://miso.es/tools/merlin (example projects of the MERLIN tool)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/merlin-examples/x_ECommerce/`
- **Files used:** `ECommerceCatalogue/model.xml`, `ECommerceCatalogue/Catalogue.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 10 features, 1 cross-tree constraints, 52 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): EFloat
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### Naming attributes added (3)

- added `Image2D.name : EString [1..1]`, a key unique model-wide (module `m_Image2D`, Ecore iD in `ext_m_Image2D.ecore`); `Image2D` is the target of a non-containment reference and has no name/id-like attribute
- added `Image3D.name : EString [1..1]`, a key unique model-wide (module `m_Image3D`, Ecore iD in `ext_m_Image3D.ecore`); `Image3D` is the target of a non-containment reference and has no name/id-like attribute
- added `Category.name : EString [1..1]`, a key unique model-wide (module `m_Categories`, Ecore iD in `ext_m_Categories.ecore`); `Category` is the target of a non-containment reference and has no name/id-like attribute

### Notes (presence-condition consistency of the source, not changed) (1)

- type `Category` of `Product.categories` may be absent when the feature is present (source presence conditions kept as is)

## Modules

- `m_Categories` when `Categories`: Category
- `m_Image2D` when `Image2D`: Image2D, Product+(image2d)
- `m_Image3D` when `Image3D`: Image3D, Product+(image3d)
- `m_c1` when `MultipleClassification | !Categories`: Catalog+(products), Product+(categories)
- `m_Description` when `Description`: Category+(description)
- `m_MultiLevel` when `MultiLevel`: Category+(subCategories)
- `m_c2` when `Categories & !MultipleClassification`: Category+(products)
