/-
  HybridPLCore.RealizableModels: attribute-valuation patches (`FlatPatch`, `attrsFor`) and
  attribute-presence patterns, used by the canonical models of `NestedModels`.
-/
import HybridPLCore.DomainSemantics

namespace HybridPLCore

/-! ## 1. Attribute-Valuation Patches -/

/-- Attribute-valuation patch on a canonical model: canonical (`none`), single-value override (`setVal`),
    per-attribute presence pattern (`pattern`) on a chosen `targetOid`, or an explicit
    per-object assignment (`assign`, indexed by object identifier and attribute). -/
inductive FlatPatch where
  | none
  | setVal (targetOid : Nat) (aid : AttrId) (v : SemVal)
  | pattern (targetOid : Nat) (pat : AttrId → Bool)
  | assign (f : Nat → AttrDecl → Option SemVal)

def patchAttrVal (patch : FlatPatch) (a : AttrDecl) (oid : Nat) : Option SemVal :=
  match patch with
  | .none => some (sampleValForDomain a.domain (oid + 1))
  | .setVal targetOid aid v =>
    if oid == targetOid && a.id == aid then some v
    else some (sampleValForDomain a.domain (oid + 1))
  | .pattern targetOid pat =>
    if oid == targetOid then
      if pat a.id then some (sampleValForDomain a.domain (oid + 1)) else Option.none
    else some (sampleValForDomain a.domain (oid + 1))
  | .assign f => f oid a

def attrsFor (A : AbstractSyntax) (patch : FlatPatch)
    (cls : ClassId) (oid : Nat) : AttrId → Option SemVal :=
  fun k =>
    (A.attrs.find? (fun a => a.id == k)).bind fun a =>
      if a.owner == cls then patchAttrVal patch a oid else Option.none

theorem find_attr_id_eq_some_list (xs : List AttrDecl)
    (hids : (xs.map (·.id)).Nodup) {a : AttrDecl} (ha : a ∈ xs) :
    xs.find? (fun b => b.id == a.id) = some a := by
  induction xs with
  | nil => simp at ha
  | cons b rest ih =>
    simp only [List.map_cons, List.nodup_cons] at hids
    rcases hids with ⟨hbid, hrest⟩
    rcases List.mem_cons.mp ha with rfl | hain
    · simp [List.find?_cons_of_pos]
    · have hne : (b.id == a.id) = false := by
        have hne' : b.id ≠ a.id := by
          intro h; apply hbid; rw [h]
          exact List.mem_map_of_mem (f := (·.id)) hain
        simpa [beq_iff_eq] using hne'
      rw [List.find?_cons_of_neg]
      · exact ih hrest hain
      · simp [hne]

theorem attr_eq_of_id_eq (A : AbstractSyntax) {a1 a2 : AttrDecl}
    (hids : (A.attrs.map (·.id)).Nodup)
    (h1 : a1 ∈ A.attrs) (h2 : a2 ∈ A.attrs) (hid : a1.id = a2.id) : a1 = a2 := by
  have hf1 := find_attr_id_eq_some_list A.attrs hids h1
  have hf2 := find_attr_id_eq_some_list A.attrs hids h2
  rw [hid] at hf1
  exact Option.some.inj (hf1.symm.trans hf2)

theorem find_ref_id_eq_some_list (xs : List RefDecl)
    (hids : (xs.map (·.id)).Nodup) {a : RefDecl} (ha : a ∈ xs) :
    xs.find? (fun b => b.id == a.id) = some a := by
  induction xs with
  | nil => simp at ha
  | cons b rest ih =>
    simp only [List.map_cons, List.nodup_cons] at hids
    rcases hids with ⟨hbid, hrest⟩
    rcases List.mem_cons.mp ha with rfl | hain
    · simp [List.find?_cons_of_pos]
    · have hne : (b.id == a.id) = false := by
        have hne' : b.id ≠ a.id := by
          intro h; apply hbid; rw [h]
          exact List.mem_map_of_mem (f := (·.id)) hain
        simpa [beq_iff_eq] using hne'
      rw [List.find?_cons_of_neg]
      · exact ih hrest hain
      · simp [hne]

theorem ref_eq_of_id_eq (A : AbstractSyntax) {r1 r2 : RefDecl}
    (hids : (A.refs.map (·.id)).Nodup)
    (h1 : r1 ∈ A.refs) (h2 : r2 ∈ A.refs) (hid : r1.id = r2.id) : r1 = r2 := by
  have hf1 := find_ref_id_eq_some_list A.refs hids h1
  have hf2 := find_ref_id_eq_some_list A.refs hids h2
  rw [hid] at hf1
  exact Option.some.inj (hf1.symm.trans hf2)

theorem attrsFor_of_attr (A : AbstractSyntax) (patch : FlatPatch)
    (hids : (A.attrs.map (·.id)).Nodup) {a : AttrDecl} (ha : a ∈ A.attrs)
    {cls : ClassId} (howner : a.owner = cls) {oid : Nat} :
    attrsFor A patch cls oid a.id = patchAttrVal patch a oid := by
  unfold attrsFor
  rw [find_attr_id_eq_some_list A.attrs hids ha]
  simp [howner]

theorem attrsFor_some_owner (A : AbstractSyntax) (patch : FlatPatch)
    {cls : ClassId} {oid : Nat} {k : AttrId} {v : SemVal}
    (h : attrsFor A patch cls oid k = some v) :
    ∃ a ∈ A.attrs, a.id = k ∧ a.owner = cls := by
  unfold attrsFor at h
  rcases Option.bind_eq_some_iff.mp h with ⟨a, hfind, hif⟩
  by_cases hown : a.owner == cls
  · refine ⟨a, List.mem_of_find?_eq_some hfind,
      beq_iff_eq.mp (List.find?_some (p := fun b : AttrDecl => b.id == k) hfind),
      beq_iff_eq.mp hown⟩
  · simp [hown] at hif

/-! ## 2. Attribute-Presence Patterns -/

/-- Propositional characterization of admissible attribute-presence patterns for class `cls`. -/
def ValidPresencePattern (A : AbstractSyntax) (cls : ClassId) (pat : AttrId → Bool) : Prop :=
  (∀ k, pat k = true → ∃ a ∈ A.attrs, a.id = k ∧ a.owner = cls) ∧
  (∀ a ∈ A.attrs, a.owner = cls → a.required = true → a.hasDefault = false → pat a.id = true) ∧
  (∀ inv ∈ A.disjAttrInvs, inv.cls = cls → ∃ k ∈ inv.attrs, pat k = true)

/-- Every object in any `Admissible A X` induces a `ValidPresencePattern` for its class. -/
theorem admissible_induces_presencePattern {A : AbstractSyntax} {X : DomainModel}
    (hni : A.NoInheritance) (hadm : Admissible A X) {o : SemObj} (ho : o ∈ X.objs) :
    ValidPresencePattern A o.cls (fun k => (o.attrs k).isSome) := by
  rw [admissible_iff_exact hni] at hadm
  obtain ⟨_, _, _, _, hattrs, hdisj, _, _, _, _, _, hclosedAttrs, _⟩ := hadm
  refine ⟨?_, ?_, ?_⟩
  · intro k hk
    cases hv : o.attrs k with
    | none => simp [hv] at hk
    | some v => exact hclosedAttrs o ho k v hv
  · intro a ha hown hreq hndef
    exact (hattrs o ho a ha hown).1 hreq hndef
  · intro inv hinv hcls
    exact hdisj inv hinv o ho hcls.symm

end HybridPLCore
