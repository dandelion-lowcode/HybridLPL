# Networking (Capone-pl) — provenance

- **Source:** J. de Lara, E. Guerra, P. Bottoni. Modular language product lines: concept, tool and analysis. Software and Systems Modeling 24:981-1010, 2025, https://doi.org/10.1007/s10270-024-01179-9
- **URL:** example projects of the Capone tool distributed with the paper (zip archives Automata, GPL, Networking, PetriNets, StateMachines; exact download URL not recorded in the local inventory)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/capone-pl/x_Networking/Networking/`
- **Files used:** `modules/Ack/Ack.capone`, `modules/Ack/Ack.ecore`, `modules/CommFailures/CommFailures.capone`, `modules/CommFailures/CommFailures.ecore`, `modules/NodeFailures/NodeFailures.capone`, `modules/NodeFailures/NodeFailures.ecore`, `modules/RichLink/RichLink.capone`, `modules/RichLink/RichLink.ecore`, `modules/SimpleLink/SimpleLink.capone`, `modules/SimpleLink/SimpleLink.ecore`, `modules/Speed/Speed.capone`, `modules/Speed/Speed.ecore`, `modules/TimeStamped/TimeStamped.capone`, `modules/TimeStamped/TimeStamped.ecore`, `Networking.capone`, `Networking.ecore`, `Networking.xml`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 9 features, 1 cross-tree constraints, 24 valid configurations (same count as the source model)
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
- `RichLink` when `RichLink`: Link
- `CommFailures` when `CommFailures`: Link+(lossProb)
- `Speed` when `Speed`: Link+(speed)
- `SimpleLink` when `SimpleLink`: Node+(linkedTo)
