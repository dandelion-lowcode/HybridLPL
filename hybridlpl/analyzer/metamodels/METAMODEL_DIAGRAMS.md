# Canonical Ecore Metamodel Diagrams (Supplement)

Generated directly from the 10 canonical `.ecore` packages in `metamodels/ecore/`.

## Package `variability` (`https://hlpl.org/ecore/variability/1.0`)

```mermaid
classDiagram
    class GroupKind {
        <<enumeration>>
        MANDATORY
        OPTIONAL
        ALTERNATIVE
        OR
    }
    class Feature {
        +EString id
        +EString name
        +EBoolean isRoot
    }
    class FeatureGroup {
        +EString id
        +GroupKind kind
    }
    FeatureGroup --> "1..1" Feature : parent
    FeatureGroup --> "1..*" Feature : children
    class BooleanExpression {
        <<abstract>>
        +EString id
    }
    class Constant {
        +EBoolean value
    }
    BooleanExpression <|-- Constant
    class FeatureRef {
    }
    BooleanExpression <|-- FeatureRef
    FeatureRef --> "1..1" Feature : feature
    class Not {
    }
    BooleanExpression <|-- Not
    Not --> "1..1" BooleanExpression : operand
    class And {
    }
    BooleanExpression <|-- And
    And --> "0..*" BooleanExpression : operands
    class Or {
    }
    BooleanExpression <|-- Or
    Or --> "0..*" BooleanExpression : operands
    class Implies {
    }
    BooleanExpression <|-- Implies
    Implies --> "1..1" BooleanExpression : left
    Implies --> "1..1" BooleanExpression : right
    class Iff {
    }
    BooleanExpression <|-- Iff
    Iff --> "1..1" BooleanExpression : left
    Iff --> "1..1" BooleanExpression : right
    class ExpressionPool {
        +EString id
    }
    ExpressionPool *-- "0..*" BooleanExpression : expressions
    class FeatureModel {
        +EString id
        +EString name
        +EString uvlPath
    }
    FeatureModel *-- "0..*" Feature : features
    FeatureModel *-- "0..*" FeatureGroup : groups
    FeatureModel --> "0..*" BooleanExpression : constraints
    class FeatureSelection {
        +EBoolean selected
    }
    FeatureSelection --> "1..1" Feature : feature
    class FeatureConfiguration {
        +EString id
    }
    FeatureConfiguration --> "1..1" FeatureModel : featureModel
    FeatureConfiguration *-- "0..*" FeatureSelection : selections
```

## Package `constraints` (`https://hlpl.org/ecore/constraints/1.0`)

```mermaid
classDiagram
    class LexicalDomain {
        <<enumeration>>
        ID
        STRING
        INT
        BOOLEAN
    }
    class VisibilityKind {
        <<enumeration>>
        PUBLIC
        INTERNAL
        DERIVED
        TRANSIENT
    }
    class ScopeKind {
        <<enumeration>>
        GLOBAL
        SAME_CONTAINER
        OWNER
    }
    class AddressabilityMode {
        <<enumeration>>
        EVERY_ACTIVE_SITE
        SOME_ACTIVE_SITE_ALL_TARGETS
        EVERY_TARGET_SOME_SITE
    }
    class ScopeExpression {
        <<abstract>>
        +EString id
        +ScopeKind kind
    }
    ScopeExpression *-- "0..*" NavigationStep : steps
    class GlobalSelector {
    }
    ScopeExpression <|-- GlobalSelector
    class OwnerSelector {
    }
    ScopeExpression <|-- OwnerSelector
    class EnclosingClassSelector {
    }
    ScopeExpression <|-- EnclosingClassSelector
    EnclosingClassSelector --> "1..1" EClass : enclosingClass
    class NavigationStep {
    }
    NavigationStep --> "1..1" EReference : reference
    class SemanticConstraint {
        <<abstract>>
        +EString id
    }
    class LexicalDomainConstraint {
        +LexicalDomain domain
    }
    SemanticConstraint <|-- LexicalDomainConstraint
    LexicalDomainConstraint --> "1..1" EAttribute : attribute
    class UniqueNameConstraint {
    }
    SemanticConstraint <|-- UniqueNameConstraint
    UniqueNameConstraint --> "1..1" EAttribute : attribute
    UniqueNameConstraint *-- "1..1" ScopeExpression : context
    class DesignIntention {
        <<abstract>>
        +EString id
    }
    class RepresentationRequirement {
        +EBoolean required
    }
    DesignIntention <|-- RepresentationRequirement
    RepresentationRequirement --> "1..1" ENamedElement : element
    class ConstructionRequirement {
    }
    DesignIntention <|-- ConstructionRequirement
    ConstructionRequirement --> "1..1" EClass : domainClass
    class AddressabilityRequirement {
        +AddressabilityMode mode
        +EBoolean requireSite
    }
    DesignIntention <|-- AddressabilityRequirement
    AddressabilityRequirement --> "1..1" EReference : reference
    AddressabilityRequirement *-- "1..1" ScopeExpression : intendedScope
    class VisibilityOverride {
        +VisibilityKind visibility
    }
    DesignIntention <|-- VisibilityOverride
    VisibilityOverride --> "1..1" ENamedElement : element
```

## Package `graphical` (`https://hlpl.org/ecore/graphical/1.0`)

```mermaid
classDiagram
    class ShapeKind {
        <<enumeration>>
        ROUNDED
        RECTANGLE
        ELLIPSE
        ANCHOR
        DIRECTED_EDGE
    }
    class InputSourceKind {
        <<enumeration>>
        INPUT
        ENDPOINT_SOURCE
        ENDPOINT_TARGET
        DEFAULT
        CONTEXT_OWNER
        CONSTANT
    }
    class LabelMapping {
        +EString id
    }
    LabelMapping --> "1..1" EAttribute : attribute
    class GraphicalMapping {
        <<abstract>>
        +EString id
        +ShapeKind style
    }
    GraphicalMapping --> "1..1" EClass : domainClass
    GraphicalMapping --> "1..1" EReference : containment
    GraphicalMapping *-- "0..*" LabelMapping : labels
    class NodeMapping {
        +EBoolean isEndpointEligible
    }
    GraphicalMapping <|-- NodeMapping
    class EdgeMapping {
    }
    GraphicalMapping <|-- EdgeMapping
    EdgeMapping --> "1..1" EReference : sourceFeature
    EdgeMapping --> "1..1" EReference : targetFeature
    EdgeMapping --> "0..1" NodeMapping : sourceEndpoint
    EdgeMapping --> "0..1" NodeMapping : targetEndpoint
    class InputBinding {
        +EString id
        +LexicalDomain domain
    }
    class InitializationBinding {
        +EString id
        +InputSourceKind sourceKind
        +EString constantValue
    }
    InitializationBinding --> "1..1" EStructuralFeature : feature
    InitializationBinding *-- "0..1" InputBinding : inputBinding
    class EditingTool {
        <<abstract>>
        +EString id
    }
    EditingTool --> "1..1" GraphicalMapping : mapping
    class CreateNode {
    }
    EditingTool <|-- CreateNode
    CreateNode *-- "0..*" InitializationBinding : initializations
    class CreateEdge {
    }
    EditingTool <|-- CreateEdge
    CreateEdge *-- "0..*" InitializationBinding : initializations
    class EditAttribute {
    }
    EditingTool <|-- EditAttribute
    EditAttribute --> "1..1" EAttribute : attribute
    EditAttribute *-- "1..1" InputBinding : inputBinding
    class EditReference {
    }
    EditingTool <|-- EditReference
    EditReference --> "1..1" EReference : reference
    class DeleteTool {
    }
    EditingTool <|-- DeleteTool
    class GraphicalFragment {
        +EString id
        +EString name
    }
    GraphicalFragment *-- "0..*" GraphicalMapping : mappings
    GraphicalFragment *-- "0..*" EditingTool : tools
```

## Package `textual` (`https://hlpl.org/ecore/textual/1.0`)

```mermaid
classDiagram
    class TerminalDefinition {
        +EString id
        +EString name
        +EString pattern
        +EBoolean hidden
        +EBoolean isPredefined
    }
    class GrammarExpression {
        <<abstract>>
        +EString multiplicity
    }
    class Sequence {
    }
    GrammarExpression <|-- Sequence
    Sequence *-- "0..*" GrammarExpression : elements
    class Alternative {
    }
    GrammarExpression <|-- Alternative
    Alternative *-- "0..*" GrammarExpression : options
    class Keyword {
        +EString value
    }
    GrammarExpression <|-- Keyword
    class Production {
        +EString id
        +EString name
        +EBoolean isEntryCandidate
    }
    Production --> "1..1" EClass : semanticType
    Production *-- "1..1" GrammarExpression : body
    class RuleCall {
    }
    GrammarExpression <|-- RuleCall
    RuleCall --> "1..1" Production : target
    class AttributeAssignment {
        +EString id
        +EString operator
    }
    GrammarExpression <|-- AttributeAssignment
    AttributeAssignment --> "1..1" EAttribute : feature
    AttributeAssignment --> "1..*" TerminalDefinition : terminals
    class ContainmentAssignment {
        +EString operator
    }
    GrammarExpression <|-- ContainmentAssignment
    ContainmentAssignment --> "1..1" EReference : feature
    ContainmentAssignment --> "1..1" Production : productionCall
    class ReferenceSite {
        +EString id
    }
    GrammarExpression <|-- ReferenceSite
    ReferenceSite --> "1..1" EReference : feature
    ReferenceSite --> "1..1" EClass : targetType
    ReferenceSite --> "1..1" TerminalDefinition : terminal
    class UnsupportedGrammarNode {
        +EString kind
        +EString sourceSpan
    }
    GrammarExpression <|-- UnsupportedGrammarNode
    class GrammarFragment {
        +EString id
        +EString name
        +EString sourceUri
    }
    GrammarFragment *-- "0..*" TerminalDefinition : terminals
    GrammarFragment *-- "0..*" Production : productions
```

## Package `integration` (`https://hlpl.org/ecore/integration/1.0`)

```mermaid
classDiagram
    class AttachmentKind {
        <<enumeration>>
        TOP_LEVEL
        OWNER
    }
    class PlacementKind {
        <<enumeration>>
        SIDE_PANEL
        EMBEDDED
        SEPARATE
    }
    class Attachment {
        +EString id
        +AttachmentKind kind
    }
    Attachment --> "0..1" EClass : ownerType
    Attachment --> "0..1" EReference : containment
    Attachment --> "1..1" Production : entryProduction
    class ScopeBinding {
        +EString id
    }
    ScopeBinding --> "1..1" ReferenceSite : site
    ScopeBinding --> "0..1" Attachment : attachment
    ScopeBinding *-- "1..1" ScopeExpression : scopeExpr
    ScopeBinding --> "1..1" EAttribute : namingAttribute
    class PresentationBinding {
        +EString id
        +PlacementKind placement
    }
    PresentationBinding --> "1..1" Attachment : attachment
    PresentationBinding --> "1..1" GraphicalMapping : mapping
    class IntegrationFragment {
        +EString id
        +EString name
    }
    IntegrationFragment *-- "0..*" Attachment : attachments
    IntegrationFragment *-- "0..*" ScopeBinding : scopes
    IntegrationFragment *-- "0..*" PresentationBinding : presentations
```

## Package `family` (`https://hlpl.org/ecore/family/1.0`)

```mermaid
classDiagram
    class ApplicabilityPolicy {
        <<enumeration>>
        WHEN_TARGET_PRESENT
        REQUIRE_TARGET
    }
    class AbstractContribution {
        <<abstract>>
        +EString id
    }
    class ClassifierContribution {
        +EString targetNamespace
    }
    AbstractContribution <|-- ClassifierContribution
    ClassifierContribution --> "1..*" EClass : classifiers
    class ExtendClass {
    }
    AbstractContribution <|-- ExtendClass
    ExtendClass --> "1..1" EClass : target
    ExtendClass --> "1..1" EClass : sourceCarrier
    ExtendClass --> "1..*" EStructuralFeature : features
    class Refinement {
        <<abstract>>
        +EString id
        +ApplicabilityPolicy policy
    }
    class RestrictLexicalDomain {
        +LexicalDomain domain
    }
    Refinement <|-- RestrictLexicalDomain
    RestrictLexicalDomain --> "1..1" EAttribute : target
    class SetNodeInputDomain {
        +LexicalDomain domain
    }
    Refinement <|-- SetNodeInputDomain
    SetNodeInputDomain --> "1..1" InputBinding : target
    class SetAssignmentTerminals {
    }
    Refinement <|-- SetAssignmentTerminals
    SetAssignmentTerminals --> "1..1" AttributeAssignment : target
    SetAssignmentTerminals --> "1..*" TerminalDefinition : terminals
    class SetReferenceTerminal {
    }
    Refinement <|-- SetReferenceTerminal
    SetReferenceTerminal --> "1..1" ReferenceSite : target
    SetReferenceTerminal --> "1..1" TerminalDefinition : terminal
    class LanguageModule {
        +EString id
        +EString name
    }
    LanguageModule *-- "0..*" AbstractContribution : abstractContributions
    LanguageModule *-- "0..*" GraphicalFragment : graphicalFragments
    LanguageModule *-- "0..*" GrammarFragment : textualFragments
    LanguageModule *-- "0..*" IntegrationFragment : integrationFragments
    LanguageModule *-- "0..*" SemanticConstraint : constraints
    LanguageModule *-- "0..*" DesignIntention : intentions
    LanguageModule *-- "0..*" Refinement : refinements
    LanguageModule --> "0..*" LanguageModule : requires
    class ModuleActivation {
        +EString id
    }
    ModuleActivation --> "1..1" LanguageModule : module
    ModuleActivation --> "1..1" BooleanExpression : condition
    class LanguageFamily {
        +EString id
        +EString name
    }
    LanguageFamily --> "1..1" FeatureModel : featureModel
    LanguageFamily *-- "1..1" ExpressionPool : expressionPool
    LanguageFamily --> "1..1" LanguageModule : baseModule
    LanguageFamily *-- "0..*" LanguageModule : modules
    LanguageFamily *-- "0..*" ModuleActivation : activations
```

## Package `lifted` (`https://hlpl.org/ecore/lifted/1.0`)

```mermaid
classDiagram
    class ConditionalDeclaration {
        +EString id
        +EString logicalKey
        +EString role
    }
    ConditionalDeclaration --> "1..1" EObject : sourceElement
    ConditionalDeclaration --> "1..1" BooleanExpression : activation
    ConditionalDeclaration --> "1..1" BooleanExpression : availability
    ConditionalDeclaration --> "0..*" LanguageModule : modules
    class ConditionalRelationship {
        +EString id
        +EString role
    }
    ConditionalRelationship --> "1..1" ConditionalDeclaration : source
    ConditionalRelationship --> "1..1" ConditionalDeclaration : target
    ConditionalRelationship --> "1..1" BooleanExpression : activation
    class ConditionalPropertyValue {
        +EString id
        +EString propertyName
        +EString valueRepr
    }
    ConditionalPropertyValue --> "1..1" ConditionalDeclaration : target
    ConditionalPropertyValue --> "0..1" EObject : valueObject
    ConditionalPropertyValue --> "1..1" BooleanExpression : activation
    class PotentialConflict {
        +EString id
        +EString category
        +EString explanation
    }
    PotentialConflict --> "0..*" ConditionalDeclaration : declarations
    PotentialConflict --> "1..1" BooleanExpression : condition
    class TraceLink {
        +EString id
        +EString category
        +EString note
    }
    TraceLink --> "0..1" EObject : sourceElement
    TraceLink --> "0..1" EObject : targetElement
    TraceLink --> "0..1" BooleanExpression : guard
    class VariabilityAwareLanguage {
        +EString id
    }
    VariabilityAwareLanguage --> "1..1" LanguageFamily : family
    VariabilityAwareLanguage --> "1..1" ExpressionPool : expressionPool
    VariabilityAwareLanguage *-- "0..*" ConditionalDeclaration : declarations
    VariabilityAwareLanguage *-- "0..*" ConditionalRelationship : relationships
    VariabilityAwareLanguage *-- "0..*" ConditionalPropertyValue : propertyValues
    VariabilityAwareLanguage *-- "0..*" PotentialConflict : conflicts
    VariabilityAwareLanguage *-- "0..*" TraceLink : traces
```

## Package `capabilities` (`https://hlpl.org/ecore/capabilities/1.0`)

```mermaid
classDiagram
    class CapabilityFact {
        <<abstract>>
        +EString id
    }
    CapabilityFact --> "1..1" BooleanExpression : condition
    CapabilityFact --> "0..1" ENamedElement : subject
    CapabilityFact --> "0..1" EObject : provenance
    class ClassRepresentation {
    }
    CapabilityFact <|-- ClassRepresentation
    ClassRepresentation --> "1..1" EClass : domainClass
    ClassRepresentation --> "1..1" EObject : sourceElement
    class FeatureRepresentation {
    }
    CapabilityFact <|-- FeatureRepresentation
    FeatureRepresentation --> "1..1" EStructuralFeature : feature
    FeatureRepresentation --> "1..1" EObject : sourceElement
    class EndpointAvailability {
    }
    CapabilityFact <|-- EndpointAvailability
    EndpointAvailability --> "1..1" EClass : domainClass
    EndpointAvailability --> "1..1" NodeMapping : mapping
    class FeatureModification {
    }
    CapabilityFact <|-- FeatureModification
    FeatureModification --> "1..1" EStructuralFeature : feature
    FeatureModification --> "1..1" EditingTool : tool
    class NamingDomainFact {
        +LexicalDomain domain
        +EBoolean isSemanticRestriction
    }
    CapabilityFact <|-- NamingDomainFact
    NamingDomainFact --> "1..1" EAttribute : attribute
    class InitializationFact {
        +EString id
        +EBoolean isDefault
        +EBoolean guaranteesAllBranches
    }
    InitializationFact --> "1..1" EStructuralFeature : feature
    InitializationFact --> "1..1" BooleanExpression : condition
    class ConstructionOperation {
        +EString id
        +EString modality
        +EString requiredContext
    }
    ConstructionOperation --> "1..1" EClass : constructedClass
    ConstructionOperation --> "1..1" BooleanExpression : condition
    ConstructionOperation --> "1..1" EObject : sourceElement
    ConstructionOperation *-- "0..*" InitializationFact : initializations
    class ReferenceSiteCapability {
        +EString id
    }
    ReferenceSiteCapability --> "1..1" ReferenceSite : site
    ReferenceSiteCapability --> "0..1" Attachment : contextAttachment
    ReferenceSiteCapability --> "1..1" BooleanExpression : condition
    ReferenceSiteCapability --> "0..1" ScopeExpression : scopeExpr
    ReferenceSiteCapability --> "0..1" EAttribute : namingAttribute
    ReferenceSiteCapability --> "1..1" TerminalDefinition : acceptedTerminal
    class CapabilityModel {
        +EString id
    }
    CapabilityModel *-- "0..*" CapabilityFact : facts
    CapabilityModel *-- "0..*" ConstructionOperation : operations
    CapabilityModel *-- "0..*" ReferenceSiteCapability : sites
```

## Package `analysis` (`https://hlpl.org/ecore/analysis/1.0`)

```mermaid
classDiagram
    class OutcomeKind {
        <<enumeration>>
        COMPATIBLE
        INCOMPATIBLE
        UNDETERMINED
        UNSUPPORTED
    }
    class Obligation {
        +EString id
        +EString category
        +EString explanation
    }
    Obligation --> "1..1" BooleanExpression : applicability
    Obligation --> "1..1" BooleanExpression : passCondition
    Obligation --> "1..1" BooleanExpression : failCondition
    Obligation --> "1..1" BooleanExpression : unknownCondition
    Obligation --> "1..1" BooleanExpression : unsupportedCondition
    Obligation --> "0..*" EObject : origins
    class OutcomeRegion {
        +OutcomeKind outcome
        +EBoolean isSatisfiable
        +EString solverStatus
    }
    OutcomeRegion --> "1..1" BooleanExpression : condition
    class DerivedConstraint {
        +EString id
        +EString uvlText
    }
    DerivedConstraint --> "1..1" BooleanExpression : formula
    DerivedConstraint --> "0..*" Obligation : origins
    class Diagnostic {
        +EString id
        +EString severity
        +EString category
        +EString message
    }
    Diagnostic --> "0..1" BooleanExpression : condition
    Diagnostic --> "0..1" EObject : element
    class CompatibilityModel {
        +EString id
    }
    CompatibilityModel --> "1..1" LanguageFamily : family
    CompatibilityModel --> "1..1" ExpressionPool : expressionPool
    CompatibilityModel *-- "0..*" Obligation : obligations
    CompatibilityModel *-- "0..4" OutcomeRegion : outcomeRegions
    CompatibilityModel *-- "0..*" DerivedConstraint : derivedConstraints
    CompatibilityModel *-- "0..*" Diagnostic : diagnostics
    CompatibilityModel *-- "0..*" TraceLink : traces
```

## Package `product` (`https://hlpl.org/ecore/product/1.0`)

```mermaid
classDiagram
    class DocumentType {
        +EString id
        +EBoolean isRoot
    }
    DocumentType --> "1..1" Production : entryProduction
    DocumentType --> "1..1" EClass : semanticType
    DocumentType --> "1..1" EClass : ownerType
    DocumentType --> "0..1" EReference : containment
    DocumentType --> "0..*" Attachment : rootBindings
    class DerivedLanguage {
        +EString id
        +OutcomeKind outcome
    }
    DerivedLanguage --> "1..1" FeatureConfiguration : configuration
    DerivedLanguage --> "0..1" EPackage : productPackage
    DerivedLanguage *-- "0..*" DocumentType : documentTypes
    DerivedLanguage *-- "0..*" GraphicalFragment : graphicalFragments
    DerivedLanguage *-- "0..*" GrammarFragment : grammarFragments
    DerivedLanguage *-- "0..*" IntegrationFragment : integrationFragments
    DerivedLanguage *-- "0..*" SemanticConstraint : semanticConstraints
    DerivedLanguage *-- "0..*" DesignIntention : intentions
    DerivedLanguage *-- "0..*" Refinement : appliedRefinements
    DerivedLanguage *-- "0..*" Diagnostic : diagnostics
    DerivedLanguage *-- "0..*" TraceLink : traces
    DerivedLanguage *-- "0..1" CapabilityModel : capabilities
```
