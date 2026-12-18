# RoleBasedModelling (MERLIN (TSE)) — provenance

- **Source:** E. Guerra, J. de Lara, M. Chechik, R. Salay. Property Satisfiability Analysis for Product Lines of Modelling Languages. IEEE TSE 48(2):397-416, 2022
- **URL:** http://miso.es/tools/merlin/evaluation_tse (evaluation package of the paper)
- **License:** no license file; used with permission (stated 2026-12-09)
- **Upstream copy:** `corpus/upstream/merlin-tse/RoleBasedModelling/`
- **Files used:** `model.xml`, `crom_l1.ecore`
- **Ported by:** `scripts/port_corpus.py` (phase 1: abstract syntax, feature model, keys (Ecore iD), modules; no notations or intentions)
- **Feature model:** 48 features, 6 cross-tree constraints, 32099328 valid configurations (same count as the source model)
- **Status:** converted

## Taken unchanged

- feature model structure, feature names, and cross-tree constraints
- classes, attributes, references, multiplicities, supertypes, and abstract flags of the 150% metamodel
- presence conditions, translated to activation conditions (`and`/`or`/`not`/`implies` to `&`/`|`/`!`/`=>`): unconditional elements form the base, each distinct condition one module
- data types other than EString/EInt, kept unchanged (the analysis treats them as opaque): EBigInteger, Parthood (enum)
- abstract features of the source are plain UVL features (UVL attributes are not supported by the importer)

## Deviations

- All EAnnotations of the source are dropped (OCL delegates and bodies, `OCL/Collection` nullFree, `OCL/Import`, MERLIN `features`/`presence`/`modifier`); presence conditions are translated into module activations, and cardinality modifiers into mutually exclusive declarations. Henshin rules, `.odesign` diagrams, and simulators are ignored.

### Naming attributes added (4)

- added `Relation.name : EString [1..1]`, a key unique model-wide (base metamodel, Ecore iD); `Relation` is the target of a non-containment reference and has no name/id-like attribute
- added `Player.name : EString [1..1]`, a key unique model-wide (module `m_c2`, Ecore iD in `ext_m_c2.ecore`); `Player` is the target of a non-containment reference and has no name/id-like attribute
- added `Relationship.name : EString [1..1]`, a key unique model-wide (module `m_OnRelationships`, Ecore iD in `ext_m_OnRelationships.ecore`); `Relationship` is the target of a non-containment reference and has no name/id-like attribute
- added `Place.name : EString [1..1]`, a key unique model-wide (module `m_OnRelationships`, Ecore iD in `ext_m_OnRelationships.ecore`); `Place` is the target of a non-containment reference and has no name/id-like attribute

### Container side of containment opposites dropped (4)

- crom_l1.ecore: `Operation.owner : Type [1..1]` dropped: container side of the containment `Type.operations` (eOpposite); the container is implied by the containment, and opposites are outside the analysis
- crom_l1.ecore: `Attribute.owner : Type [1..1]` dropped: container side of the containment `Type.attributes` (eOpposite); the container is implied by the containment, and opposites are outside the analysis
- crom_l1.ecore: `AbstractRole.model : RoleModel [1..1]` (presence condition not OnCompartments) dropped: container side of the containment `RoleModel.roles` (eOpposite); the container is implied by the containment, and opposites are outside the analysis
- crom_l1.ecore: `AbstractRole.whole : CompartmentType [1..1]` (presence condition OnCompartments) dropped: container side of the containment `CompartmentType.parts` (eOpposite); the container is implied by the containment, and opposites are outside the analysis

### Inheritance modifiers kept at the source default (9)

- crom_l1.ecore: conditional inheritance modifier on class `Relation` (condition=OnRelationships, extend=Relationship) not expressible; the supertypes as declared in the source file (the source default) are kept
- crom_l1.ecore: conditional inheritance modifier on class `NaturalType` (condition=not Compartments and Roles, extend=Player) not expressible; the supertypes as declared in the source file (the source default) are kept
- crom_l1.ecore: conditional inheritance modifier on class `RoleType` (condition=not Compartments and Roles, extend=Player) not expressible; the supertypes as declared in the source file (the source default) are kept
- crom_l1.ecore: conditional inheritance modifier on class `RoleType` (condition=RoleBehavior and RoleProperties, extend=AntiRigidType) not expressible; the supertypes as declared in the source file (the source default) are kept
- crom_l1.ecore: conditional inheritance modifier on class `RoleType` (condition=RoleProperties, extend=AntiRigidType) not expressible; the supertypes as declared in the source file (the source default) are kept
- crom_l1.ecore: conditional inheritance modifier on class `RoleType` (condition=not RoleProperties, extend=RelationTarget) not expressible; the supertypes as declared in the source file (the source default) are kept
- crom_l1.ecore: conditional inheritance modifier on class `CompartmentType` (condition=CompartmentBehavior or CompartmentProperties, extend=RigidType) not expressible; the supertypes as declared in the source file (the source default) are kept
- crom_l1.ecore: conditional inheritance modifier on class `CompartmentType` (condition=not CompartmentBehavior and not CompartmentProperties, extend=ModelElement) not expressible; the supertypes as declared in the source file (the source default) are kept
- crom_l1.ecore: conditional inheritance modifier on class `CompartmentType` (condition=ContainsCompartments and OnCompartments, extend=AbstractRole) not expressible; the supertypes as declared in the source file (the source default) are kept

### Presence conditions of data types dropped (1)

- crom_l1.ecore: presence condition `OnRelationships` of EEnum `Parthood` dropped; it stays in the base metamodel (data types have no instances; attributes using it carry their own conditions)

## Modules

- `m_c1` when `!OnCompartments`: RoleModel
- `m_OnCompartments` when `OnCompartments`: CompartmentType
- `m_c2` when `!Compartments & Roles`: Player, Fulfillment+(fillerPlayer)
- `m_CompartmentInheritance` when `CompartmentInheritance`: CompartmentInheritance
- `m_GroupConstraints` when `GroupConstraints`: RoleGroup
- `m_InterRelationshipConstraints` when `InterRelationshipConstraints`: InterRelationshipConstraint, RelationshipImplication
- `m_OnRelationships` when `OnRelationships`: Relationship, Place
- `m_IntraRelationshipConstraints` when `IntraRelationshipConstraints`: IntraRelationshipConstraint, Cyclic, Total, Irreflexive
- `m_RelationshipConstraints` when `RelationshipConstraints`: RelationshipConstraint
- `m_c3` when `RelationshipConstraints | RoleConstraints`: Constraint
- `m_c4` when `RoleBehavior & RoleProperties`: AntiRigidType
- `m_RoleConstraints` when `RoleConstraints`: RoleConstraint
- `m_RoleEquivalence` when `RoleEquivalence`: RoleEquivalence
- `m_RoleImplication` when `RoleImplication`: RoleImplication
- `m_RoleInheritance` when `RoleInheritance`: RoleInheritance
- `m_RoleProhibition` when `RoleProhibition`: RoleProhibition
- `m_c5` when `Compartments & Roles`: Fulfillment+(fillerType)
- `m_c6` when `Compartments & !Roles`: Fulfillment+(fillerRType)
- `m_c7` when `!Compartments & !Roles`: Fulfillment+(fillerNType)
- `m_c8` when `OnCompartments & OnRelationships`: CompartmentType+(relationships)
- `m_c9` when `(RelationshipConstraints | RoleConstraints) & OnCompartments`: CompartmentType+(constraints)
- `m_c10` when `CompartmentInheritance & OnCompartments`: CompartmentInheritance+(super, sub)
