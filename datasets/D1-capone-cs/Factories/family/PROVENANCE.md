# Factories (Capone-CS) — provenance

- **Source:** A. Garmendía, E. Guerra, J. de Lara. Product Lines of Graphical Modelling Languages. MODELS 2024, pp. 69-79, https://doi.org/10.1145/3640310.3674082
- **URL:** https://github.com/antoniogarmendia/capone-graphical-pl (folder capone-examples/)
- **License:** EPL-2.0
- **Upstream copy:** `corpus/upstream/capone-graphical-pl/capone-examples/factories.pl.visualization/`
- **Files used:** `Factories.capone`, `Factories.ecore`, `Factories.xml`, `modules/Breakdown/Breakdown.capone`, `modules/Breakdown/Breakdown.ecore`, `modules/Breakdown/ConveyorBreak/ConveyorBreak.capone`, `modules/Breakdown/ConveyorBreak/ConveyorBreak.ecore`, `modules/Breakdown/MachineBreak/MachineBreak.capone`, `modules/Breakdown/MachineBreak/MachineBreak.ecore`, `modules/Capacities/Capacities.capone`, `modules/Capacities/Capacities.ecore`, `modules/LinkSpill/LinkSpill.capone`, `modules/LinkSpill/LinkSpill.ecore`, `modules/RichLinks/RichLinks.capone`, `modules/RichLinks/RichLinks.ecore`, `modules/SimpleLinks/SimpleLinks.capone`, `modules/SimpleLinks/SimpleLinks.ecore`, `modules/Summary/Summary.capone`, `modules/Summary/Summary.ecore`, `modules/Time/Time.capone`, `modules/Time/Time.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 11 features, 0 cross-tree constraints, 96 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the root module's metamodel (base.ecore)
- one module per Capone module, activated by the feature of the same name; classes new in a module are imported, features added to classes of the base or of an ancestor module are module extensions
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): EBoolean, EDouble, EDoubleObject
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

## Modules

- `Breakdown` when `Breakdown`: no additions
- `ConveyorBreak` when `ConveyorBreak`: Conveyor+(broken)
- `MachineBreak` when `MachineBreak`: Machine+(broken)
- `Capacities` when `Capacities`: Conveyor+(capacity)
- `Summary` when `Summary`: no additions
- `Time` when `Time`: FElement+(delay), Part+(timeStamp)
- `RichLinks` when `RichLinks`: Link, Machine+(inps, outps)
- `LinkSpill` when `LinkSpill`: Link+(lossProb)
- `SimpleLink` when `SimpleLink`: Machine+(inps, outs)
