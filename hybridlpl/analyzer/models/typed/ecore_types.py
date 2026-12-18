"""Auto-generated Python Protocol types from metamodels/ecore/*.ecore.

DO NOT EDIT MANUALLY. Regenerate via: uv run python -m models.generate_types
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal, Protocol, overload

from pyecore.ecore import (
    EAttribute,
    EClass,
    EObject,
    EOrderedSet,
    EPackage,
    EReference,
    EStructuralFeature,
)

class EObjectProtocol(Protocol):
    eClass: EClass
    eResource: Any
    eContents: EOrderedSet[EObject]
    def eContainer(self) -> EObject | None: ...
    def eGet(self, feature: EStructuralFeature | str) -> Any: ...
    def eSet(self, feature: EStructuralFeature | str, value: Any) -> None: ...
    def eIsSet(self, feature: EStructuralFeature | str) -> bool: ...

class Feature(EObjectProtocol, Protocol):
    id: str
    name: str
    isRoot: bool

class FeatureGroup(EObjectProtocol, Protocol):
    id: str
    kind: str
    parent: Feature
    children: EOrderedSet[Feature]

class BooleanExpression(EObjectProtocol, Protocol):
    id: str

class Constant(BooleanExpression, Protocol):
    value: bool

class FeatureRef(BooleanExpression, Protocol):
    feature: Feature

class Not(BooleanExpression, Protocol):
    operand: BooleanExpression

class And(BooleanExpression, Protocol):
    operands: EOrderedSet[BooleanExpression]

class Or(BooleanExpression, Protocol):
    operands: EOrderedSet[BooleanExpression]

class Implies(BooleanExpression, Protocol):
    left: BooleanExpression
    right: BooleanExpression

class Iff(BooleanExpression, Protocol):
    left: BooleanExpression
    right: BooleanExpression

class ExpressionPool(EObjectProtocol, Protocol):
    id: str
    expressions: EOrderedSet[BooleanExpression]

class FeatureModel(EObjectProtocol, Protocol):
    id: str
    name: str
    uvlPath: str | None
    features: EOrderedSet[Feature]
    groups: EOrderedSet[FeatureGroup]
    constraints: EOrderedSet[BooleanExpression]

class FeatureSelection(EObjectProtocol, Protocol):
    feature: Feature
    selected: bool

class FeatureConfiguration(EObjectProtocol, Protocol):
    id: str
    featureModel: FeatureModel
    selections: EOrderedSet[FeatureSelection]

class ScopeExpression(EObjectProtocol, Protocol):
    id: str
    kind: str
    steps: EOrderedSet[NavigationStep]

class GlobalSelector(ScopeExpression, Protocol):
    pass

class OwnerSelector(ScopeExpression, Protocol):
    pass

class EnclosingClassSelector(ScopeExpression, Protocol):
    enclosingClass: EClass

class NavigationStep(EObjectProtocol, Protocol):
    reference: EReference

class SemanticConstraint(EObjectProtocol, Protocol):
    id: str

class LexicalDomainConstraint(SemanticConstraint, Protocol):
    attribute: EAttribute
    domain: str

class UniqueNameConstraint(SemanticConstraint, Protocol):
    attribute: EAttribute
    context: ScopeExpression

class PresenceConstraint(SemanticConstraint, Protocol):
    owner: EClass
    attributes: EOrderedSet[EAttribute]

class DesignIntention(EObjectProtocol, Protocol):
    id: str

class RepresentationRequirement(DesignIntention, Protocol):
    element: EObject
    required: bool

class ConstructionRequirement(DesignIntention, Protocol):
    domainClass: EClass
    mode: str | None

class AddressabilityRequirement(DesignIntention, Protocol):
    reference: EReference
    intendedScope: ScopeExpression
    mode: str
    requireSite: bool

class VisibilityOverride(DesignIntention, Protocol):
    element: EObject
    visibility: str

class LabelMapping(EObjectProtocol, Protocol):
    id: str
    attribute: EAttribute

class GraphicalMapping(EObjectProtocol, Protocol):
    id: str
    domainClass: EClass
    containment: EReference | None
    style: str
    labels: EOrderedSet[LabelMapping]

class NodeMapping(GraphicalMapping, Protocol):
    isEndpointEligible: bool

class EdgeMapping(GraphicalMapping, Protocol):
    sourceFeature: EReference
    targetFeature: EReference
    sourceEndpoint: NodeMapping | None
    targetEndpoint: NodeMapping | None

class ReferenceEdgeMapping(GraphicalMapping, Protocol):
    reference: EReference
    sourceNode: NodeMapping
    targetNode: NodeMapping

class InputBinding(EObjectProtocol, Protocol):
    id: str
    domain: Any

class InitializationBinding(EObjectProtocol, Protocol):
    id: str
    feature: EStructuralFeature
    sourceKind: str
    inputBinding: InputBinding | None
    constantValue: str | None

class EditingTool(EObjectProtocol, Protocol):
    id: str
    mapping: GraphicalMapping

class CreateNode(EditingTool, Protocol):
    initializations: EOrderedSet[InitializationBinding]

class CreateEdge(EditingTool, Protocol):
    initializations: EOrderedSet[InitializationBinding]

class EditAttribute(EditingTool, Protocol):
    attribute: EAttribute
    inputBinding: InputBinding

class EditReference(EditingTool, Protocol):
    reference: EReference

class DeleteTool(EditingTool, Protocol):
    pass

class ConnectReference(EditingTool, Protocol):
    pass

class DisconnectReference(EditingTool, Protocol):
    pass

class GraphicalFragment(EObjectProtocol, Protocol):
    id: str
    name: str
    mappings: EOrderedSet[GraphicalMapping]
    tools: EOrderedSet[EditingTool]

class TerminalDefinition(EObjectProtocol, Protocol):
    id: str
    name: str
    pattern: str
    hidden: bool
    isPredefined: bool

class GrammarExpression(EObjectProtocol, Protocol):
    multiplicity: str

class Sequence(GrammarExpression, Protocol):
    elements: EOrderedSet[GrammarExpression]

class Alternative(GrammarExpression, Protocol):
    options: EOrderedSet[GrammarExpression]

class Keyword(GrammarExpression, Protocol):
    value: str

class Production(EObjectProtocol, Protocol):
    id: str
    name: str
    semanticType: EClass
    isEntryCandidate: bool
    body: GrammarExpression

class RuleCall(GrammarExpression, Protocol):
    target: Production

class AttributeAssignment(GrammarExpression, Protocol):
    id: str
    feature: EAttribute
    operator: str
    terminals: EOrderedSet[TerminalDefinition]

class ContainmentAssignment(GrammarExpression, Protocol):
    feature: EReference
    productionCall: Production
    operator: str

class ReferenceSite(GrammarExpression, Protocol):
    id: str
    feature: EReference
    targetType: EClass
    terminal: TerminalDefinition

class UnsupportedGrammarNode(GrammarExpression, Protocol):
    kind: str
    sourceSpan: str | None

class GrammarFragment(EObjectProtocol, Protocol):
    id: str
    name: str
    sourceUri: str | None
    terminals: EOrderedSet[TerminalDefinition]
    productions: EOrderedSet[Production]

class Attachment(EObjectProtocol, Protocol):
    id: str
    ownerType: EClass | None
    containment: EReference | None
    entryProduction: Production
    kind: str

class ScopeBinding(EObjectProtocol, Protocol):
    id: str
    site: ReferenceSite
    attachment: Attachment | None
    scopeExpr: ScopeExpression
    namingAttribute: EAttribute

class PresentationBinding(EObjectProtocol, Protocol):
    id: str
    attachment: Attachment
    mapping: GraphicalMapping
    placement: str

class IntegrationFragment(EObjectProtocol, Protocol):
    id: str
    name: str
    attachments: EOrderedSet[Attachment]
    scopes: EOrderedSet[ScopeBinding]
    presentations: EOrderedSet[PresentationBinding]

class AbstractContribution(EObjectProtocol, Protocol):
    id: str

class ClassifierContribution(AbstractContribution, Protocol):
    classifiers: EOrderedSet[EClass]
    targetNamespace: str | None

class ExtendClass(AbstractContribution, Protocol):
    target: EClass
    sourceCarrier: EClass
    features: EOrderedSet[EStructuralFeature]

class Refinement(EObjectProtocol, Protocol):
    id: str
    policy: str

class RestrictLexicalDomain(Refinement, Protocol):
    target: EAttribute
    domain: Any

class SetReferenceTerminal(Refinement, Protocol):
    target: ReferenceSite
    terminal: TerminalDefinition

class LanguageModule(EObjectProtocol, Protocol):
    id: str
    name: str
    abstractContributions: EOrderedSet[AbstractContribution]
    graphicalFragments: EOrderedSet[GraphicalFragment]
    textualFragments: EOrderedSet[GrammarFragment]
    integrationFragments: EOrderedSet[IntegrationFragment]
    constraints: EOrderedSet[SemanticConstraint]
    intentions: EOrderedSet[DesignIntention]
    refinements: EOrderedSet[Refinement]
    requires: EOrderedSet[LanguageModule]

class ModuleActivation(EObjectProtocol, Protocol):
    id: str
    module: LanguageModule
    condition: BooleanExpression

class LanguageFamily(EObjectProtocol, Protocol):
    id: str
    name: str
    featureModel: FeatureModel
    expressionPool: ExpressionPool
    baseModule: LanguageModule
    modules: EOrderedSet[LanguageModule]
    activations: EOrderedSet[ModuleActivation]

class ConditionalDeclaration(EObjectProtocol, Protocol):
    id: str
    logicalKey: str
    role: str
    sourceElement: EObject
    activation: BooleanExpression
    availability: BooleanExpression
    modules: EOrderedSet[LanguageModule]

class ConditionalRelationship(EObjectProtocol, Protocol):
    id: str
    role: str
    source: ConditionalDeclaration
    target: ConditionalDeclaration
    activation: BooleanExpression

class ConditionalPropertyValue(EObjectProtocol, Protocol):
    id: str
    target: ConditionalDeclaration
    propertyName: str
    valueRepr: str
    valueObject: EObject | None
    activation: BooleanExpression

class PotentialConflict(EObjectProtocol, Protocol):
    id: str
    category: str
    declarations: EOrderedSet[ConditionalDeclaration]
    condition: BooleanExpression
    explanation: str

class TraceLink(EObjectProtocol, Protocol):
    id: str
    category: str
    sourceElement: EObject | None
    targetElement: EObject | None
    guard: BooleanExpression | None
    note: str | None

class VariabilityAwareLanguage(EObjectProtocol, Protocol):
    id: str
    family: LanguageFamily
    expressionPool: ExpressionPool
    declarations: EOrderedSet[ConditionalDeclaration]
    relationships: EOrderedSet[ConditionalRelationship]
    propertyValues: EOrderedSet[ConditionalPropertyValue]
    conflicts: EOrderedSet[PotentialConflict]
    traces: EOrderedSet[TraceLink]

class CapabilityFact(EObjectProtocol, Protocol):
    id: str
    condition: BooleanExpression
    subject: EObject | None
    provenance: EObject | None

class ClassRepresentation(CapabilityFact, Protocol):
    domainClass: EClass
    sourceElement: EObject

class FeatureRepresentation(CapabilityFact, Protocol):
    feature: EStructuralFeature
    sourceElement: EObject

class EndpointAvailability(CapabilityFact, Protocol):
    domainClass: EClass
    mapping: NodeMapping

class FeatureModification(CapabilityFact, Protocol):
    feature: EStructuralFeature
    tool: EditingTool

class NamingDomainFact(CapabilityFact, Protocol):
    attribute: EAttribute
    domain: Any
    isSemanticRestriction: bool

class InitializationFact(EObjectProtocol, Protocol):
    id: str
    feature: EStructuralFeature
    condition: BooleanExpression
    isDefault: bool
    guaranteesAllBranches: bool

class ConstructionOperation(EObjectProtocol, Protocol):
    id: str
    constructedClass: EClass
    condition: BooleanExpression
    modality: str
    sourceElement: EObject
    requiredContext: str | None
    initializations: EOrderedSet[InitializationFact]

class ReferenceSiteCapability(EObjectProtocol, Protocol):
    id: str
    site: ReferenceSite
    contextAttachment: Attachment | None
    condition: BooleanExpression
    scopeExpr: ScopeExpression | None
    namingAttribute: EAttribute | None
    acceptedTerminal: TerminalDefinition

class CapabilityModel(EObjectProtocol, Protocol):
    id: str
    facts: EOrderedSet[CapabilityFact]
    operations: EOrderedSet[ConstructionOperation]
    sites: EOrderedSet[ReferenceSiteCapability]

class Obligation(EObjectProtocol, Protocol):
    id: str
    category: str
    applicability: BooleanExpression
    passCondition: BooleanExpression
    failCondition: BooleanExpression
    unknownCondition: BooleanExpression
    unsupportedCondition: BooleanExpression
    explanation: str
    origins: EOrderedSet[EObject]

class OutcomeRegion(EObjectProtocol, Protocol):
    outcome: str
    condition: BooleanExpression
    isSatisfiable: bool
    solverStatus: str

class DerivedConstraint(EObjectProtocol, Protocol):
    id: str
    formula: BooleanExpression
    uvlText: str
    origins: EOrderedSet[Obligation]

class Diagnostic(EObjectProtocol, Protocol):
    id: str
    severity: str
    category: str
    message: str
    condition: BooleanExpression | None
    element: EObject | None

class CompatibilityModel(EObjectProtocol, Protocol):
    id: str
    family: LanguageFamily
    expressionPool: ExpressionPool
    obligations: EOrderedSet[Obligation]
    outcomeRegions: EOrderedSet[OutcomeRegion]
    derivedConstraints: EOrderedSet[DerivedConstraint]
    diagnostics: EOrderedSet[Diagnostic]
    traces: EOrderedSet[TraceLink]

class DocumentType(EObjectProtocol, Protocol):
    id: str
    entryProduction: Production
    semanticType: EClass
    ownerType: EClass | None
    containment: EReference | None
    isTopLevel: bool
    bindings: EOrderedSet[Attachment]

class DerivedLanguage(EObjectProtocol, Protocol):
    id: str
    configuration: FeatureConfiguration
    productPackage: EPackage | None
    outcome: Any
    documentTypes: EOrderedSet[DocumentType]
    graphicalFragments: EOrderedSet[GraphicalFragment]
    grammarFragments: EOrderedSet[GrammarFragment]
    integrationFragments: EOrderedSet[IntegrationFragment]
    semanticConstraints: EOrderedSet[SemanticConstraint]
    intentions: EOrderedSet[DesignIntention]
    appliedRefinements: EOrderedSet[Refinement]
    diagnostics: EOrderedSet[Diagnostic]
    traces: EOrderedSet[TraceLink]
    capabilities: CapabilityModel | None

class TypedCreateMixin:
    """Static overload signatures for MetamodelRegistry.create."""

    if TYPE_CHECKING:
        @overload
        def create(self, pkg_name: Literal["variability"], cls_name: Literal["Feature"], **kwargs: Any) -> Feature: ...
        @overload
        def create(self, pkg_name: Literal["variability"], cls_name: Literal["FeatureGroup"], **kwargs: Any) -> FeatureGroup: ...
        @overload
        def create(self, pkg_name: Literal["variability"], cls_name: Literal["BooleanExpression"], **kwargs: Any) -> BooleanExpression: ...
        @overload
        def create(self, pkg_name: Literal["variability"], cls_name: Literal["Constant"], **kwargs: Any) -> Constant: ...
        @overload
        def create(self, pkg_name: Literal["variability"], cls_name: Literal["FeatureRef"], **kwargs: Any) -> FeatureRef: ...
        @overload
        def create(self, pkg_name: Literal["variability"], cls_name: Literal["Not"], **kwargs: Any) -> Not: ...
        @overload
        def create(self, pkg_name: Literal["variability"], cls_name: Literal["And"], **kwargs: Any) -> And: ...
        @overload
        def create(self, pkg_name: Literal["variability"], cls_name: Literal["Or"], **kwargs: Any) -> Or: ...
        @overload
        def create(self, pkg_name: Literal["variability"], cls_name: Literal["Implies"], **kwargs: Any) -> Implies: ...
        @overload
        def create(self, pkg_name: Literal["variability"], cls_name: Literal["Iff"], **kwargs: Any) -> Iff: ...
        @overload
        def create(self, pkg_name: Literal["variability"], cls_name: Literal["ExpressionPool"], **kwargs: Any) -> ExpressionPool: ...
        @overload
        def create(self, pkg_name: Literal["variability"], cls_name: Literal["FeatureModel"], **kwargs: Any) -> FeatureModel: ...
        @overload
        def create(self, pkg_name: Literal["variability"], cls_name: Literal["FeatureSelection"], **kwargs: Any) -> FeatureSelection: ...
        @overload
        def create(self, pkg_name: Literal["variability"], cls_name: Literal["FeatureConfiguration"], **kwargs: Any) -> FeatureConfiguration: ...
        @overload
        def create(self, pkg_name: Literal["constraints"], cls_name: Literal["ScopeExpression"], **kwargs: Any) -> ScopeExpression: ...
        @overload
        def create(self, pkg_name: Literal["constraints"], cls_name: Literal["GlobalSelector"], **kwargs: Any) -> GlobalSelector: ...
        @overload
        def create(self, pkg_name: Literal["constraints"], cls_name: Literal["OwnerSelector"], **kwargs: Any) -> OwnerSelector: ...
        @overload
        def create(self, pkg_name: Literal["constraints"], cls_name: Literal["EnclosingClassSelector"], **kwargs: Any) -> EnclosingClassSelector: ...
        @overload
        def create(self, pkg_name: Literal["constraints"], cls_name: Literal["NavigationStep"], **kwargs: Any) -> NavigationStep: ...
        @overload
        def create(self, pkg_name: Literal["constraints"], cls_name: Literal["SemanticConstraint"], **kwargs: Any) -> SemanticConstraint: ...
        @overload
        def create(self, pkg_name: Literal["constraints"], cls_name: Literal["LexicalDomainConstraint"], **kwargs: Any) -> LexicalDomainConstraint: ...
        @overload
        def create(self, pkg_name: Literal["constraints"], cls_name: Literal["UniqueNameConstraint"], **kwargs: Any) -> UniqueNameConstraint: ...
        @overload
        def create(self, pkg_name: Literal["constraints"], cls_name: Literal["PresenceConstraint"], **kwargs: Any) -> PresenceConstraint: ...
        @overload
        def create(self, pkg_name: Literal["constraints"], cls_name: Literal["DesignIntention"], **kwargs: Any) -> DesignIntention: ...
        @overload
        def create(self, pkg_name: Literal["constraints"], cls_name: Literal["RepresentationRequirement"], **kwargs: Any) -> RepresentationRequirement: ...
        @overload
        def create(self, pkg_name: Literal["constraints"], cls_name: Literal["ConstructionRequirement"], **kwargs: Any) -> ConstructionRequirement: ...
        @overload
        def create(self, pkg_name: Literal["constraints"], cls_name: Literal["AddressabilityRequirement"], **kwargs: Any) -> AddressabilityRequirement: ...
        @overload
        def create(self, pkg_name: Literal["constraints"], cls_name: Literal["VisibilityOverride"], **kwargs: Any) -> VisibilityOverride: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["LabelMapping"], **kwargs: Any) -> LabelMapping: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["GraphicalMapping"], **kwargs: Any) -> GraphicalMapping: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["NodeMapping"], **kwargs: Any) -> NodeMapping: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["EdgeMapping"], **kwargs: Any) -> EdgeMapping: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["ReferenceEdgeMapping"], **kwargs: Any) -> ReferenceEdgeMapping: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["InputBinding"], **kwargs: Any) -> InputBinding: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["InitializationBinding"], **kwargs: Any) -> InitializationBinding: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["EditingTool"], **kwargs: Any) -> EditingTool: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["CreateNode"], **kwargs: Any) -> CreateNode: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["CreateEdge"], **kwargs: Any) -> CreateEdge: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["EditAttribute"], **kwargs: Any) -> EditAttribute: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["EditReference"], **kwargs: Any) -> EditReference: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["DeleteTool"], **kwargs: Any) -> DeleteTool: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["ConnectReference"], **kwargs: Any) -> ConnectReference: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["DisconnectReference"], **kwargs: Any) -> DisconnectReference: ...
        @overload
        def create(self, pkg_name: Literal["graphical"], cls_name: Literal["GraphicalFragment"], **kwargs: Any) -> GraphicalFragment: ...
        @overload
        def create(self, pkg_name: Literal["textual"], cls_name: Literal["TerminalDefinition"], **kwargs: Any) -> TerminalDefinition: ...
        @overload
        def create(self, pkg_name: Literal["textual"], cls_name: Literal["GrammarExpression"], **kwargs: Any) -> GrammarExpression: ...
        @overload
        def create(self, pkg_name: Literal["textual"], cls_name: Literal["Sequence"], **kwargs: Any) -> Sequence: ...
        @overload
        def create(self, pkg_name: Literal["textual"], cls_name: Literal["Alternative"], **kwargs: Any) -> Alternative: ...
        @overload
        def create(self, pkg_name: Literal["textual"], cls_name: Literal["Keyword"], **kwargs: Any) -> Keyword: ...
        @overload
        def create(self, pkg_name: Literal["textual"], cls_name: Literal["Production"], **kwargs: Any) -> Production: ...
        @overload
        def create(self, pkg_name: Literal["textual"], cls_name: Literal["RuleCall"], **kwargs: Any) -> RuleCall: ...
        @overload
        def create(self, pkg_name: Literal["textual"], cls_name: Literal["AttributeAssignment"], **kwargs: Any) -> AttributeAssignment: ...
        @overload
        def create(self, pkg_name: Literal["textual"], cls_name: Literal["ContainmentAssignment"], **kwargs: Any) -> ContainmentAssignment: ...
        @overload
        def create(self, pkg_name: Literal["textual"], cls_name: Literal["ReferenceSite"], **kwargs: Any) -> ReferenceSite: ...
        @overload
        def create(self, pkg_name: Literal["textual"], cls_name: Literal["UnsupportedGrammarNode"], **kwargs: Any) -> UnsupportedGrammarNode: ...
        @overload
        def create(self, pkg_name: Literal["textual"], cls_name: Literal["GrammarFragment"], **kwargs: Any) -> GrammarFragment: ...
        @overload
        def create(self, pkg_name: Literal["integration"], cls_name: Literal["Attachment"], **kwargs: Any) -> Attachment: ...
        @overload
        def create(self, pkg_name: Literal["integration"], cls_name: Literal["ScopeBinding"], **kwargs: Any) -> ScopeBinding: ...
        @overload
        def create(self, pkg_name: Literal["integration"], cls_name: Literal["PresentationBinding"], **kwargs: Any) -> PresentationBinding: ...
        @overload
        def create(self, pkg_name: Literal["integration"], cls_name: Literal["IntegrationFragment"], **kwargs: Any) -> IntegrationFragment: ...
        @overload
        def create(self, pkg_name: Literal["family"], cls_name: Literal["AbstractContribution"], **kwargs: Any) -> AbstractContribution: ...
        @overload
        def create(self, pkg_name: Literal["family"], cls_name: Literal["ClassifierContribution"], **kwargs: Any) -> ClassifierContribution: ...
        @overload
        def create(self, pkg_name: Literal["family"], cls_name: Literal["ExtendClass"], **kwargs: Any) -> ExtendClass: ...
        @overload
        def create(self, pkg_name: Literal["family"], cls_name: Literal["Refinement"], **kwargs: Any) -> Refinement: ...
        @overload
        def create(self, pkg_name: Literal["family"], cls_name: Literal["RestrictLexicalDomain"], **kwargs: Any) -> RestrictLexicalDomain: ...
        @overload
        def create(self, pkg_name: Literal["family"], cls_name: Literal["SetReferenceTerminal"], **kwargs: Any) -> SetReferenceTerminal: ...
        @overload
        def create(self, pkg_name: Literal["family"], cls_name: Literal["LanguageModule"], **kwargs: Any) -> LanguageModule: ...
        @overload
        def create(self, pkg_name: Literal["family"], cls_name: Literal["ModuleActivation"], **kwargs: Any) -> ModuleActivation: ...
        @overload
        def create(self, pkg_name: Literal["family"], cls_name: Literal["LanguageFamily"], **kwargs: Any) -> LanguageFamily: ...
        @overload
        def create(self, pkg_name: Literal["lifted"], cls_name: Literal["ConditionalDeclaration"], **kwargs: Any) -> ConditionalDeclaration: ...
        @overload
        def create(self, pkg_name: Literal["lifted"], cls_name: Literal["ConditionalRelationship"], **kwargs: Any) -> ConditionalRelationship: ...
        @overload
        def create(self, pkg_name: Literal["lifted"], cls_name: Literal["ConditionalPropertyValue"], **kwargs: Any) -> ConditionalPropertyValue: ...
        @overload
        def create(self, pkg_name: Literal["lifted"], cls_name: Literal["PotentialConflict"], **kwargs: Any) -> PotentialConflict: ...
        @overload
        def create(self, pkg_name: Literal["lifted"], cls_name: Literal["TraceLink"], **kwargs: Any) -> TraceLink: ...
        @overload
        def create(self, pkg_name: Literal["lifted"], cls_name: Literal["VariabilityAwareLanguage"], **kwargs: Any) -> VariabilityAwareLanguage: ...
        @overload
        def create(self, pkg_name: Literal["capabilities"], cls_name: Literal["CapabilityFact"], **kwargs: Any) -> CapabilityFact: ...
        @overload
        def create(self, pkg_name: Literal["capabilities"], cls_name: Literal["ClassRepresentation"], **kwargs: Any) -> ClassRepresentation: ...
        @overload
        def create(self, pkg_name: Literal["capabilities"], cls_name: Literal["FeatureRepresentation"], **kwargs: Any) -> FeatureRepresentation: ...
        @overload
        def create(self, pkg_name: Literal["capabilities"], cls_name: Literal["EndpointAvailability"], **kwargs: Any) -> EndpointAvailability: ...
        @overload
        def create(self, pkg_name: Literal["capabilities"], cls_name: Literal["FeatureModification"], **kwargs: Any) -> FeatureModification: ...
        @overload
        def create(self, pkg_name: Literal["capabilities"], cls_name: Literal["NamingDomainFact"], **kwargs: Any) -> NamingDomainFact: ...
        @overload
        def create(self, pkg_name: Literal["capabilities"], cls_name: Literal["InitializationFact"], **kwargs: Any) -> InitializationFact: ...
        @overload
        def create(self, pkg_name: Literal["capabilities"], cls_name: Literal["ConstructionOperation"], **kwargs: Any) -> ConstructionOperation: ...
        @overload
        def create(self, pkg_name: Literal["capabilities"], cls_name: Literal["ReferenceSiteCapability"], **kwargs: Any) -> ReferenceSiteCapability: ...
        @overload
        def create(self, pkg_name: Literal["capabilities"], cls_name: Literal["CapabilityModel"], **kwargs: Any) -> CapabilityModel: ...
        @overload
        def create(self, pkg_name: Literal["analysis"], cls_name: Literal["Obligation"], **kwargs: Any) -> Obligation: ...
        @overload
        def create(self, pkg_name: Literal["analysis"], cls_name: Literal["OutcomeRegion"], **kwargs: Any) -> OutcomeRegion: ...
        @overload
        def create(self, pkg_name: Literal["analysis"], cls_name: Literal["DerivedConstraint"], **kwargs: Any) -> DerivedConstraint: ...
        @overload
        def create(self, pkg_name: Literal["analysis"], cls_name: Literal["Diagnostic"], **kwargs: Any) -> Diagnostic: ...
        @overload
        def create(self, pkg_name: Literal["analysis"], cls_name: Literal["CompatibilityModel"], **kwargs: Any) -> CompatibilityModel: ...
        @overload
        def create(self, pkg_name: Literal["product"], cls_name: Literal["DocumentType"], **kwargs: Any) -> DocumentType: ...
        @overload
        def create(self, pkg_name: Literal["product"], cls_name: Literal["DerivedLanguage"], **kwargs: Any) -> DerivedLanguage: ...
        @overload
        def create(self, pkg_name: str, cls_name: str, **kwargs: Any) -> EObjectProtocol: ...
        def create(self, pkg_name: str, cls_name: str, **kwargs: Any) -> EObjectProtocol: ...
