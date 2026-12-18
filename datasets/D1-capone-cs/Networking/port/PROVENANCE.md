# Networking (Capone-CS) — provenance

- **Source:** A. Garmendía, E. Guerra, J. de Lara. Product Lines of Graphical Modelling Languages. MODELS 2024, pp. 69-79, https://doi.org/10.1145/3640310.3674082
- **URL:** https://github.com/antoniogarmendia/capone-graphical-pl (folder capone-examples/)
- **License:** EPL-2.0
- **Upstream copy:** `corpus/upstream/capone-graphical-pl/capone-examples/networking.visualization/`
- **Files used:** `modules/Ack/Ack.capone`, `modules/Ack/Ack.ecore`, `modules/CommFailures/CommFailures.capone`, `modules/CommFailures/CommFailures.ecore`, `modules/NodeFailures/NodeFailures.capone`, `modules/NodeFailures/NodeFailures.ecore`, `modules/RichLink/RichLink.capone`, `modules/RichLink/RichLink.ecore`, `modules/SimpleLink/SimpleLink.capone`, `modules/SimpleLink/SimpleLink.ecore`, `modules/Speed/Speed.capone`, `modules/Speed/Speed.ecore`, `modules/TimeStamped/TimeStamped.capone`, `modules/TimeStamped/TimeStamped.ecore`, `Networking.capone`, `Networking.ecore`, `Networking.xml`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 9 features, 0 cross-tree constraints, 32 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the root module's metamodel (base.ecore)
- one module per Capone module, activated by the feature of the same name; classes new in a module are imported, features added to classes of the base or of an ancestor module are module extensions
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): EBoolean, EDouble
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### Naming attributes added (1)

- added `Node.name : EString [1..1]`, a key unique model-wide (base metamodel, Ecore iD); `Node` is the target of a non-containment reference and has no name/id-like attribute

## Modules

- `Ack` when `Ack`: Message+(isAck)
- `NodeFailures` when `NodeFailures`: Node+(broken)
- `TimeStamped` when `TimeStamped`: Message+(size, timeStamp)
- `RichLink` when `RichLink`: Link, Network+(links)
- `CommFailures` when `CommFailures`: Link+(lossProb)
- `Speed` when `Speed`: Link+(speed)
- `SimpleLink` when `SimpleLink`: Node+(linkedTo)
