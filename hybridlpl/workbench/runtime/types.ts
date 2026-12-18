/**
 * Shared TypeScript domain, descriptor, and ecore.js facade interfaces.
 */

export interface EcoreListLike<T = EcoreObjectLike> {
  array(): T[];
  add(item: T): void;
  remove(item: T): void;
  contains(item: T): boolean;
  clear(): void;
}

export interface EcoreFeatureLike {
  eClass: EcoreClassifierLike;
  get(prop: "name"): string;
  get(prop: "containment"): boolean;
  get(prop: "lowerBound"): number | string | undefined;
  get(prop: "upperBound"): number | string | undefined;
  get(prop: "eType"): EcoreClassifierLike | null | undefined;
  get(prop: string): unknown;
}

export interface EcoreClassifierLike {
  eClass: EcoreClassifierLike;
  create(): EcoreObjectLike;
  get(prop: "name"): string;
  get(prop: "eStructuralFeatures"): EcoreListLike<EcoreFeatureLike>;
  get(prop: "eAllStructuralFeatures"): EcoreListLike<EcoreFeatureLike>;
  get(prop: "eSuperTypes"): EcoreListLike<EcoreClassifierLike>;
  get(prop: string): unknown;
}

export interface EcoreObjectLike {
  eClass: EcoreClassifierLike;
  eContainer?: EcoreObjectLike | null;
  eContainingFeature?: EcoreFeatureLike | null;
  get(prop: string): unknown;
  set(prop: string, val: unknown): void;
}

export interface EcorePackageLike extends EcoreObjectLike {
  get(prop: "name"): string;
  get(prop: "nsURI"): string;
  get(prop: "eClassifiers"): EcoreListLike<EcoreClassifierLike>;
  get(prop: string): unknown;
}

export interface EcoreResourceLike {
  get(prop: "contents"): EcoreListLike<EcoreObjectLike>;
  to(fmt: unknown, indent?: boolean): string;
  parse(data: string, fmt?: unknown): void;
}

export interface EcoreResourceSetLike {
  create(opts: { uri: string }): EcoreResourceLike;
}

export interface AttrDef {
  name: string;
  type: string;
  required?: boolean;
  default?: unknown;
  lexical_domain?: string;
}

export interface RefDef {
  name: string;
  target: string;
  containment?: boolean;
  lower?: number;
  upper?: number | string;
}

export interface ClassDef {
  name: string;
  abstract?: boolean;
  supertypes?: string[];
  name_attribute?: string;
  attributes?: AttrDef[];
  references?: RefDef[];
}

export interface InvariantDef {
  id?: string;
  kind: string;
  target_class?: string;
  attribute?: string;
  domain?: string;
  owner_class?: string;
  /** PresenceConstraint: an instance of `owner_class` stores at least one of these attributes. */
  attributes?: string[];
}

export interface AbstractModel {
  name?: string;
  /** Class of the editor's session object. Models are forests (no root class); the session object is the
   *  top-level object that hosts the diagram and the session document (the former root role). */
  session_class: string;
  classes: ClassDef[];
  invariants?: InvariantDef[];
  integration?: IntegrationModel;
}

export interface TextualElement {
  kind: string;
  value?: string;
  feature?: string;
  target_class?: string;
  ref_terminal?: string;
  terminal?: string;
  terminals?: string[];
  site_id?: string;
  operator?: string;
}

export interface TextualRule {
  name: string;
  constructs_class?: string;
  elements?: TextualElement[];
}

export interface TextualModel {
  rules?: TextualRule[];
  terminals?: Array<{ name: string; pattern: string; hidden?: boolean }>;
}

export interface MappingToolCapabilities {
  display?: boolean;
  create?: boolean;
  edit_label?: boolean;
  delete?: boolean;
}

export interface SprottyNodeDesc {
  id: string;
  domain_class: string;
  containment?: string;
  style?: string;
  label_attribute?: string | null;
  endpoint_eligible?: boolean;
  /** INPUT initializations of the mapping's create tool: the values the tool asks the user for. */
  create_inputs?: ToolInputDesc[];
  capabilities: MappingToolCapabilities;
}

export interface SprottyEdgeDesc {
  id: string;
  domain_class: string;
  containment?: string;
  style?: string;
  source_feature: string;
  target_feature: string;
  label_attribute?: string | null;
  /** INPUT initializations of the mapping's create tool: the values the tool asks the user for. */
  create_inputs?: ToolInputDesc[];
  capabilities: MappingToolCapabilities;
}

/** A create-tool initialization read from the user (`source_kind` INPUT). */
export interface ToolInputDesc {
  feature: string;
  input_domain: string | null;
}

/**
 * Reference edge: one edge per stored target of the non-containment reference
 * `domain_class.reference`, from the owner's node (drawn by `source_node`) to the target's node
 * (drawn by `target_node`). Connect adds a target (replaces it on a single-valued reference);
 * disconnect removes one.
 */
export interface SprottyRefEdgeDesc {
  id: string;
  domain_class: string;
  reference: string;
  target_class: string;
  source_node: string;
  target_node: string;
  style?: string;
  label_attribute?: string | null;
  capabilities: { display?: boolean; connect?: boolean; disconnect?: boolean };
}

export interface SprottyDescriptor {
  nodes: SprottyNodeDesc[];
  edges: SprottyEdgeDesc[];
  reference_edges?: SprottyRefEdgeDesc[];
}

export interface RawGraphicalMapping {
  id: string;
  kind: string;
  domain_class: string;
  containment?: string;
  style?: string;
  labels?: string[];
  endpoint_eligible?: boolean;
  source_feature?: string;
  target_feature?: string;
  /** ReferenceEdgeMapping fields. */
  reference?: string;
  target_class?: string;
  source_node?: string;
  target_node?: string;
}

export interface RawToolInitialization {
  feature: string;
  source_kind: string;
  input_domain?: string | null;
  constant?: unknown;
}

export interface RawGraphicalTool {
  id: string;
  kind: string;
  mapping: string;
  initializations?: RawToolInitialization[];
}

export interface GraphicalModel {
  nodes?: SprottyNodeDesc[];
  edges?: SprottyEdgeDesc[];
  mappings?: RawGraphicalMapping[];
  tools?: RawGraphicalTool[];
}

export interface DocumentTypeDesc {
  id: string;
  /** The document of the session object (the editor's main document). */
  is_session_document?: boolean;
  /** Entry productions create top-level objects (no owner). */
  is_top_level?: boolean;
  entry_productions?: string[];
  semantic_type?: string;
  owner_type?: string;
  containment?: string | null;
  containment_feature?: string;
  entry_production?: string;
  file_extension?: string;
}

export interface ScopeDesc {
  id?: string;
  site_id?: string;
  reference_feature?: string;
  feature?: string;
  source_class?: string;
  target_class: string;
  naming_attribute: string;
  scope_kind?: string;
}

export interface IntegrationModel {
  document_types?: DocumentTypeDesc[];
  scopes?: ScopeDesc[];
  cross_notation_scopes?: ScopeDesc[];
  constraints?: InvariantDef[];
}

export interface ProductDescriptor {
  id?: string;
  outcome?: string;
  runnable?: boolean;
  ecore_nsuri?: string;
  session_class: string;
  classes: ClassDef[];
  features?: Record<string, boolean>;
  experimental_invalid_override?: boolean;
  graphical?: GraphicalModel;
  textual?: TextualModel;
  integration?: IntegrationModel;
  document_types?: DocumentTypeDesc[];
}

export interface LspLogEntry {
  event: string;
  detail: unknown;
}
