/-
  HybridPLCore.LanguageSyntax: Technology-independent mathematical representation
  of a hybrid modeling language L = (A, G, T, I, D) and property/terminal refinements.
-/

namespace HybridPLCore

abbrev DeclId := String
abbrev ClassId := String
abbrev AttrId := String
abbrev RefId := String
abbrev ProdId := String
abbrev SiteId := String
abbrev ToolId := String
abbrev MappingId := String

inductive TerminalKind where
  | id
  | estring
  | eint
  deriving DecidableEq, Repr

inductive LexDomain where
  | id
  | estring
  | eint
  /-- Any other datatype (Boolean, floating point, enumeration, ...), tagged by its name. Its
      values are opaque: no terminal decodes them, so it never serves as a naming domain. -/
  | other (datatype : String)
  deriving DecidableEq, Repr

/-- Datatypes whose values are opaque to the lexical analysis. -/
def LexDomain.isOpaque : LexDomain → Bool
  | .other _ => true
  | _ => false

/-- Naming domains the analysis supports: identifiers and strings. Integer names are left
    unsupported (an `INT` terminal does not encode the negative integers of a signed datatype),
    and opaque datatypes have no textual decoding. -/
def LexDomain.isSupportedNaming : LexDomain → Bool
  | .id => true
  | .estring => true
  | _ => false

/-- Scope of a binding: `global` (all objects of the model) or `containerLocal`. -/
inductive ScopeKind where
  | global
  | containerLocal
  deriving DecidableEq, Repr

inductive InitMode where
  | atLeastOne
  | everyEnabled
  deriving DecidableEq, Repr

inductive AddrMode where
  | everyActiveSite
  | someActiveSiteAllTargets
  | everyTargetSomeSite
  deriving DecidableEq, Repr

structure ClassDecl where
  id : ClassId
  isAbstract : Bool := false
  /-- All superclasses of the class (the transitive closure, as in EMF `eAllSuperTypes`). -/
  supers : List ClassId := []
  deriving DecidableEq, Repr

structure AttrDecl where
  id : AttrId
  owner : ClassId
  domain : LexDomain
  required : Bool
  hasDefault : Bool
  /-- Key (Ecore `iD`): no two instances of the owner class in a model store the same value. -/
  isUnique : Bool
  deriving DecidableEq, Repr

structure RefDecl where
  id : RefId
  owner : ClassId
  target : ClassId
  isContainment : Bool
  required : Bool
  upperBoundOne : Bool := false
  deriving DecidableEq, Repr

/-- Positive presence invariant: every instance of `cls` stores a value for at least one of `attrs`. -/
structure DisjAttrInv where
  cls : ClassId
  attrs : List AttrId
  deriving DecidableEq, Repr

/-- Abstract syntax. There is no root class: models are forests whose top-level objects may be
    instances of any class. -/
structure AbstractSyntax where
  classes : List ClassDecl
  attrs : List AttrDecl
  refs : List RefDecl
  disjAttrInvs : List DisjAttrInv := []
  deriving DecidableEq, Repr

structure NodeMapping where
  id : MappingId
  domainClass : ClassId
  containment : RefId
  labels : List AttrId
  shape : String := "box"
  /-- Whether edges can be drawn from or to the nodes of this mapping. -/
  isEndpoint : Bool := true
  deriving DecidableEq, Repr

structure EdgeMapping where
  id : MappingId
  domainClass : ClassId
  containment : RefId
  sourceRef : RefId
  targetRef : RefId
  labels : List AttrId
  lineStyle : String := "solid"
  deriving DecidableEq, Repr

/-- Reference-based edge: every stored target of the non-containment reference `ref` is drawn as
    an edge from the node of the owner (shown by node mapping `sourceNode`) to the node of the
    target (shown by node mapping `targetNode`); `labels` are attributes of the reference target
    shown on the edge. It is pure concrete syntax: it adds no capability fact (class or attribute
    representation, constructor, or site), so coverage, initialization (`RefDrawn`), and
    addressability are unaffected; only well-formedness constrains it. -/
structure RefEdgeMapping where
  id : MappingId
  ref : RefId
  sourceNode : MappingId
  targetNode : MappingId
  labels : List AttrId := []
  deriving DecidableEq, Repr

structure CreateTool where
  id : ToolId
  mappingId : MappingId
  domainClass : ClassId
  inits : List (AttrId × LexDomain)
  refInits : List RefId
  deriving DecidableEq, Repr

structure GraphicalSyntax where
  nodeMappings : List NodeMapping
  edgeMappings : List EdgeMapping
  tools : List CreateTool
  refEdgeMappings : List RefEdgeMapping := []
  deriving DecidableEq, Repr

structure AttrAssign where
  attr : AttrId
  terminals : List TerminalKind
  deriving DecidableEq, Repr

structure RefSite where
  id : SiteId
  ref : RefId
  targetClass : ClassId
  terminals : List TerminalKind
  deriving DecidableEq, Repr

structure Production where
  id : ProdId
  semanticType : ClassId
  calls : List ProdId
  assigns : List AttrAssign
  sites : List RefSite
  keywords : List String := []
  deriving DecidableEq, Repr

structure TextualSyntax where
  predefinedTerminals : List TerminalKind
  productions : List Production
  deriving DecidableEq, Repr

structure DocAttachment where
  id : DeclId
  entryProd : ProdId
  ownerClass : ClassId
  containment : RefId
  /-- The entry production creates top-level objects (no owner and containment). -/
  isTopLevel : Bool
  deriving DecidableEq, Repr

structure ScopeBinding where
  id : DeclId
  siteId : SiteId
  scope : ScopeKind
  namingAttr : AttrId
  deriving DecidableEq, Repr

structure IntegrationSpec where
  attachments : List DocAttachment
  scopes : List ScopeBinding
  deriving DecidableEq, Repr

structure RepReq where
  classId : ClassId
  attrOpt : Option AttrId
  deriving DecidableEq, Repr

structure ConstrReq where
  classId : ClassId
  mode : InitMode
  deriving DecidableEq, Repr

structure AddrReq where
  refId : RefId
  mode : AddrMode
  requireSite : Bool
  deriving DecidableEq, Repr

structure DesignIntentions where
  repReqs : List RepReq
  constrReqs : List ConstrReq
  addrReqs : List AddrReq
  internalAttrs : List AttrId := []
  deriving DecidableEq, Repr

structure SiteRefinement where
  siteId : SiteId
  terminals : List TerminalKind
  isRequired : Bool := true
  deriving DecidableEq, Repr

structure AttrRefinement where
  attrId : AttrId
  domain : LexDomain
  isRequired : Bool := true
  deriving DecidableEq, Repr

structure HybridLanguage where
  abs : AbstractSyntax
  graph : GraphicalSyntax
  text : TextualSyntax
  integ : IntegrationSpec
  intents : DesignIntentions
  deriving DecidableEq, Repr

/-- The language `L` with its reference edges replaced by `rs` (everything else unchanged). -/
def HybridLanguage.withRefEdges (L : HybridLanguage) (rs : List RefEdgeMapping) : HybridLanguage :=
  {L with graph := {L.graph with refEdgeMappings := rs}}

/-- Class conformance: `c` conforms to `d` when `c = d` or a declaration of `c`
    lists `d` among its superclasses. -/
def AbstractSyntax.conforms (A : AbstractSyntax) (c d : ClassId) : Bool :=
  c == d || A.classes.any (fun k => k.id == c && k.supers.any (· == d))

/-- Classes `c` and `d` meet when they are equal or some declared class conforms to both,
    i.e. an object may be an instance of both. -/
def AbstractSyntax.meets (A : AbstractSyntax) (c d : ClassId) : Bool :=
  c == d || A.classes.any (fun k => A.conforms k.id c && A.conforms k.id d)

/-- No declared class has a superclass. -/
def AbstractSyntax.NoInheritance (A : AbstractSyntax) : Prop :=
  ∀ k ∈ A.classes, k.supers = []

instance (A : AbstractSyntax) : Decidable A.NoInheritance := by
  unfold AbstractSyntax.NoInheritance; infer_instance

@[simp] theorem AbstractSyntax.conforms_self (A : AbstractSyntax) (c : ClassId) :
    A.conforms c c = true := by
  simp [AbstractSyntax.conforms]

theorem AbstractSyntax.conforms_of_eq (A : AbstractSyntax) {c d : ClassId} (h : c = d) :
    A.conforms c d = true := by
  subst h; simp

theorem AbstractSyntax.conforms_iff_eq {A : AbstractSyntax} (h : A.NoInheritance) {c d : ClassId} :
    A.conforms c d = true ↔ c = d := by
  constructor
  · intro hc
    simp only [AbstractSyntax.conforms, Bool.or_eq_true, beq_iff_eq, List.any_eq_true,
      Bool.and_eq_true] at hc
    rcases hc with hc | ⟨k, hk, _, s, hs, _⟩
    · exact hc
    · simp [h k hk] at hs
  · exact A.conforms_of_eq

theorem AbstractSyntax.meets_self (A : AbstractSyntax) (c : ClassId) : A.meets c c = true := by
  simp [AbstractSyntax.meets]

/-- An instance of a declared class `k` that conforms to `c` and `d` witnesses that they meet. -/
theorem AbstractSyntax.meets_of_common (A : AbstractSyntax) {k : ClassDecl} (hk : k ∈ A.classes)
    {c d : ClassId} (hc : A.conforms k.id c = true) (hd : A.conforms k.id d = true) :
    A.meets c d = true := by
  simp only [AbstractSyntax.meets, Bool.or_eq_true, List.any_eq_true, Bool.and_eq_true]
  exact Or.inr ⟨k, hk, hc, hd⟩

theorem AbstractSyntax.meets_iff_eq {A : AbstractSyntax} (h : A.NoInheritance) {c d : ClassId} :
    A.meets c d = true ↔ c = d := by
  constructor
  · intro hm
    simp only [AbstractSyntax.meets, Bool.or_eq_true, beq_iff_eq, List.any_eq_true,
      Bool.and_eq_true, A.conforms_iff_eq h] at hm
    rcases hm with hm | ⟨k, _, h1, h2⟩
    · exact hm
    · exact h1.symm.trans h2
  · intro he; subst he; exact A.meets_self c

/-- Every declared class conforming to `c` conforms to `d`: every instance of `c` is an
    instance of `d`, so it inherits the features of `d`. -/
def AbstractSyntax.inherits (A : AbstractSyntax) (c d : ClassId) : Bool :=
  A.classes.all (fun k => !(A.conforms k.id c) || A.conforms k.id d)

theorem AbstractSyntax.conforms_of_inherits (A : AbstractSyntax) {c d : ClassId}
    (h : A.inherits c d = true) {k : ClassDecl} (hk : k ∈ A.classes) (hc : A.conforms k.id c = true) :
    A.conforms k.id d = true := by
  simp only [AbstractSyntax.inherits, List.all_eq_true, Bool.or_eq_true, Bool.not_eq_true'] at h
  rcases h k hk with h | h
  · simp [hc] at h
  · exact h

theorem AbstractSyntax.inherits_iff_eq {A : AbstractSyntax} (h : A.NoInheritance) {c d : ClassId}
    (hc : ∃ k ∈ A.classes, k.id = c) : A.inherits c d = true ↔ c = d := by
  obtain ⟨k, hk, hkid⟩ := hc
  constructor
  · intro hi
    have := A.conforms_of_inherits hi hk (A.conforms_of_eq hkid)
    exact hkid ▸ (A.conforms_iff_eq h).mp this
  · intro he; subst he
    simp [AbstractSyntax.inherits, List.all_eq_true]

/-- Executable pairwise distinctness check on string identifier lists. -/
def listIdsNodup : List String → Bool
  | [] => true
  | k :: rest => !(rest.any (· == k)) && listIdsNodup rest

theorem listIdsNodup_iff_nodup (ks : List String) :
    listIdsNodup ks = true ↔ ks.Nodup := by
  induction ks with
  | nil => simp [listIdsNodup]
  | cons k rest ih =>
    simp [listIdsNodup, Bool.and_eq_true, List.any_eq_false, beq_iff_eq, ih]
    grind

end HybridPLCore
