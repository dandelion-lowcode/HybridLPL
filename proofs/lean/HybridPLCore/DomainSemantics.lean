/-
  HybridPLCore.DomainSemantics: Finite relational domain-model semantics X,
  separating semantic values (`SemVal`) from concrete spellings (`Spelling`),
  enforcing containment/reference typing/cardinality in `Admissible`, and deriving
  reference contexts from X. Models are forests: there is no root object, any object may be
  top-level (no parent), containment gives at most one parent and is acyclic, and the global
  scope is the whole model.
-/
import HybridPLCore.LanguageSyntax

namespace HybridPLCore

/-- Semantic attribute values (distinct from concrete textual spellings). -/
inductive SemVal where
  | idVal (n : Nat)
  | freeStr (n : Nat)
  | intVal (z : Int)
  /-- Abstract token `n` of an opaque datatype `datatype`. -/
  | opaqueVal (datatype : String) (n : Nat)
  deriving DecidableEq, Repr

/-- Concrete textual tokens/spellings accepted by grammar terminals. -/
inductive Spelling where
  | identTok (n : Nat)
  | quotedIdTok (n : Nat)
  | quotedFreeTok (n : Nat)
  | intTok (z : Int)
  deriving DecidableEq, Repr

def acceptsSpelling (t : TerminalKind) (sp : Spelling) : Bool :=
  match t, sp with
  | .id, .identTok _ => true
  | .id, _ => false
  | .estring, .identTok _ => true
  | .estring, .quotedIdTok _ => true
  | .estring, .quotedFreeTok _ => true
  | .estring, .intTok _ => false
  | .eint, .intTok _ => true
  | .eint, _ => false

def decodeSpelling (t : TerminalKind) (sp : Spelling) : Option SemVal :=
  match t, sp with
  | .id, .identTok n => some (.idVal n)
  | .id, _ => none
  | .estring, .identTok n => some (.idVal n)
  | .estring, .quotedIdTok n => some (.idVal n)
  | .estring, .quotedFreeTok n => some (.freeStr n)
  | .estring, .intTok _ => none
  | .eint, .intTok z => some (.intVal z)
  | .eint, _ => none

def inLexDomain (d : LexDomain) (v : SemVal) : Bool :=
  match d, v with
  | .id, .idVal _ => true
  | .id, _ => false
  | .estring, .idVal _ => true
  | .estring, .freeStr _ => true
  | .estring, _ => false
  | .eint, .intVal _ => true
  | .eint, _ => false
  | .other d, .opaqueVal d' _ => d == d'
  | .other _, _ => false

def domainLeq (d : LexDomain) (t : TerminalKind) : Bool :=
  match d, t with
  | .id, .id => true
  | .id, .estring => true
  | .id, .eint => false
  | .estring, .estring => true
  | .estring, _ => false
  | .eint, .eint => true
  | .eint, _ => false
  | .other _, _ => false

theorem domainLeq_encodes_spelling (d : LexDomain) (t : TerminalKind) (v : SemVal)
    (hle : domainLeq d t = true) (hv : inLexDomain d v = true) :
    ∃ sp : Spelling, acceptsSpelling t sp = true ∧ decodeSpelling t sp = some v := by
  cases d <;> cases t <;> cases v <;> simp_all [domainLeq, inLexDomain] <;>
    first
    | exact ⟨.identTok _, rfl, rfl⟩
    | exact ⟨.quotedIdTok _, rfl, rfl⟩
    | exact ⟨.quotedFreeTok _, rfl, rfl⟩
    | exact ⟨.intTok _, rfl, rfl⟩

/-- Canonical semantic value for domain `d` parameterized by salt `k` (for distinct unique keys). -/
def sampleValForDomain (d : LexDomain) (k : Nat) : SemVal :=
  match d with
  | .id => .idVal k
  | .estring => .idVal k
  | .eint => .intVal (Int.ofNat k)
  | .other d => .opaqueVal d k

theorem sampleValForDomain_inLexDomain (d : LexDomain) (k : Nat) :
    inLexDomain d (sampleValForDomain d k) = true := by
  cases d <;> simp [sampleValForDomain, inLexDomain]

theorem sampleValForDomain_inj (d : LexDomain) {k1 k2 : Nat}
    (h : sampleValForDomain d k1 = sampleValForDomain d k2) : k1 = k2 := by
  cases d <;> simp [sampleValForDomain] at h <;> omega

/-- Hardest semantic value in domain `d` that exposes any terminal failing `domainLeq d t`. -/
def hardWitnessVal (d : LexDomain) : SemVal :=
  match d with
  | .id => .idVal 0
  | .estring => .freeStr 0
  | .eint => .intVal 0
  | .other d => .opaqueVal d 0

theorem hardWitnessVal_inLexDomain (d : LexDomain) :
    inLexDomain d (hardWitnessVal d) = true := by
  cases d <;> simp [hardWitnessVal, inLexDomain]

/-- No terminal decodes a value of an opaque datatype. -/
theorem opaque_not_decodable (d : String) (n : Nat) (t : TerminalKind) (sp : Spelling) :
    decodeSpelling t sp ≠ some (.opaqueVal d n) := by
  cases t <;> cases sp <;> simp [decodeSpelling]

theorem not_domainLeq_unencodable (d : LexDomain) (t : TerminalKind)
    (hnot : domainLeq d t = false) (sp : Spelling)
    (_hacc : acceptsSpelling t sp = true) :
    decodeSpelling t sp ≠ some (hardWitnessVal d) := by
  cases d <;> cases t <;> cases sp <;> simp_all [domainLeq, decodeSpelling, hardWitnessVal]

structure SemObj where
  oid : Nat
  cls : ClassId
  /-- `none` for top-level objects; `some (parentOid, containmentRefId)` for contained objects. -/
  parent : Option (Nat × RefId)
  attrs : AttrId → Option SemVal
  /-- Stored targets of each non-containment reference (a finite collection; order and repetition
      are irrelevant to the analysis). Single-valued references store at most one target. -/
  refs : RefId → List Nat

/-- Declared multiplicity of a non-containment reference: required references store at least one
    target and single-valued references at most one. -/
def RefMultiplicityOk (r : RefDecl) (xs : List Nat) : Prop :=
  (r.required = true → xs ≠ []) ∧ (r.upperBoundOne = true → xs.length ≤ 1)

instance (r : RefDecl) (xs : List Nat) : Decidable (RefMultiplicityOk r xs) := by
  unfold RefMultiplicityOk; infer_instance

theorem singleton_refMultiplicityOk (r : RefDecl) (oid : Nat) : RefMultiplicityOk r [oid] := by
  simp [RefMultiplicityOk]

/-- A finite model: a forest of objects (any object may be top-level). -/
structure DomainModel where
  objs : List SemObj

/-- A rank decreasing toward the parent excludes disconnected containment cycles.
    Required containment roles have a child. Every stored property belongs to the object's class. -/
def ClosedObjectGraphExact (A : AbstractSyntax) (X : DomainModel) : Prop :=
  (X.objs.map (·.oid)).Nodup ∧
  (∃ depth : Nat → Nat, ∀ o ∈ X.objs, ∀ p r, o.parent = some (p,r) → depth p < depth o.oid) ∧
  (∀ o ∈ X.objs, ∀ r ∈ A.refs, r.owner = o.cls → r.isContainment = true → r.required = true →
    ∃ y ∈ X.objs, y.parent = some (o.oid, r.id)) ∧
  (∀ o ∈ X.objs, ∀ k v, o.attrs k = some v → ∃ a ∈ A.attrs, a.id = k ∧ a.owner = o.cls) ∧
  (∀ o ∈ X.objs, ∀ k t, t ∈ o.refs k →
    ∃ r ∈ A.refs, r.id = k ∧ r.owner = o.cls ∧ r.isContainment = false)

/-- Conformance of `X` to `A` with exact class matching (no inheritance); coincides with
    `Admissible` on schemas without inheritance (`admissible_iff_exact`). -/
def AdmissibleExact (A : AbstractSyntax) (X : DomainModel) : Prop :=
  -- 1. Concrete declared classes
  (∀ o ∈ X.objs, ∃ c ∈ A.classes, c.id = o.cls ∧ c.isAbstract = false) ∧
  -- 2. Distinct OIDs
  (∀ o1 ∈ X.objs, ∀ o2 ∈ X.objs, o1.oid = o2.oid → o1 = o2) ∧
  -- 3. Typed containment & upperBoundOne containment cardinality
  (∀ o ∈ X.objs, ∀ pOid crId, o.parent = some (pOid, crId) →
    ∃ pObj ∈ X.objs, ∃ r ∈ A.refs,
      pObj.oid = pOid ∧ r.id = crId ∧ r.isContainment = true ∧
      pObj.cls = r.owner ∧ o.cls = r.target) ∧
  (∀ r ∈ A.refs, r.isContainment = true → r.upperBoundOne = true →
    ∀ pOid, ∀ o1 ∈ X.objs, ∀ o2 ∈ X.objs,
      o1.parent = some (pOid, r.id) → o2.parent = some (pOid, r.id) → o1.oid = o2.oid) ∧
  -- 4. Attribute typing, mandatory non-default presence, and disjunctive attribute invariants
  (∀ o ∈ X.objs, ∀ a ∈ A.attrs, a.owner = o.cls →
    (a.required = true → a.hasDefault = false → (o.attrs a.id).isSome) ∧
    (∀ v, o.attrs a.id = some v → inLexDomain a.domain v = true)) ∧
  (∀ inv ∈ A.disjAttrInvs, ∀ o ∈ X.objs, o.cls = inv.cls →
    ∃ k ∈ inv.attrs, (o.attrs k).isSome) ∧
  -- 5. Non-containment reference multiplicity and target typing
  (∀ o ∈ X.objs, ∀ r ∈ A.refs, r.owner = o.cls → r.isContainment = false →
    RefMultiplicityOk r (o.refs r.id) ∧
    (∀ tOid ∈ o.refs r.id, ∃ tObj ∈ X.objs, tObj.oid = tOid ∧ tObj.cls = r.target)) ∧
  -- 6. Key uniqueness (model-wide, among the instances of the owner class)
  (∀ a ∈ A.attrs, a.isUnique = true →
    ∀ o1 ∈ X.objs, ∀ o2 ∈ X.objs,
      o1.cls = a.owner → o2.cls = a.owner →
      ∀ v, o1.attrs a.id = some v → o2.attrs a.id = some v → o1.oid = o2.oid) ∧
  ClosedObjectGraphExact A X

/-- Derived reference context: an object `u` in `X` owns a non-containment reference `rid`. -/
def IsRefContextForExact (A : AbstractSyntax) (X : DomainModel) (rid : RefId) (u : SemObj) : Prop :=
  u ∈ X.objs ∧ ∃ r ∈ A.refs, r.id = rid ∧ r.isContainment = false ∧ u.cls = r.owner


def inScopeRel (sc : ScopeKind) (u : SemObj) (x : SemObj) : Bool :=
  match sc with
  | .global => true
  | .containerLocal =>
    (x.parent.map Prod.fst == some u.oid) ||
    (x.parent.isSome && x.parent.map Prod.fst == u.parent.map Prod.fst)

/-- Relational name resolution for terminal `t` and concrete spelling `sp` from referrer `u`. -/
def ResolvesTo (sc : ScopeKind) (na : AttrId) (t : TerminalKind)
    (u : SemObj) (sp : Spelling) (y : SemObj) : Prop :=
  acceptsSpelling t sp = true ∧
  ∃ v, decodeSpelling t sp = some v ∧ y.attrs na = some v ∧
  inScopeRel sc u y = true

/-- Unique resolution of object `x` at site `s` from referrer `u` using some terminal `t ∈ s.terminals`
    and concrete spelling `sp`. -/
def ResolvesUniquelyAtSiteExact (s : RefSite) (sc : ScopeKind) (na : AttrId)
    (X : DomainModel) (u : SemObj) (x : SemObj) : Prop :=
  ∃ t ∈ s.terminals, ∃ sp : Spelling,
    ResolvesTo sc na t u sp x ∧
    (∀ y ∈ X.objs, y.cls = s.targetClass → ResolvesTo sc na t u sp y → y.oid = x.oid)

/-! ### Semantics with inheritance

Objects are typed by conformance (`AbstractSyntax.conforms`): an object of class `c` is an
instance of every class to which `c` conforms, inherits the features of those classes, and
may fill containments and references typed by them. -/

/-- `ClosedObjectGraphExact` with conformance. -/
def ClosedObjectGraph (A : AbstractSyntax) (X : DomainModel) : Prop :=
  (X.objs.map (·.oid)).Nodup ∧
  (∃ depth : Nat → Nat, ∀ o ∈ X.objs, ∀ p r, o.parent = some (p,r) → depth p < depth o.oid) ∧
  (∀ o ∈ X.objs, ∀ r ∈ A.refs, A.conforms o.cls r.owner = true → r.isContainment = true →
    r.required = true → ∃ y ∈ X.objs, y.parent = some (o.oid, r.id)) ∧
  (∀ o ∈ X.objs, ∀ k v, o.attrs k = some v →
    ∃ a ∈ A.attrs, a.id = k ∧ A.conforms o.cls a.owner = true) ∧
  (∀ o ∈ X.objs, ∀ k t, t ∈ o.refs k →
    ∃ r ∈ A.refs, r.id = k ∧ A.conforms o.cls r.owner = true ∧ r.isContainment = false)

/-- Independent relational conformance of a finite object graph `X` to abstract syntax `A`. -/
def Admissible (A : AbstractSyntax) (X : DomainModel) : Prop :=
  -- 1. Concrete declared classes
  (∀ o ∈ X.objs, ∃ c ∈ A.classes, c.id = o.cls ∧ c.isAbstract = false) ∧
  -- 2. Distinct OIDs
  (∀ o1 ∈ X.objs, ∀ o2 ∈ X.objs, o1.oid = o2.oid → o1 = o2) ∧
  -- 3. Typed containment & upperBoundOne containment cardinality
  (∀ o ∈ X.objs, ∀ pOid crId, o.parent = some (pOid, crId) →
    ∃ pObj ∈ X.objs, ∃ r ∈ A.refs,
      pObj.oid = pOid ∧ r.id = crId ∧ r.isContainment = true ∧
      A.conforms pObj.cls r.owner = true ∧ A.conforms o.cls r.target = true) ∧
  (∀ r ∈ A.refs, r.isContainment = true → r.upperBoundOne = true →
    ∀ pOid, ∀ o1 ∈ X.objs, ∀ o2 ∈ X.objs,
      o1.parent = some (pOid, r.id) → o2.parent = some (pOid, r.id) → o1.oid = o2.oid) ∧
  -- 4. Attribute typing, mandatory non-default presence, and disjunctive attribute invariants
  (∀ o ∈ X.objs, ∀ a ∈ A.attrs, A.conforms o.cls a.owner = true →
    (a.required = true → a.hasDefault = false → (o.attrs a.id).isSome) ∧
    (∀ v, o.attrs a.id = some v → inLexDomain a.domain v = true)) ∧
  (∀ inv ∈ A.disjAttrInvs, ∀ o ∈ X.objs, A.conforms o.cls inv.cls = true →
    ∃ k ∈ inv.attrs, (o.attrs k).isSome) ∧
  -- 5. Non-containment reference multiplicity and target typing
  (∀ o ∈ X.objs, ∀ r ∈ A.refs, A.conforms o.cls r.owner = true → r.isContainment = false →
    RefMultiplicityOk r (o.refs r.id) ∧
    (∀ tOid ∈ o.refs r.id,
      ∃ tObj ∈ X.objs, tObj.oid = tOid ∧ A.conforms tObj.cls r.target = true)) ∧
  -- 6. Key uniqueness (Ecore `iD`): model-wide, among all instances of the owner class
  (∀ a ∈ A.attrs, a.isUnique = true →
    ∀ o1 ∈ X.objs, ∀ o2 ∈ X.objs,
      A.conforms o1.cls a.owner = true → A.conforms o2.cls a.owner = true →
      ∀ v, o1.attrs a.id = some v → o2.attrs a.id = some v → o1.oid = o2.oid) ∧
  ClosedObjectGraph A X

/-- Derived reference context: an object `u` in `X` is an instance of the owner of `rid`. -/
def IsRefContextFor (A : AbstractSyntax) (X : DomainModel) (rid : RefId) (u : SemObj) : Prop :=
  u ∈ X.objs ∧ ∃ r ∈ A.refs, r.id = rid ∧ r.isContainment = false ∧ A.conforms u.cls r.owner = true

def HasRefContext (A : AbstractSyntax) (X : DomainModel) (rid : RefId) : Prop :=
  ∃ u, IsRefContextFor A X rid u

/-- Unique resolution of object `x` at site `s` from referrer `u`: some terminal and spelling
    resolve to `x`, and to no other instance of the target class of `s`. -/
def ResolvesUniquelyAtSite (A : AbstractSyntax) (s : RefSite) (sc : ScopeKind) (na : AttrId)
    (X : DomainModel) (u : SemObj) (x : SemObj) : Prop :=
  ∃ t ∈ s.terminals, ∃ sp : Spelling,
    ResolvesTo sc na t u sp x ∧
    (∀ y ∈ X.objs, A.conforms y.cls s.targetClass = true → ResolvesTo sc na t u sp y →
      y.oid = x.oid)

theorem closedObjectGraph_iff_exact {A : AbstractSyntax} (h : A.NoInheritance) (X : DomainModel) :
    ClosedObjectGraph A X ↔ ClosedObjectGraphExact A X := by
  simp only [ClosedObjectGraph, ClosedObjectGraphExact, A.conforms_iff_eq h]
  constructor <;> rintro ⟨h1, h2, h3, h4, h5⟩ <;> refine ⟨h1, h2, ?_, ?_, ?_⟩
  · intro o ho r hr hown; exact h3 o ho r hr hown.symm
  · intro o ho k v hv; obtain ⟨a, ha, hid, hown⟩ := h4 o ho k v hv; exact ⟨a, ha, hid, hown.symm⟩
  · intro o ho k t hk; obtain ⟨r, hr, hid, hown, hc⟩ := h5 o ho k t hk; exact ⟨r, hr, hid, hown.symm, hc⟩
  · intro o ho r hr hown; exact h3 o ho r hr hown.symm
  · intro o ho k v hv; obtain ⟨a, ha, hid, hown⟩ := h4 o ho k v hv; exact ⟨a, ha, hid, hown.symm⟩
  · intro o ho k t hk; obtain ⟨r, hr, hid, hown, hc⟩ := h5 o ho k t hk; exact ⟨r, hr, hid, hown.symm, hc⟩

/-- Without inheritance, conformance is equality and `Admissible` is `AdmissibleExact`. -/
theorem admissible_iff_exact {A : AbstractSyntax} (h : A.NoInheritance) (X : DomainModel) :
    Admissible A X ↔ AdmissibleExact A X := by
  have hc := fun c d => A.conforms_iff_eq (c := c) (d := d) h
  simp only [Admissible, AdmissibleExact, hc, closedObjectGraph_iff_exact h]
  constructor
  · rintro ⟨h3, h4, h5, h6, h7, h8, h9, h10, h11⟩
    refine ⟨h3, h4, ?_, h6, ?_, ?_, ?_, ?_, h11⟩
    · intro o ho p c hp; obtain ⟨q, hq, r, hr, a, b, d, e, f⟩ := h5 o ho p c hp
      exact ⟨q, hq, r, hr, a, b, d, e, f⟩
    · intro o ho a ha hown; exact h7 o ho a ha hown.symm
    · intro inv hinv o ho hcls; exact h8 inv hinv o ho hcls
    · intro o ho r hr hown; exact h9 o ho r hr hown.symm
    · intro a ha hu o1 h1 o2 h2 c1 c2; exact h10 a ha hu o1 h1 o2 h2 c1 c2
  · rintro ⟨h3, h4, h5, h6, h7, h8, h9, h10, h11⟩
    refine ⟨h3, h4, ?_, h6, ?_, ?_, ?_, ?_, h11⟩
    · intro o ho p c hp; obtain ⟨q, hq, r, hr, a, b, d, e, f⟩ := h5 o ho p c hp
      exact ⟨q, hq, r, hr, a, b, d, e, f⟩
    · intro o ho a ha hown; exact h7 o ho a ha hown.symm
    · intro inv hinv o ho hcls; exact h8 inv hinv o ho hcls
    · intro o ho r hr hown; exact h9 o ho r hr hown.symm
    · intro a ha hu o1 h1 o2 h2 c1 c2; exact h10 a ha hu o1 h1 o2 h2 c1 c2

theorem isRefContextFor_iff_exact {A : AbstractSyntax} (h : A.NoInheritance) (X : DomainModel)
    (rid : RefId) (u : SemObj) : IsRefContextFor A X rid u ↔ IsRefContextForExact A X rid u := by
  simp only [IsRefContextFor, IsRefContextForExact, A.conforms_iff_eq h]

theorem resolvesUniquelyAtSite_iff_exact {A : AbstractSyntax} (h : A.NoInheritance) (s : RefSite)
    (sc : ScopeKind) (na : AttrId) (X : DomainModel) (u x : SemObj) :
    ResolvesUniquelyAtSite A s sc na X u x ↔ ResolvesUniquelyAtSiteExact s sc na X u x := by
  simp only [ResolvesUniquelyAtSite, ResolvesUniquelyAtSiteExact, A.conforms_iff_eq h]

/-- Structural condition under which attribute `na` is semantically forced present
    (`(o.attrs na.id).isSome`) on every object of class `na.owner` in any `Admissible A X`:
    either directly via `required && !hasDefault`, or via a presence invariant of `na.owner`
    that lists only `na`. -/
def isAttrForcedPresent (A : AbstractSyntax) (na : AttrDecl) : Bool :=
  (na.required && !na.hasDefault) ||
  A.disjAttrInvs.any (fun inv => inv.cls == na.owner && inv.attrs.all (· == na.id))

theorem forcedPresent_implies_isSome {A : AbstractSyntax} {X : DomainModel}
    (hadm : Admissible A X) {na : AttrDecl} (hna : na ∈ A.attrs)
    (hforced : isAttrForcedPresent A na = true)
    {o : SemObj} (ho : o ∈ X.objs) (hocls : A.conforms o.cls na.owner = true) :
    (o.attrs na.id).isSome = true := by
  obtain ⟨_, _, _, _, hattrs, hdisj, _, _, _⟩ := hadm
  simp only [isAttrForcedPresent, Bool.or_eq_true, Bool.and_eq_true, Bool.not_eq_true',
    List.any_eq_true, List.all_eq_true, beq_iff_eq] at hforced
  rcases hforced with ⟨hreq, hndef⟩ | ⟨inv, hinv, hinvCls, hall⟩
  · exact (hattrs o ho na hna hocls).1 hreq hndef
  · obtain ⟨k, hk, hsome⟩ := hdisj inv hinv o ho (hinvCls ▸ hocls)
    rwa [hall k hk] at hsome

/-- Terminal alternatives are decoding-coherent on overlapping concrete spellings:
    if two terminals both decode `sp`, they yield the exact same semantic value. -/
theorem decodeSpelling_coherent (t1 t2 : TerminalKind) (sp : Spelling) (v1 v2 : SemVal)
    (h1 : decodeSpelling t1 sp = some v1) (h2 : decodeSpelling t2 sp = some v2) :
    v1 = v2 := by
  cases t1 <;> cases t2 <;> cases sp <;> simp_all [decodeSpelling]

/-- `hardWitnessVal d` never collides with `sampleValForDomain d (k + 1)` for any `k`. -/
theorem hardWitnessVal_ne_sampleValSucc (d : LexDomain) (k : Nat) :
    hardWitnessVal d ≠ sampleValForDomain d (k + 1) := by
  cases d <;> simp [hardWitnessVal, sampleValForDomain] <;> omega

/-- One `hardWitnessVal d` simultaneously defeats every terminal failing `domainLeq d t`. -/
theorem hardWitnessVal_defeats_noncovering (d : LexDomain) (ts : List TerminalKind)
    (hfail : ∀ t ∈ ts, domainLeq d t = false) :
    ∀ t ∈ ts, ∀ sp : Spelling, acceptsSpelling t sp = true →
      decodeSpelling t sp ≠ some (hardWitnessVal d) := by
  intro t ht sp hacc
  exact not_domainLeq_unencodable d t (hfail t ht) sp hacc

theorem AbstractSyntax.meets_eq_beq {A : AbstractSyntax} (h : A.NoInheritance) (c d : ClassId) :
    A.meets c d = (c == d) := by
  rw [Bool.eq_iff_iff, A.meets_iff_eq h, beq_iff_eq]

end HybridPLCore
