# Metamodelling (Merlin-A) — provenance

- **Source:** J. de Lara, E. Guerra. Adaptive Modelling Languages: Abstract Syntax and Model Migration
- **URL:** https://github.com/jdelara/merlin-a (example projects)
- **License:** MIT (per the repository; the license file is not part of the downloaded example archives)
- **Upstream copy:** `corpus/upstream/merlin-a/x_adaptive_mlm/`
- **Files used:** `AdaptiveMetamodelling/model.xml`, `AdaptiveMetamodelling/AdaptiveMetamodelling.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 26 features, 2 cross-tree constraints, 27648 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): EBoolean
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### OCL invariants dropped (18)

- AdaptiveMetamodelling.ecore: OCL invariants of `ClassifiedElement` dropped: single_classif, check_instances, check_potency
- AdaptiveMetamodelling.ecore: presence condition of the OCL invariant of `ClassifiedElement` dropped with the invariant (single_classif: SingleC)
- AdaptiveMetamodelling.ecore: presence condition of the OCL invariant of `ClassifiedElement` dropped with the invariant (check_instances: InstancesNo)
- AdaptiveMetamodelling.ecore: presence condition of the OCL invariant of `ClassifiedElement` dropped with the invariant (check_potency: Potency)
- AdaptiveMetamodelling.ecore: OCL invariants of `Model` dropped: noLevel
- AdaptiveMetamodelling.ecore: presence condition of the OCL invariant of `Model` dropped with the invariant (noLevel: Potency and not Level)
- AdaptiveMetamodelling.ecore: OCL invariants of `Clabject` dropped: clabjectType, hasType, objectInheritance, notAbstractType, hasPotency
- AdaptiveMetamodelling.ecore: presence condition of the OCL invariant of `Clabject` dropped with the invariant (hasType: UntypedObjects)
- AdaptiveMetamodelling.ecore: presence condition of the OCL invariant of `Clabject` dropped with the invariant (objectInheritance: ObjectGeneralization)
- AdaptiveMetamodelling.ecore: presence condition of the OCL invariant of `Clabject` dropped with the invariant (notAbstractType: AbstractInstances)
- AdaptiveMetamodelling.ecore: presence condition of the OCL invariant of `Clabject` dropped with the invariant (hasPotency: Potency)
- AdaptiveMetamodelling.ecore: OCL invariants of `Attribute` dropped: attributeType, dualFields, hasPotency
- AdaptiveMetamodelling.ecore: presence condition of the OCL invariant of `Attribute` dropped with the invariant (hasPotency: Potency)
- AdaptiveMetamodelling.ecore: presence condition of the OCL invariant of `Attribute` dropped with the invariant (dualFields: not DualField)
- AdaptiveMetamodelling.ecore: OCL invariants of `Association` dropped: assocType, hasPotency
- AdaptiveMetamodelling.ecore: presence condition of the OCL invariant of `Association` dropped with the invariant (hasPotency: Potency)
- AdaptiveMetamodelling.ecore: OCL invariants of `Role` dropped: roleType, hasPotency
- AdaptiveMetamodelling.ecore: presence condition of the OCL invariant of `Role` dropped with the invariant (hasPotency: Potency)

### eOpposite dropped (2)

- AdaptiveMetamodelling.ecore: eOpposite of `ClassifiedElement.conformsTo` (`ClassifiedElement/instances`) dropped; both references kept independent
- AdaptiveMetamodelling.ecore: eOpposite of `ClassifiedElement.instances` (`ClassifiedElement/conformsTo`) dropped; both references kept independent

### Lower bounds above 1 kept (1)

- AdaptiveMetamodelling.ecore: `Association.roles` keeps lower bound 2 [2..2] (the analysis relaxes it and reports it)

### Naming attributes pulled up (1)

- `ClassifiedElement.name : EString [0..1]` pulled up from the subclass attribute(s) `Association.name : EString [0..1]`, `Attribute.name : EString [0..1]`, `Clabject.name : EString [0..1]`, `Model.name : EString [0..1]`, `Role.name : EString [0..1]`, which are removed and now inherited; `ClassifiedElement` is the target of a non-containment reference and has no name/id-like attribute. Multiplicity: every pulled attribute is optional [0..1] in the source, so the pulled-up attribute stays optional [0..1] (not made mandatory). A key, unique model-wide (base metamodel, Ecore iD). Classes that gain an optional name with the pull-up: `ClassifiedElement`.

### Container side of containment opposites dropped (1)

- AdaptiveMetamodelling.ecore: `Clabject.model : Model [1..1]` dropped: container side of the containment `Model.clabjects` (eOpposite); the container is implied by the containment, and opposites are outside the analysis

## Modules

- `m_Potency` when `Potency`: Potency, ClassifiedElement+(potency)
- `m_InstancesNo` when `InstancesNo`: ClassifiedElement+(instancesMin, instancesMax)
- `m_Leap` when `Leap`: Potency+(isLeap)
- `m_Range` when `Range`: Potency+(maxPotency)
- `m_AbstractClassifiers` when `AbstractClassifiers`: Clabject+(isAbstract)
