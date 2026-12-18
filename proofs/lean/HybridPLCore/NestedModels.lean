/-
  HybridPLCore.NestedModels: the realizable schema fragment (`RealizableSchema`: distinct
  identifiers, concrete classes without superclasses, declared owners and endpoints, presence
  invariants over declared attributes, no opaque keys, and acyclic required containment), the
  mandatory completion of an object, the generic tree model `treeModel` over a set of positions,
  canonical position sets with the explicit size bound `modelBound`, and the canonical-model
  lemmas used by the exactness theorems.

  Models are forests, so every class has top-level instances: the canonical witness has one
  top-level object per class, closed under required containment, and adding a second top-level
  object of a class gives it two instances (`every_class_two_instances`). No class of a realizable
  schema has at most one instance in every admissible model (`no_single_instance_class`).
-/
import HybridPLCore.RealizableModels

namespace HybridPLCore

/-! ## 1. Realizable Schema Fragment -/

/-- A chain of `k` required containment roles starts at class `c`. -/
def mandWalk (A : AbstractSyntax) : Nat → ClassId → Bool
  | 0, _ => true
  | k + 1, c => A.refs.any (fun r =>
      (r.isContainment && r.required && r.owner == c) && mandWalk A k r.target)

/-- Realizable schema fragment: arbitrary finite lists of concrete classes, attributes,
    containment roles owned by any class (single-valued or multi-valued, optional or required,
    possibly recursive through optional roles), typed cross-references, keys, and presence
    invariants. The required containment graph is acyclic: no chain of `A.classes.length`
    required containment roles starts at a class. -/
structure RealizableSchema (A : AbstractSyntax) : Prop where
  classes_ids_nodup : (A.classes.map (·.id)).Nodup
  attrs_ids_nodup : (A.attrs.map (·.id)).Nodup
  refs_ids_nodup : (A.refs.map (·.id)).Nodup
  all_concrete : ∀ c ∈ A.classes, c.isAbstract = false
  mand_acyclic : ∀ c ∈ A.classes, mandWalk A A.classes.length c.id = false
  attr_owner_class : ∀ a ∈ A.attrs, ∃ c ∈ A.classes, c.id = a.owner
  ref_endpoints_class : ∀ r ∈ A.refs,
    (∃ c ∈ A.classes, c.id = r.owner) ∧ (∃ c ∈ A.classes, c.id = r.target)
  disj_inv_attrs : ∀ inv ∈ A.disjAttrInvs, inv.attrs ≠ [] ∧
    ∀ k ∈ inv.attrs, ∃ a ∈ A.attrs, a.id = k ∧ a.owner = inv.cls
  no_inheritance : A.NoInheritance
  /-- Keys never have an opaque datatype: the canonical witnesses would otherwise need more
      distinct values than a finite datatype (Boolean, enumeration) provides. -/
  opaque_keys : ∀ a ∈ A.attrs, a.domain.isOpaque = true → a.isUnique = false

/-- Executable Boolean recognizer for `RealizableSchema`. -/
def checkRealizable (A : AbstractSyntax) : Bool :=
  listIdsNodup (A.classes.map (·.id)) &&
  listIdsNodup (A.attrs.map (·.id)) &&
  listIdsNodup (A.refs.map (·.id)) &&
  A.classes.all (fun c => !c.isAbstract) &&
  A.classes.all (fun c => !mandWalk A A.classes.length c.id) &&
  A.attrs.all (fun a => A.classes.any (fun c => c.id == a.owner)) &&
  A.refs.all (fun r =>
    A.classes.any (fun c => c.id == r.owner) && A.classes.any (fun c => c.id == r.target)) &&
  A.disjAttrInvs.all (fun inv => inv.attrs != [] &&
    inv.attrs.all (fun k => A.attrs.any (fun a => a.id == k && a.owner == inv.cls))) &&
  A.classes.all (fun c => c.supers.isEmpty) &&
  A.attrs.all (fun a => !a.domain.isOpaque || !a.isUnique)

theorem checkRealizable_iff (A : AbstractSyntax) :
    checkRealizable A = true ↔ RealizableSchema A := by
  simp only [checkRealizable, Bool.and_eq_true, Bool.or_eq_true, Bool.not_eq_true',
    bne_iff_ne, beq_iff_eq, List.any_eq_true, List.all_eq_true, listIdsNodup_iff_nodup,
    List.isEmpty_iff]
  constructor
  · rintro ⟨⟨⟨⟨⟨⟨⟨⟨⟨hcnd, hand⟩, hrnd⟩, hconc⟩, hmand⟩, haown⟩, hrefs⟩, hdisj⟩, hnoinh⟩, hopq⟩
    refine ⟨hcnd, hand, hrnd, hconc, hmand, haown, hrefs, hdisj, hnoinh, ?_⟩
    intro a ha hop
    rcases hopq a ha with h | h
    · simp [h] at hop
    · simpa using h
  · intro h
    refine ⟨⟨⟨⟨⟨⟨⟨⟨⟨h.classes_ids_nodup, h.attrs_ids_nodup⟩, h.refs_ids_nodup⟩,
      h.all_concrete⟩, h.mand_acyclic⟩, h.attr_owner_class⟩,
      h.ref_endpoints_class⟩, h.disj_inv_attrs⟩, h.no_inheritance⟩, ?_⟩
    intro a ha
    cases hop : a.domain.isOpaque
    · exact Or.inl rfl
    · exact Or.inr (by simp [h.opaque_keys a ha hop])

/-- Every presence invariant of a realizable schema lists some declared attribute of its class. -/
theorem RealizableSchema.disj_witness {A : AbstractSyntax} (h : RealizableSchema A)
    {inv : DisjAttrInv} (hinv : inv ∈ A.disjAttrInvs) :
    ∃ a ∈ A.attrs, a.id ∈ inv.attrs ∧ a.owner = inv.cls := by
  obtain ⟨hne, hall⟩ := h.disj_inv_attrs inv hinv
  obtain ⟨k, hk⟩ := List.exists_mem_of_ne_nil _ hne
  obtain ⟨a, ha, hid, hown⟩ := hall k hk
  exact ⟨a, ha, hid ▸ hk, hown⟩

/-! ## 2. Required Containment Paths -/

/-- A path of containment roles below an object, innermost first. -/
abbrev Addr := List RefDecl

/-- Class of the object at the end of a path that starts at an object of class `c0`. -/
def addrCls (c0 : ClassId) : Addr → ClassId
  | [] => c0
  | r :: _ => r.target

/-- Required path: each role is a declared required containment role owned by the class reached
    by the path it extends. -/
def ReqAddr (A : AbstractSyntax) (c0 : ClassId) : Addr → Prop
  | [] => True
  | r :: rest => ReqAddr A c0 rest ∧ r ∈ A.refs ∧ r.isContainment = true ∧ r.required = true ∧
      r.owner = addrCls c0 rest

theorem addrCls_append (c0 : ClassId) (σ β : Addr) :
    addrCls c0 (σ ++ β) = addrCls (addrCls c0 β) σ := by
  cases σ <;> rfl

theorem reqAddr_append (A : AbstractSyntax) (c0 : ClassId) (σ β : Addr) :
    ReqAddr A c0 (σ ++ β) ↔ ReqAddr A c0 β ∧ ReqAddr A (addrCls c0 β) σ := by
  induction σ with
  | nil => simp [ReqAddr]
  | cons x σ ih =>
    simp only [List.cons_append, ReqAddr, ih, addrCls_append, and_assoc]

/-- Required containment roles owned by class `c`. -/
def reqRolesOf (A : AbstractSyntax) (c : ClassId) : List RefDecl :=
  A.refs.filter (fun r => r.isContainment && r.required && r.owner == c)

/-- Required paths of length exactly `k` from class `c0`. -/
def reqLevel (A : AbstractSyntax) (c0 : ClassId) : Nat → List Addr
  | 0 => [[]]
  | k + 1 => (reqLevel A c0 k).flatMap fun σ =>
      (reqRolesOf A (addrCls c0 σ)).map fun r => r :: σ

/-- Required paths of length at most `k` from class `c0`: the mandatory completion of a
    `c0` object (bounded by `k`). -/
def reqWalks (A : AbstractSyntax) (c0 : ClassId) (k : Nat) : List Addr :=
  (List.range (k + 1)).flatMap (reqLevel A c0)

theorem mem_reqLevel (A : AbstractSyntax) (c0 : ClassId) (k : Nat) (σ : Addr) :
    σ ∈ reqLevel A c0 k ↔ ReqAddr A c0 σ ∧ σ.length = k := by
  induction k generalizing σ with
  | zero =>
    simp only [reqLevel, List.mem_singleton]
    constructor
    · rintro rfl; exact ⟨trivial, rfl⟩
    · rintro ⟨_, h⟩; exact List.eq_nil_of_length_eq_zero h
  | succ k ih =>
    simp only [reqLevel, List.mem_flatMap, List.mem_map, reqRolesOf, List.mem_filter,
      Bool.and_eq_true, beq_iff_eq]
    constructor
    · rintro ⟨τ, hτ, r, ⟨hr, ⟨hc, hreq⟩, hown⟩, rfl⟩
      obtain ⟨hτok, hτlen⟩ := (ih τ).mp hτ
      exact ⟨⟨hτok, hr, hc, hreq, hown⟩, by simp [hτlen]⟩
    · rintro ⟨hok, hlen⟩
      match σ, hok, hlen with
      | [], _, hlen => simp at hlen
      | r :: τ, ⟨hτok, hr, hc, hreq, hown⟩, hlen =>
        exact ⟨τ, (ih τ).mpr ⟨hτok, by simpa using hlen⟩, r, ⟨hr, ⟨hc, hreq⟩, hown⟩, rfl⟩

theorem mem_reqWalks (A : AbstractSyntax) (c0 : ClassId) (k : Nat) (σ : Addr) :
    σ ∈ reqWalks A c0 k ↔ ReqAddr A c0 σ ∧ σ.length ≤ k := by
  simp only [reqWalks, List.mem_flatMap, List.mem_range, mem_reqLevel]
  constructor
  · rintro ⟨j, hj, h, rfl⟩; exact ⟨h, by omega⟩
  · rintro ⟨h, hlen⟩; exact ⟨σ.length, by omega, h, rfl⟩

/-- A required path of length `n` from `c` is a chain of `n` required containment roles. -/
theorem mandWalk_of_reqAddr (A : AbstractSyntax) : ∀ (n : Nat) (c : ClassId) (σ : Addr),
    σ.length = n → ReqAddr A c σ → mandWalk A n c = true := by
  intro n
  induction n with
  | zero => intro c σ _ _; rfl
  | succ n ih =>
    intro c σ hlen hσ
    rcases List.eq_nil_or_concat σ with rfl | ⟨σ', x, rfl⟩
    · simp at hlen
    · rw [List.concat_eq_append] at hlen hσ
      obtain ⟨hx, hσ'⟩ := (reqAddr_append A c σ' [x]).mp hσ
      obtain ⟨_, hr, hc, hreq, hown⟩ := hx
      have hlen' : σ'.length = n := by simpa using hlen
      have hw := ih x.target σ' hlen' hσ'
      simp only [mandWalk, List.any_eq_true, Bool.and_eq_true, beq_iff_eq]
      exact ⟨x, hr, ⟨⟨hc, hreq⟩, hown⟩, hw⟩

/-! ## 3. Tree Models over Position Sets -/

/-- Position of an object in a canonical forest: a top-level object of class `base` (the flag
    `copy` distinguishes a second top-level object of the same class) and the path of required
    containment roles from that object down to the position, innermost first. -/
structure Pos where
  base : ClassId
  copy : Bool
  path : Addr
  deriving DecidableEq

/-- Class of the object at a position. -/
def posCls (γ : Pos) : ClassId := addrCls γ.base γ.path

/-- Well-typed position: a declared base class and a required path from it. -/
def PosOk (A : AbstractSyntax) (γ : Pos) : Prop :=
  (∃ c ∈ A.classes, c.id = γ.base) ∧ ReqAddr A γ.base γ.path

/-- Position sets realizing admissible models: duplicate-free, well typed, closed under parents
    and under the required containment roles of their classes, and realizing every declared
    class. -/
structure PosSetOk (A : AbstractSyntax) (P : List Pos) : Prop where
  nodup : P.Nodup
  pos_ok : ∀ γ ∈ P, PosOk A γ
  tail_mem : ∀ b k x rest, (⟨b, k, x :: rest⟩ : Pos) ∈ P → (⟨b, k, rest⟩ : Pos) ∈ P
  req_mem : ∀ γ ∈ P, ∀ r ∈ A.refs, r.isContainment = true → r.required = true →
    r.owner = posCls γ → (⟨γ.base, γ.copy, r :: γ.path⟩ : Pos) ∈ P
  realized : ∀ c ∈ A.classes, ∃ γ ∈ P, posCls γ = c.id

theorem RealizableSchema.posCls_declared {A : AbstractSyntax} (h : RealizableSchema A)
    {γ : Pos} (hγ : PosOk A γ) : ∃ c ∈ A.classes, c.id = posCls γ := by
  obtain ⟨b, k, path⟩ := γ
  cases path with
  | nil => exact hγ.1
  | cons x rest =>
    obtain ⟨_, _, hx, _⟩ := hγ
    exact (h.ref_endpoints_class x hx).2

/-- Parent of the object at a position: none for a top-level object. -/
def posParent (P : List Pos) : Pos → Option (Nat × RefId)
  | ⟨_, _, []⟩ => none
  | ⟨b, k, x :: rest⟩ => some (P.idxOf ⟨b, k, rest⟩, x.id)

/-- Representative object identifier of class `c`: the first position of class `c`. -/
def repOid (P : List Pos) (c : ClassId) : Nat :=
  match P.find? (fun γ => posCls γ == c) with
  | some γ => P.idxOf γ
  | none => 0

/-- Stored targets: one (the representative of the target class) per non-containment reference
    of the owner class; a singleton list meets every supported multiplicity. -/
def refsForRep (A : AbstractSyntax) (rep : ClassId → Nat) (cls : ClassId) : RefId → List Nat :=
  fun k =>
    ((A.refs.find? (fun r => r.id == k)).bind fun r =>
      if r.owner == cls && r.isContainment = false then some (rep r.target)
      else Option.none).toList

/-- The object at position `γ`: identifier `P.idxOf γ`, parent the object at the parent
    position. -/
def treeObj (A : AbstractSyntax) (patch : FlatPatch) (P : List Pos) (γ : Pos) : SemObj :=
  ⟨P.idxOf γ, posCls γ, posParent P γ,
   attrsFor A patch (posCls γ) (P.idxOf γ),
   refsForRep A (repOid P) (posCls γ)⟩

/-- Tree model (a forest) of a position set, attributes valued by `patch`. -/
def treeModel (A : AbstractSyntax) (patch : FlatPatch) (P : List Pos) : DomainModel :=
  ⟨P.map (treeObj A patch P)⟩

theorem treeModel_length (A : AbstractSyntax) (patch : FlatPatch) (P : List Pos) :
    (treeModel A patch P).objs.length = P.length := by
  simp [treeModel]

theorem getElem?_idxOf {α : Type} [DecidableEq α] {P : List α} {a : α} (ha : a ∈ P) :
    P[P.idxOf a]? = some a := by
  have hlt := List.idxOf_lt_length_iff.mpr ha
  rw [List.getElem?_eq_getElem hlt, List.getElem_idxOf hlt]

theorem idxOf_inj {α : Type} [DecidableEq α] {P : List α} {a b : α} (ha : a ∈ P) (hb : b ∈ P)
    (h : P.idxOf a = P.idxOf b) : a = b := by
  have h2 := getElem?_idxOf hb
  rw [← h] at h2
  exact Option.some.inj ((getElem?_idxOf ha).symm.trans h2)

theorem nodup_map_of_injOn {α β : Type} {f : α → β} :
    ∀ {l : List α}, (∀ a ∈ l, ∀ b ∈ l, f a = f b → a = b) → l.Nodup → (l.map f).Nodup
  | [], _, _ => List.nodup_nil
  | x :: xs, hinj, hl => by
    rw [List.nodup_cons] at hl
    simp only [List.map_cons, List.nodup_cons, List.mem_map]
    refine ⟨?_, nodup_map_of_injOn (fun a ha b hb =>
      hinj a (List.mem_cons_of_mem _ ha) b (List.mem_cons_of_mem _ hb)) hl.2⟩
    rintro ⟨y, hy, hfy⟩
    exact hl.1 ((hinj y (List.mem_cons_of_mem _ hy) x List.mem_cons_self hfy) ▸ hy)

theorem mem_treeModel {A : AbstractSyntax} {patch : FlatPatch} {P : List Pos} {o : SemObj} :
    o ∈ (treeModel A patch P).objs ↔ ∃ γ ∈ P, o = treeObj A patch P γ := by
  simp only [treeModel, List.mem_map]
  constructor
  · rintro ⟨γ, hγ, rfl⟩; exact ⟨γ, hγ, rfl⟩
  · rintro ⟨γ, hγ, rfl⟩; exact ⟨γ, hγ, rfl⟩

theorem treeObj_mem {A : AbstractSyntax} {patch : FlatPatch} {P : List Pos} {γ : Pos}
    (hγ : γ ∈ P) : treeObj A patch P γ ∈ (treeModel A patch P).objs :=
  mem_treeModel.mpr ⟨γ, hγ, rfl⟩

theorem repOid_spec {P : List Pos} {c : ClassId} (h : ∃ γ ∈ P, posCls γ = c) :
    ∃ γ ∈ P, posCls γ = c ∧ repOid P c = P.idxOf γ := by
  unfold repOid
  cases hf : P.find? (fun γ => posCls γ == c) with
  | none =>
    obtain ⟨γ, hγ, hc⟩ := h
    rw [List.find?_eq_none] at hf
    exact absurd (by simpa using hc) (hf γ hγ)
  | some γ =>
    exact ⟨γ, List.mem_of_find?_eq_some hf,
      beq_iff_eq.mp (List.find?_some (p := fun γ => posCls γ == c) hf), rfl⟩

theorem refsForRep_of_ref (A : AbstractSyntax) (rep : ClassId → Nat)
    (hids : (A.refs.map (·.id)).Nodup) {r : RefDecl} (hr : r ∈ A.refs)
    {cls : ClassId} (howner : r.owner = cls) (hnon : r.isContainment = false) :
    refsForRep A rep cls r.id = [rep r.target] := by
  unfold refsForRep
  rw [find_ref_id_eq_some_list A.refs hids hr]
  simp [howner, hnon]

theorem refsForRep_some_owner (A : AbstractSyntax) (rep : ClassId → Nat) {cls : ClassId}
    {k : RefId} {t : Nat} (h : t ∈ refsForRep A rep cls k) :
    ∃ r ∈ A.refs, r.id = k ∧ r.owner = cls ∧ r.isContainment = false := by
  unfold refsForRep at h
  rcases Option.bind_eq_some_iff.mp (Option.mem_toList.mp h) with ⟨r, hfind, hif⟩
  by_cases hown : r.owner == cls
  · by_cases hnon : r.isContainment = false
    · refine ⟨r, List.mem_of_find?_eq_some hfind,
        beq_iff_eq.mp (List.find?_some (p := fun b : RefDecl => b.id == k) hfind),
        beq_iff_eq.mp hown, hnon⟩
    · simp [hown, hnon] at hif
  · simp [hown] at hif

/-- Conditions on the attribute valuation `patch` of the objects of a tree model: mandatory
    attributes present, values in their domains, presence invariants met, keys distinct. -/
structure PatchOk (A : AbstractSyntax) (P : List Pos) (patch : FlatPatch) : Prop where
  mand : ∀ γ ∈ P, ∀ a ∈ A.attrs, a.owner = posCls γ → a.required = true →
    a.hasDefault = false → (patchAttrVal patch a (P.idxOf γ)).isSome = true
  dom : ∀ γ ∈ P, ∀ a ∈ A.attrs, a.owner = posCls γ → ∀ v,
    patchAttrVal patch a (P.idxOf γ) = some v → inLexDomain a.domain v = true
  disj : ∀ γ ∈ P, ∀ inv ∈ A.disjAttrInvs, inv.cls = posCls γ →
    ∃ a ∈ A.attrs, a.id ∈ inv.attrs ∧ a.owner = inv.cls ∧
      (patchAttrVal patch a (P.idxOf γ)).isSome = true
  uniq : ∀ a ∈ A.attrs, a.isUnique = true → ∀ γ1 ∈ P, ∀ γ2 ∈ P,
    a.owner = posCls γ1 → a.owner = posCls γ2 → ∀ v,
    patchAttrVal patch a (P.idxOf γ1) = some v → patchAttrVal patch a (P.idxOf γ2) = some v →
    γ1 = γ2

/-- Uniform (identifier-independent) patch conditions imply `PatchOk`. -/
theorem PatchOk.of_uniform {A : AbstractSyntax} {P : List Pos} {patch : FlatPatch}
    (hmand : ∀ a ∈ A.attrs, a.required = true → a.hasDefault = false →
      ∀ oid : Nat, (patchAttrVal patch a oid).isSome = true)
    (hdom : ∀ a ∈ A.attrs, ∀ oid : Nat, ∀ v : SemVal,
      patchAttrVal patch a oid = some v → inLexDomain a.domain v = true)
    (hdisj : ∀ inv ∈ A.disjAttrInvs, ∀ oid : Nat, ∃ a ∈ A.attrs,
      a.id ∈ inv.attrs ∧ a.owner = inv.cls ∧ (patchAttrVal patch a oid).isSome = true)
    (huniq : ∀ a ∈ A.attrs, a.isUnique = true → ∀ o1 o2 : Nat, ∀ v : SemVal,
      patchAttrVal patch a o1 = some v → patchAttrVal patch a o2 = some v → o1 = o2) :
    PatchOk A P patch :=
  ⟨fun _ _ a ha _ hreq hndef => hmand a ha hreq hndef _,
   fun _ _ a ha _ v hv => hdom a ha _ v hv,
   fun _ _ inv hinv _ => hdisj inv hinv _,
   fun a ha hu _ h1 _ h2 _ _ v hv1 hv2 => idxOf_inj h1 h2 (huniq a ha hu _ _ v hv1 hv2)⟩

/-- Generic admissibility of tree models: every well-formed position set with a valid patch
    yields an admissible model. -/
theorem treeModel_admissible (A : AbstractSyntax) (hreal : RealizableSchema A)
    (P : List Pos) (hP : PosSetOk A P) (patch : FlatPatch) (hpatch : PatchOk A P patch) :
    Admissible A (treeModel A patch P) := by
  rw [admissible_iff_exact hreal.no_inheritance]
  have hmem : ∀ o, o ∈ (treeModel A patch P).objs ↔ ∃ γ ∈ P, o = treeObj A patch P γ :=
    fun _ => mem_treeModel
  refine ⟨?concrete, ?oid, ?cont, ?ub, ?attr, ?disj, ?refs, ?uniq, ?closed⟩
  · intro o ho
    obtain ⟨γ, hγ, rfl⟩ := (hmem o).mp ho
    obtain ⟨c, hc, hid⟩ := hreal.posCls_declared (hP.pos_ok γ hγ)
    exact ⟨c, hc, hid, hreal.all_concrete c hc⟩
  · intro o1 ho1 o2 ho2 h
    obtain ⟨γ1, hγ1, rfl⟩ := (hmem o1).mp ho1
    obtain ⟨γ2, hγ2, rfl⟩ := (hmem o2).mp ho2
    rw [idxOf_inj hγ1 hγ2 h]
  · intro o ho pOid crId hpar
    obtain ⟨γ, hγ, rfl⟩ := (hmem o).mp ho
    obtain ⟨b, k, path⟩ := γ
    cases path with
    | nil => cases hpar
    | cons x rest =>
      simp only [treeObj, posParent, Option.some.injEq, Prod.mk.injEq] at hpar
      obtain ⟨rfl, rfl⟩ := hpar
      obtain ⟨_, _, hr, hc, _, hown⟩ := hP.pos_ok _ hγ
      exact ⟨treeObj A patch P ⟨b, k, rest⟩, treeObj_mem (hP.tail_mem b k x rest hγ), x, hr,
        rfl, rfl, hc, hown.symm, rfl⟩
  · intro r hr _ _ pOid o1 ho1 o2 ho2 hp1 hp2
    obtain ⟨γ1, hγ1, rfl⟩ := (hmem o1).mp ho1
    obtain ⟨γ2, hγ2, rfl⟩ := (hmem o2).mp ho2
    obtain ⟨b1, k1, p1⟩ := γ1
    obtain ⟨b2, k2, p2⟩ := γ2
    cases p1 with
    | nil => cases hp1
    | cons x1 rest1 =>
      cases p2 with
      | nil => cases hp2
      | cons x2 rest2 =>
        simp only [treeObj, posParent, Option.some.injEq, Prod.mk.injEq] at hp1 hp2
        obtain ⟨_, _, hr1, _⟩ := hP.pos_ok _ hγ1
        obtain ⟨_, _, hr2, _⟩ := hP.pos_ok _ hγ2
        have hx1 : x1 = r := ref_eq_of_id_eq A hreal.refs_ids_nodup hr1 hr hp1.2
        have hx2 : x2 = r := ref_eq_of_id_eq A hreal.refs_ids_nodup hr2 hr hp2.2
        have hrest : (⟨b1, k1, rest1⟩ : Pos) = ⟨b2, k2, rest2⟩ :=
          idxOf_inj (hP.tail_mem _ _ _ _ hγ1) (hP.tail_mem _ _ _ _ hγ2) (hp1.1.trans hp2.1.symm)
        simp only [Pos.mk.injEq] at hrest
        obtain ⟨rfl, rfl, rfl⟩ := hrest
        rw [hx1.trans hx2.symm]
  · intro o ho a ha hown
    obtain ⟨γ, hγ, rfl⟩ := (hmem o).mp ho
    have hown' : a.owner = posCls γ := hown
    refine ⟨fun hreq hndef => ?_, fun v hv => ?_⟩
    · change (attrsFor A patch (posCls γ) (P.idxOf γ) a.id).isSome = true
      rw [attrsFor_of_attr A patch hreal.attrs_ids_nodup ha hown']
      exact hpatch.mand γ hγ a ha hown' hreq hndef
    · change attrsFor A patch (posCls γ) (P.idxOf γ) a.id = some v at hv
      rw [attrsFor_of_attr A patch hreal.attrs_ids_nodup ha hown'] at hv
      exact hpatch.dom γ hγ a ha hown' v hv
  · intro inv hinv o ho hcls
    obtain ⟨γ, hγ, rfl⟩ := (hmem o).mp ho
    have hcls' : posCls γ = inv.cls := hcls
    obtain ⟨a, ha, hmemk, hown, hsome⟩ := hpatch.disj γ hγ inv hinv hcls'.symm
    refine ⟨a.id, hmemk, ?_⟩
    change (attrsFor A patch (posCls γ) (P.idxOf γ) a.id).isSome = true
    rw [attrsFor_of_attr A patch hreal.attrs_ids_nodup ha (hown.trans hcls'.symm)]
    exact hsome
  · intro o ho r hr hown hnon
    obtain ⟨γ, hγ, rfl⟩ := (hmem o).mp ho
    obtain ⟨_, ⟨c, hc, hcid⟩⟩ := hreal.ref_endpoints_class r hr
    obtain ⟨δ, hδ, hδcls, hrep⟩ := repOid_spec (hP.realized c hc)
    have hrefs : (treeObj A patch P γ).refs r.id = [repOid P r.target] :=
      refsForRep_of_ref A (repOid P) hreal.refs_ids_nodup hr hown hnon
    refine ⟨?_, fun tOid ht => ?_⟩
    · rw [hrefs]; exact singleton_refMultiplicityOk _ _
    · rw [hrefs, List.mem_singleton] at ht
      refine ⟨treeObj A patch P δ, treeObj_mem hδ, ?_, ?_⟩
      · show P.idxOf δ = tOid
        rw [ht, ← hcid, hrep]
      · show posCls δ = r.target
        rw [hδcls, hcid]
  · intro a ha hu o1 ho1 o2 ho2 hc1 hc2 v hv1 hv2
    obtain ⟨γ1, hγ1, rfl⟩ := (hmem o1).mp ho1
    obtain ⟨γ2, hγ2, rfl⟩ := (hmem o2).mp ho2
    have hc1' : posCls γ1 = a.owner := hc1
    have hc2' : posCls γ2 = a.owner := hc2
    change attrsFor A patch (posCls γ1) (P.idxOf γ1) a.id = some v at hv1
    change attrsFor A patch (posCls γ2) (P.idxOf γ2) a.id = some v at hv2
    rw [attrsFor_of_attr A patch hreal.attrs_ids_nodup ha hc1'.symm] at hv1
    rw [attrsFor_of_attr A patch hreal.attrs_ids_nodup ha hc2'.symm] at hv2
    rw [hpatch.uniq a ha hu γ1 hγ1 γ2 hγ2 hc1'.symm hc2'.symm v hv1 hv2]
  · unfold ClosedObjectGraphExact
    refine ⟨?_, ⟨fun oid => ((P[oid]?).map (fun γ => γ.path.length)).getD 0, ?_⟩, ?_, ?_, ?_⟩
    · simp only [treeModel, List.map_map]
      exact nodup_map_of_injOn (fun a ha b hb h => idxOf_inj ha hb h) hP.nodup
    · intro o ho p r hpar
      obtain ⟨γ, hγ, rfl⟩ := (hmem o).mp ho
      obtain ⟨b, k, path⟩ := γ
      cases path with
      | nil => cases hpar
      | cons x rest =>
        simp only [treeObj, posParent, Option.some.injEq, Prod.mk.injEq] at hpar
        obtain ⟨rfl, rfl⟩ := hpar
        show ((P[P.idxOf (⟨b, k, rest⟩ : Pos)]?).map (fun γ => γ.path.length)).getD 0 <
          ((P[P.idxOf (⟨b, k, x :: rest⟩ : Pos)]?).map (fun γ => γ.path.length)).getD 0
        rw [getElem?_idxOf (hP.tail_mem b k x rest hγ), getElem?_idxOf hγ]
        simp
    · intro o ho r hr hown hcont hreq
      obtain ⟨γ, hγ, rfl⟩ := (hmem o).mp ho
      exact ⟨treeObj A patch P ⟨γ.base, γ.copy, r :: γ.path⟩,
        treeObj_mem (hP.req_mem γ hγ r hr hcont hreq hown), rfl⟩
    · intro o ho k v hv
      obtain ⟨γ, hγ, rfl⟩ := (hmem o).mp ho
      exact attrsFor_some_owner A patch hv
    · intro o ho k t ht
      obtain ⟨γ, hγ, rfl⟩ := (hmem o).mp ho
      exact refsForRep_some_owner A _ ht

/-- Every declared class has a representative object in a tree model. -/
theorem treeModel_class_realized {A : AbstractSyntax} {P : List Pos} (hP : PosSetOk A P)
    (patch : FlatPatch) {c : ClassDecl} (hc : c ∈ A.classes) :
    ∃ x ∈ (treeModel A patch P).objs, x.oid = repOid P c.id ∧ x.cls = c.id := by
  obtain ⟨δ, hδ, hcls, hrep⟩ := repOid_spec (hP.realized c hc)
  exact ⟨treeObj A patch P δ, treeObj_mem hδ, hrep.symm, hcls⟩

/-- Every declared non-containment reference has a reference context and an intended target in
    every tree model. -/
theorem treeModel_ref_context (A : AbstractSyntax) (hreal : RealizableSchema A)
    {P : List Pos} (hP : PosSetOk A P) (patch : FlatPatch)
    {r : RefDecl} (hr : r ∈ A.refs) (hnon : r.isContainment = false) :
    HasRefContext A (treeModel A patch P) r.id ∧
    ∃ x ∈ (treeModel A patch P).objs, x.oid = repOid P r.target ∧ x.cls = r.target := by
  obtain ⟨⟨cOwn, hcOwn, hidOwn⟩, ⟨cTgt, hcTgt, hidTgt⟩⟩ := hreal.ref_endpoints_class r hr
  obtain ⟨u, huMem, _, huCls⟩ := treeModel_class_realized hP patch hcOwn
  obtain ⟨x, hxMem, hxOid, hxCls⟩ := treeModel_class_realized hP patch hcTgt
  refine ⟨⟨u, huMem, r, hr, rfl, hnon, A.conforms_of_eq (huCls.trans hidOwn)⟩, x, hxMem, ?_,
    hxCls.trans hidTgt⟩
  rw [hxOid, hidTgt]

/-- The attributes of every object of a tree model are those of `attrsFor`. -/
theorem treeModel_attrs {A : AbstractSyntax} {patch : FlatPatch} {P : List Pos} {o : SemObj}
    (ho : o ∈ (treeModel A patch P).objs) : o.attrs = attrsFor A patch o.cls o.oid := by
  obtain ⟨γ, _, rfl⟩ := mem_treeModel.mp ho
  rfl

/-! ## 4. Canonical Position Sets and the Model Size Bound -/

def dedupList {α : Type} [DecidableEq α] : List α → List α
  | [] => []
  | x :: xs => if x ∈ xs then dedupList xs else x :: dedupList xs

theorem mem_dedupList {α : Type} [DecidableEq α] {a : α} :
    ∀ {l : List α}, a ∈ dedupList l ↔ a ∈ l
  | [] => by simp [dedupList]
  | x :: xs => by
    by_cases h : x ∈ xs
    · simp only [dedupList, h, ↓reduceIte, mem_dedupList, List.mem_cons]
      constructor
      · exact Or.inr
      · rintro (rfl | h')
        · exact h
        · exact h'
    · simp only [dedupList, h, ↓reduceIte, List.mem_cons, mem_dedupList]

theorem nodup_dedupList {α : Type} [DecidableEq α] : ∀ (l : List α), (dedupList l).Nodup
  | [] => List.nodup_nil
  | x :: xs => by
    by_cases h : x ∈ xs
    · simp only [dedupList, h, ↓reduceIte]; exact nodup_dedupList xs
    · simp only [dedupList, h, ↓reduceIte, List.nodup_cons]
      exact ⟨fun hm => h (mem_dedupList.mp hm), nodup_dedupList xs⟩

theorem length_dedupList_le {α : Type} [DecidableEq α] :
    ∀ (l : List α), (dedupList l).length ≤ l.length
  | [] => Nat.le_refl _
  | x :: xs => by
    by_cases h : x ∈ xs
    · simp only [dedupList, h, ↓reduceIte, List.length_cons]; exact Nat.le_succ_of_le (length_dedupList_le xs)
    · simp only [dedupList, h, ↓reduceIte, List.length_cons]; exact Nat.succ_le_succ (length_dedupList_le xs)

theorem length_flatMap_le {α β : Type} (l : List α) (f : α → List β) (b : Nat)
    (h : ∀ x ∈ l, (f x).length ≤ b) : (l.flatMap f).length ≤ l.length * b := by
  induction l with
  | nil => simp
  | cons x xs ih =>
    simp only [List.flatMap_cons, List.length_append, List.length_cons]
    have h1 := h x List.mem_cons_self
    have h2 := ih (fun y hy => h y (List.mem_cons_of_mem _ hy))
    rw [Nat.succ_mul]; omega

def listMax : List Nat → Nat
  | [] => 0
  | x :: xs => max x (listMax xs)

theorem le_listMax {l : List Nat} {x : Nat} (h : x ∈ l) : x ≤ listMax l := by
  induction l with
  | nil => cases h
  | cons y ys ih =>
    rcases List.mem_cons.mp h with rfl | h
    · exact Nat.le_max_left _ _
    · exact Nat.le_trans (ih h) (Nat.le_max_right _ _)

/-- Size of the mandatory completion of a `c` object (the object and the objects that required
    containment roles create below it): the number of required paths from `c` of length at most
    the number of classes (all of them in the fragment). -/
def compSize (A : AbstractSyntax) (c : ClassId) : Nat :=
  (reqWalks A c A.classes.length).length

/-- Largest mandatory completion over the declared classes. -/
def maxComp (A : AbstractSyntax) : Nat :=
  listMax (A.classes.map (fun c => compSize A c.id))

/-- Explicit bound on the size of every canonical model: one top-level object per class and one
    extra top-level object, each with its mandatory completion of at most `maxComp A` objects. -/
def modelBound (A : AbstractSyntax) : Nat :=
  (A.classes.length + 1) * maxComp A

theorem compSize_le_maxComp {A : AbstractSyntax} {c : ClassDecl} (hc : c ∈ A.classes) :
    compSize A c.id ≤ maxComp A :=
  le_listMax (List.mem_map.mpr ⟨c, hc, rfl⟩)

/-- Positions of the mandatory completion of a top-level object of class `c` with flag `k`. -/
def compPos (A : AbstractSyntax) (c : ClassId) (k : Bool) : List Pos :=
  (reqWalks A c A.classes.length).map fun σ => ⟨c, k, σ⟩

/-- Seeds of the canonical forest: one top-level object per class, and one second top-level
    object of every class of `E`. -/
def seeds (A : AbstractSyntax) (E : List ClassId) : List (ClassId × Bool) :=
  A.classes.map (fun c => (c.id, false)) ++ E.map (fun c => (c, true))

/-- Canonical position set: every seed with its mandatory completion. -/
def canonPos (A : AbstractSyntax) (S : List (ClassId × Bool)) : List Pos :=
  dedupList (S.flatMap fun s => compPos A s.1 s.2)

theorem mem_canonPos {A : AbstractSyntax} {S : List (ClassId × Bool)} {γ : Pos} :
    γ ∈ canonPos A S ↔
      (γ.base, γ.copy) ∈ S ∧ ReqAddr A γ.base γ.path ∧ γ.path.length ≤ A.classes.length := by
  obtain ⟨b, k, σ⟩ := γ
  simp only [canonPos, mem_dedupList, List.mem_flatMap, compPos, List.mem_map, mem_reqWalks]
  constructor
  · rintro ⟨⟨b', k'⟩, hs, τ, ⟨hτ, hlen⟩, heq⟩
    simp only [Pos.mk.injEq] at heq
    obtain ⟨rfl, rfl, rfl⟩ := heq
    exact ⟨hs, hτ, hlen⟩
  · rintro ⟨hs, hσ, hlen⟩
    exact ⟨(b, k), hs, σ, ⟨hσ, hlen⟩, rfl⟩

theorem seeds_declared {A : AbstractSyntax} {E : List ClassId}
    (hE : ∀ c ∈ E, ∃ d ∈ A.classes, d.id = c) {s : ClassId × Bool} (hs : s ∈ seeds A E) :
    ∃ d ∈ A.classes, d.id = s.1 := by
  rcases List.mem_append.mp hs with h | h
  · obtain ⟨d, hd, rfl⟩ := List.mem_map.mp h
    exact ⟨d, hd, rfl⟩
  · obtain ⟨c, hc, rfl⟩ := List.mem_map.mp h
    exact hE c hc

/-- Canonical position sets are well formed and have at most `(|classes| + |E|) · maxComp A`
    positions. -/
theorem canonPos_ok (A : AbstractSyntax) (hreal : RealizableSchema A) (E : List ClassId)
    (hE : ∀ c ∈ E, ∃ d ∈ A.classes, d.id = c) :
    PosSetOk A (canonPos A (seeds A E)) ∧
      (canonPos A (seeds A E)).length ≤ (A.classes.length + E.length) * maxComp A := by
  refine ⟨⟨nodup_dedupList _, ?_, ?_, ?_, ?_⟩, ?_⟩
  · intro γ hγ
    obtain ⟨hs, hσ, _⟩ := mem_canonPos.mp hγ
    exact ⟨seeds_declared hE hs, hσ⟩
  · intro b k x rest hγ
    obtain ⟨hs, ⟨hσ, _⟩, hlen⟩ := mem_canonPos.mp hγ
    exact mem_canonPos.mpr ⟨hs, hσ, by simp at hlen ⊢; omega⟩
  · intro γ hγ r hr hcont hreq hown
    obtain ⟨hs, hσ, hlen⟩ := mem_canonPos.mp hγ
    have hlt : γ.path.length < A.classes.length := by
      rcases Nat.lt_or_ge γ.path.length A.classes.length with h | h
      · exact h
      · exfalso
        obtain ⟨d, hd, hdid⟩ := seeds_declared hE hs
        have hdid' : d.id = γ.base := hdid
        have hw := mandWalk_of_reqAddr A A.classes.length γ.base γ.path (by omega) hσ
        rw [← hdid', hreal.mand_acyclic d hd] at hw
        cases hw
    exact mem_canonPos.mpr ⟨hs, ⟨hσ, hr, hcont, hreq, hown⟩, by simp; omega⟩
  · intro c hc
    refine ⟨⟨c.id, false, []⟩, mem_canonPos.mpr ⟨?_, trivial, Nat.zero_le _⟩, rfl⟩
    exact List.mem_append_left _ (List.mem_map.mpr ⟨c, hc, rfl⟩)
  · calc (canonPos A (seeds A E)).length
        ≤ ((seeds A E).flatMap fun s => compPos A s.1 s.2).length := length_dedupList_le _
      _ ≤ (seeds A E).length * maxComp A := by
          apply length_flatMap_le
          intro s hs
          obtain ⟨d, hd, hdid⟩ := seeds_declared hE hs
          simp only [compPos, List.length_map]
          rw [← hdid]
          exact compSize_le_maxComp hd
      _ = (A.classes.length + E.length) * maxComp A := by simp [seeds]

/-- Canonical position set of a realizable schema: one top-level object per class with its
    mandatory completion. -/
theorem canonical_posSet (A : AbstractSyntax) (hreal : RealizableSchema A) :
    ∃ P : List Pos, PosSetOk A P ∧ P.length ≤ modelBound A := by
  obtain ⟨hP, hlen⟩ := canonPos_ok A hreal [] (by simp)
  refine ⟨_, hP, Nat.le_trans hlen ?_⟩
  unfold modelBound
  exact Nat.mul_le_mul_right _ (by simp)

/-- Canonical position set with two top-level objects of class `c`. -/
theorem twoTop_posSet (A : AbstractSyntax) (hreal : RealizableSchema A)
    {c : ClassDecl} (hc : c ∈ A.classes) :
    ∃ P : List Pos, PosSetOk A P ∧ P.length ≤ modelBound A ∧
      (⟨c.id, false, []⟩ : Pos) ∈ P ∧ (⟨c.id, true, []⟩ : Pos) ∈ P := by
  obtain ⟨hP, hlen⟩ := canonPos_ok A hreal [c.id] (by simp; exact ⟨c, hc, rfl⟩)
  refine ⟨_, hP, ?_, mem_canonPos.mpr ⟨?_, trivial, Nat.zero_le _⟩,
    mem_canonPos.mpr ⟨?_, trivial, Nat.zero_le _⟩⟩
  · simpa [modelBound] using hlen
  · exact List.mem_append_left _ (List.mem_map.mpr ⟨c, hc, rfl⟩)
  · exact List.mem_append_right _ (by simp)

/-- Canonical position set with a second instance of class `c`: a position of class `c` whose
    object is not the representative of `c`. -/
theorem twoTargets_posSet (A : AbstractSyntax) (hreal : RealizableSchema A)
    {c : ClassDecl} (hc : c ∈ A.classes) :
    ∃ P : List Pos, PosSetOk A P ∧ P.length ≤ modelBound A ∧
      ∃ y ∈ P, posCls y = c.id ∧ P.idxOf y ≠ repOid P c.id := by
  obtain ⟨P, hP, hlen, hα, hβ⟩ := twoTop_posSet A hreal hc
  refine ⟨P, hP, hlen, ?_⟩
  by_cases h : P.idxOf (⟨c.id, false, []⟩ : Pos) = repOid P c.id
  · refine ⟨⟨c.id, true, []⟩, hβ, rfl, fun h' => ?_⟩
    have := idxOf_inj hα hβ (h.trans h'.symm)
    simp at this
  · exact ⟨⟨c.id, false, []⟩, hα, rfl, h⟩

theorem patchOk_none (A : AbstractSyntax) (hreal : RealizableSchema A) (P : List Pos) :
    PatchOk A P .none := by
  apply PatchOk.of_uniform
  · intro _ _ _ _ _; rfl
  · intro a _ oid v hv
    simp only [patchAttrVal, Option.some.injEq] at hv
    rw [← hv]; exact sampleValForDomain_inLexDomain a.domain (oid + 1)
  · intro inv hinv _
    obtain ⟨a, ha, hm, ho⟩ := hreal.disj_witness hinv
    exact ⟨a, ha, hm, ho, rfl⟩
  · intro a _ _ o1 o2 v hv1 hv2
    simp only [patchAttrVal, Option.some.injEq] at hv1 hv2
    have hinj := sampleValForDomain_inj a.domain (hv1.trans hv2.symm)
    omega

/-- Canonical admissible model existence for any realizable schema, of size at most
    `modelBound A`: one top-level object per class with its mandatory completion. -/
theorem realizable_has_admissible_model (A : AbstractSyntax) (hreal : RealizableSchema A) :
    ∃ X : DomainModel, Admissible A X ∧ X.objs.length ≤ modelBound A ∧
      (∀ r ∈ A.refs, r.isContainment = false → HasRefContext A X r.id) ∧
      ∀ c ∈ A.classes, ∃ x ∈ X.objs, x.cls = c.id := by
  obtain ⟨P, hP, hlen⟩ := canonical_posSet A hreal
  refine ⟨treeModel A .none P, treeModel_admissible A hreal P hP .none (patchOk_none A hreal P),
    by rw [treeModel_length]; exact hlen,
    fun r hr hnon => (treeModel_ref_context A hreal hP .none hr hnon).1, fun c hc => ?_⟩
  obtain ⟨x, hx, _, hxc⟩ := treeModel_class_realized hP .none hc
  exact ⟨x, hx, hxc⟩

/-- Overriding `na.id` on object `targetOid` with `hardWitnessVal na.domain` preserves
    admissibility, even for keys (`hardWitnessVal` never collides with sample values). -/
theorem hardWitness_model_admissible (A : AbstractSyntax) (hreal : RealizableSchema A)
    {P : List Pos} (hP : PosSetOk A P) (targetOid : Nat) {na : AttrDecl} (hna : na ∈ A.attrs) :
    Admissible A (treeModel A (.setVal targetOid na.id (hardWitnessVal na.domain)) P) := by
  apply treeModel_admissible A hreal P hP
  apply PatchOk.of_uniform
  · intro a _ _ _ oid
    simp only [patchAttrVal]; split <;> rfl
  · intro a ha oid v hv
    simp only [patchAttrVal] at hv
    split at hv
    · rename_i hcond
      simp only [Bool.and_eq_true, beq_iff_eq] at hcond
      have haeq : a = na := attr_eq_of_id_eq A hreal.attrs_ids_nodup ha hna hcond.2
      subst a
      rw [← Option.some.inj hv]
      exact hardWitnessVal_inLexDomain na.domain
    · rw [← Option.some.inj hv]
      exact sampleValForDomain_inLexDomain a.domain (oid + 1)
  · intro inv hinv oid
    obtain ⟨a, ha, hm, ho⟩ := hreal.disj_witness hinv
    exact ⟨a, ha, hm, ho, by simp only [patchAttrVal]; split <;> rfl⟩
  · intro a ha _ o1 o2 v hv1 hv2
    simp only [patchAttrVal] at hv1 hv2
    cases hc1 : (o1 == targetOid && a.id == na.id)
    · simp only [hc1, Bool.false_eq_true, ↓reduceIte] at hv1
      cases hc2 : (o2 == targetOid && a.id == na.id)
      · simp only [hc2, Bool.false_eq_true, ↓reduceIte] at hv2
        have hinj := sampleValForDomain_inj a.domain
          ((Option.some.inj hv1).trans (Option.some.inj hv2).symm)
        omega
      · simp only [hc2, ↓reduceIte] at hv2
        simp only [Bool.and_eq_true, beq_iff_eq] at hc2
        have haeq : a = na := attr_eq_of_id_eq A hreal.attrs_ids_nodup ha hna hc2.2
        subst a
        exfalso
        exact hardWitnessVal_ne_sampleValSucc na.domain o1
          ((Option.some.inj hv2).trans (Option.some.inj hv1).symm)
    · simp only [hc1, ↓reduceIte] at hv1
      simp only [Bool.and_eq_true, beq_iff_eq] at hc1
      have haeq : a = na := attr_eq_of_id_eq A hreal.attrs_ids_nodup ha hna hc1.2
      subst a
      cases hc2 : (o2 == targetOid && na.id == na.id)
      · simp only [hc2, Bool.false_eq_true, ↓reduceIte] at hv2
        exfalso
        exact hardWitnessVal_ne_sampleValSucc na.domain o2
          ((Option.some.inj hv1).trans (Option.some.inj hv2).symm)
      · simp only [Bool.and_eq_true, beq_iff_eq] at hc2
        exact hc1.1.trans hc2.1.symm

/-- Every `ValidPresencePattern` on a declared class is realized by an object of an admissible
    model of size at most `modelBound A` realizing every reference context. -/
theorem presencePattern_realizable (A : AbstractSyntax) (hreal : RealizableSchema A)
    {c : ClassDecl} (hc : c ∈ A.classes) (pat : AttrId → Bool)
    (hpat : ValidPresencePattern A c.id pat) :
    ∃ X : DomainModel, Admissible A X ∧ X.objs.length ≤ modelBound A ∧
      (∀ r ∈ A.refs, r.isContainment = false → HasRefContext A X r.id) ∧
      ∃ o ∈ X.objs, o.cls = c.id ∧ ∀ k, (o.attrs k).isSome = pat k := by
  obtain ⟨P, hP, hlen⟩ := canonical_posSet A hreal
  obtain ⟨δ, hδ, hδcls, _⟩ := repOid_spec (hP.realized c hc)
  have hneq : ∀ γ ∈ P, γ ≠ δ → (P.idxOf γ == P.idxOf δ) = false := by
    intro γ hγ hne
    exact beq_eq_false_iff_ne.mpr fun h => hne (idxOf_inj hγ hδ h)
  have hext : ∀ a oid v, patchAttrVal (.pattern (P.idxOf δ) pat) a oid = some v →
      sampleValForDomain a.domain (oid + 1) = v := by
    intro a oid v hv
    simp only [patchAttrVal] at hv
    split at hv
    · split at hv
      · exact Option.some.inj hv
      · cases hv
    · exact Option.some.inj hv
  have hok : PatchOk A P (.pattern (P.idxOf δ) pat) := by
    refine ⟨?_, ?_, ?_, ?_⟩
    · intro γ hγ a ha hown hreq hndef
      by_cases hγδ : γ = δ
      · subst hγδ
        have hp : pat a.id = true := hpat.2.1 a ha (hown.trans hδcls) hreq hndef
        simp [patchAttrVal, hp]
      · simp [patchAttrVal, hneq γ hγ hγδ]
    · intro γ _ a _ _ v hv
      rw [← hext a _ v hv]; exact sampleValForDomain_inLexDomain _ _
    · intro γ hγ inv hinv hcls
      by_cases hγδ : γ = δ
      · subst hγδ
        obtain ⟨k, hk, hpk⟩ := hpat.2.2 inv hinv (hcls.trans hδcls)
        obtain ⟨a, ha, hid, hown⟩ := (hreal.disj_inv_attrs inv hinv).2 k hk
        refine ⟨a, ha, hid ▸ hk, hown, ?_⟩
        rw [← hid] at hpk
        simp [patchAttrVal, hpk]
      · obtain ⟨a, ha, hm, ho⟩ := hreal.disj_witness hinv
        exact ⟨a, ha, hm, ho, by simp [patchAttrVal, hneq γ hγ hγδ]⟩
    · intro a _ _ γ1 h1 γ2 h2 _ _ v hv1 hv2
      have hinj := sampleValForDomain_inj a.domain ((hext a _ v hv1).trans (hext a _ v hv2).symm)
      exact idxOf_inj h1 h2 (by omega)
  refine ⟨treeModel A (.pattern (P.idxOf δ) pat) P, treeModel_admissible A hreal P hP _ hok,
    by rw [treeModel_length]; exact hlen,
    fun r hr hnon => (treeModel_ref_context A hreal hP _ hr hnon).1,
    treeObj A (.pattern (P.idxOf δ) pat) P δ, treeObj_mem hδ, hδcls, ?_⟩
  intro k
  change (attrsFor A (.pattern (P.idxOf δ) pat) (posCls δ) (P.idxOf δ) k).isSome = pat k
  rw [hδcls]
  unfold attrsFor
  cases hf : A.attrs.find? (fun a => a.id == k) with
  | none =>
    simp only [Option.bind_none, Option.isSome_none]
    symm
    apply Bool.eq_false_iff.mpr
    intro hpk
    obtain ⟨a, ha, hid, _⟩ := hpat.1 k hpk
    rw [← hid, find_attr_id_eq_some_list A.attrs hreal.attrs_ids_nodup ha] at hf
    cases hf
  | some a =>
    have haMem : a ∈ A.attrs := List.mem_of_find?_eq_some hf
    have haId : a.id = k := beq_iff_eq.mp (List.find?_some (p := fun b : AttrDecl => b.id == k) hf)
    simp only [Option.bind_some]
    cases hown : (a.owner == c.id)
    · simp only [Bool.false_eq_true, ↓reduceIte, Option.isSome_none]
      symm
      apply Bool.eq_false_iff.mpr
      intro hpk
      obtain ⟨b, hb, hbid, hbown⟩ := hpat.1 k hpk
      have hab : a = b := attr_eq_of_id_eq A hreal.attrs_ids_nodup haMem hb (haId.trans hbid.symm)
      subst b
      simp [hbown] at hown
    · simp only [↓reduceIte, patchAttrVal, beq_self_eq_true, haId]
      cases pat k <;> rfl

/-- When `isAttrForcedPresent A na = false`, some admissible model of size at most
    `modelBound A` realizing every reference context has an instance of `na.owner` without `na`. -/
theorem unforced_attr_omission_model (A : AbstractSyntax) (hreal : RealizableSchema A)
    {na : AttrDecl} (hna : na ∈ A.attrs) (hunf : isAttrForcedPresent A na = false) :
    ∃ X : DomainModel,
      Admissible A X ∧
      X.objs.length ≤ modelBound A ∧
      (∀ r ∈ A.refs, r.isContainment = false → HasRefContext A X r.id) ∧
      ∃ x ∈ X.objs, x.cls = na.owner ∧ x.attrs na.id = Option.none := by
  obtain ⟨c, hc, hcid⟩ := hreal.attr_owner_class na hna
  let pat : AttrId → Bool := fun k =>
    A.attrs.any (fun a => a.id == k && a.owner == c.id && k != na.id)
  have hpat : ValidPresencePattern A c.id pat := by
    simp only [isAttrForcedPresent, Bool.or_eq_false_iff, Bool.and_eq_false_iff,
      List.any_eq_false, Bool.and_eq_true, beq_iff_eq] at hunf
    rcases hunf with ⟨hnotMand, hnoSelfDisj⟩
    refine ⟨?_, ?_, ?_⟩
    · intro k hk
      rcases List.any_eq_true.mp hk with ⟨a, ha, hcond⟩
      simp only [Bool.and_eq_true, beq_iff_eq] at hcond
      exact ⟨a, ha, hcond.1.1, hcond.1.2⟩
    · intro a ha hown hreq hndef
      apply List.any_eq_true.mpr
      refine ⟨a, ha, ?_⟩
      have hne : a.id ≠ na.id := by
        intro heq
        have hab : a = na := attr_eq_of_id_eq A hreal.attrs_ids_nodup ha hna heq
        subst a
        rcases hnotMand with hr | hd
        · simp [hreq] at hr
        · simp [hndef] at hd
      simp [hown, hne]
    · intro inv hinv hinvCls
      have hnotAll : (inv.attrs.all fun x => x == na.id) = false :=
        Bool.eq_false_iff.mpr fun hall => hnoSelfDisj inv hinv ⟨hinvCls.trans hcid, hall⟩
      obtain ⟨k, hk, hkne⟩ : ∃ k ∈ inv.attrs, k ≠ na.id := by
        simpa [List.all_eq_false] using hnotAll
      obtain ⟨a, ha, hid, hown⟩ := (hreal.disj_inv_attrs inv hinv).2 k hk
      exact ⟨k, hk, List.any_eq_true.mpr ⟨a, ha, by simp [hid, hown, hinvCls, hkne]⟩⟩
  obtain ⟨X, hadm, hlen, hctx, x, hxMem, hxCls, hxPat⟩ :=
    presencePattern_realizable A hreal hc pat hpat
  refine ⟨X, hadm, hlen, hctx, x, hxMem, hxCls.trans hcid, ?_⟩
  have hpatNone : pat na.id = false := by
    apply Bool.eq_false_iff.mpr
    intro hk
    rcases List.any_eq_true.mp hk with ⟨a, _, hcond⟩
    simp at hcond
  have hisNone : (x.attrs na.id).isSome = false := (hxPat na.id).trans hpatNone
  cases hx : x.attrs na.id with
  | none => rfl
  | some _ => simp [hx] at hisNone

/-! ## 5. No Single-Instance Classes -/

/-- Every declared class of a realizable schema has two distinct instances (two top-level
    objects) in some admissible model of size at most `modelBound A` realizing every reference
    context. -/
theorem every_class_two_instances (A : AbstractSyntax) (hreal : RealizableSchema A)
    {c : ClassDecl} (hc : c ∈ A.classes) :
    ∃ X : DomainModel,
      Admissible A X ∧
      X.objs.length ≤ modelBound A ∧
      (∀ r ∈ A.refs, r.isContainment = false → HasRefContext A X r.id) ∧
      ∃ o1 ∈ X.objs, ∃ o2 ∈ X.objs,
        o1.cls = c.id ∧ o2.cls = c.id ∧ o1.oid ≠ o2.oid := by
  obtain ⟨P, hP, hlen, hα, hβ⟩ := twoTop_posSet A hreal hc
  refine ⟨treeModel A .none P, treeModel_admissible A hreal P hP .none (patchOk_none A hreal P),
    by rw [treeModel_length]; exact hlen,
    fun r hr hnon => (treeModel_ref_context A hreal hP .none hr hnon).1,
    treeObj A .none P ⟨c.id, false, []⟩, treeObj_mem hα, treeObj A .none P ⟨c.id, true, []⟩,
    treeObj_mem hβ, rfl, rfl, fun h => ?_⟩
  have := idxOf_inj hα hβ h
  simp at this

/-- No class of a realizable schema has at most one instance in every admissible model, so
    uniqueness of a naming attribute can only come from a key. -/
theorem no_single_instance_class (A : AbstractSyntax) (hreal : RealizableSchema A)
    {c : ClassDecl} (hc : c ∈ A.classes) :
    ¬ ∀ X : DomainModel, Admissible A X →
        ∀ o1 ∈ X.objs, ∀ o2 ∈ X.objs, o1.cls = c.id → o2.cls = c.id → o1.oid = o2.oid := by
  intro hall
  obtain ⟨X, hadm, _, _, o1, ho1, o2, ho2, hc1, hc2, hne⟩ := every_class_two_instances A hreal hc
  exact hne (hall X hadm o1 ho1 o2 ho2 hc1 hc2)

/-- Collision model: when `na` is not a key, some admissible model of size at most
    `modelBound A` realizing every reference context has two distinct instances of `na.owner`
    sharing the same `na` value. -/
theorem nonUnique_collision_model (A : AbstractSyntax) (hreal : RealizableSchema A)
    {na : AttrDecl} (hna : na ∈ A.attrs) (hnotUniq : na.isUnique = false) :
    ∃ X : DomainModel,
      Admissible A X ∧
      X.objs.length ≤ modelBound A ∧
      (∀ r ∈ A.refs, r.isContainment = false → HasRefContext A X r.id) ∧
      ∃ x1 ∈ X.objs, ∃ x2 ∈ X.objs,
        x1.cls = na.owner ∧ x2.cls = na.owner ∧
        x2.oid ≠ x1.oid ∧ (x1.attrs na.id).isSome = true ∧ x2.attrs na.id = x1.attrs na.id := by
  obtain ⟨c, hc, hcid⟩ := hreal.attr_owner_class na hna
  obtain ⟨P, hP, hlen, hαP, hβP⟩ := twoTop_posSet A hreal hc
  let α : Pos := ⟨c.id, false, []⟩
  let β : Pos := ⟨c.id, true, []⟩
  have hneIdx : P.idxOf α ≠ P.idxOf β := fun h => by
    have := idxOf_inj hαP hβP h
    simp at this
  let patch := FlatPatch.setVal (P.idxOf β) na.id (sampleValForDomain na.domain (P.idxOf α + 1))
  have hok : PatchOk A P patch := by
    apply PatchOk.of_uniform
    · intro _ _ _ _ oid; simp only [patch, patchAttrVal]; split <;> rfl
    · intro a ha oid v hv
      simp only [patch, patchAttrVal] at hv
      split at hv
      · rename_i hcond
        simp only [Bool.and_eq_true, beq_iff_eq] at hcond
        have haeq : a = na := attr_eq_of_id_eq A hreal.attrs_ids_nodup ha hna hcond.2
        subst a
        rw [← Option.some.inj hv]; exact sampleValForDomain_inLexDomain na.domain _
      · rw [← Option.some.inj hv]; exact sampleValForDomain_inLexDomain a.domain (oid + 1)
    · intro inv hinv oid
      obtain ⟨a, ha, hm, ho⟩ := hreal.disj_witness hinv
      exact ⟨a, ha, hm, ho, by simp only [patch, patchAttrVal]; split <;> rfl⟩
    · intro a ha hu o1 o2 v hv1 hv2
      have hneId : (a.id == na.id) = false := by
        apply Bool.eq_false_iff.mpr
        intro hid
        have hab : a = na := attr_eq_of_id_eq A hreal.attrs_ids_nodup ha hna (beq_iff_eq.mp hid)
        subst a; simp [hnotUniq] at hu
      simp only [patch, patchAttrVal, hneId, Bool.and_false, Bool.false_eq_true, ↓reduceIte,
        Option.some.injEq] at hv1 hv2
      have hinj := sampleValForDomain_inj a.domain (hv1.trans hv2.symm)
      omega
  have hownα : na.owner = posCls α := hcid.symm
  have hownβ : na.owner = posCls β := hcid.symm
  have hneB : (P.idxOf α == P.idxOf β) = false := beq_eq_false_iff_ne.mpr hneIdx
  refine ⟨treeModel A patch P, treeModel_admissible A hreal P hP patch hok,
    by rw [treeModel_length]; exact hlen,
    fun r hr hnon => (treeModel_ref_context A hreal hP patch hr hnon).1,
    treeObj A patch P α, treeObj_mem hαP, treeObj A patch P β, treeObj_mem hβP,
    hownα.symm, hownβ.symm, fun h => hneIdx h.symm, ?_, ?_⟩
  · change (attrsFor A patch (posCls α) (P.idxOf α) na.id).isSome = true
    rw [attrsFor_of_attr A patch hreal.attrs_ids_nodup hna hownα]
    simp [patch, patchAttrVal, hneB]
  · change attrsFor A patch (posCls β) (P.idxOf β) na.id =
      attrsFor A patch (posCls α) (P.idxOf α) na.id
    rw [attrsFor_of_attr A patch hreal.attrs_ids_nodup hna hownβ,
      attrsFor_of_attr A patch hreal.attrs_ids_nodup hna hownα]
    simp [patch, patchAttrVal, hneB]

end HybridPLCore
