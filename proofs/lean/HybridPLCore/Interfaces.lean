/-
  HybridPLCore.Interfaces: Compositional capability extraction
  and interface equivalence up to permutation/duplication.
-/
import HybridPLCore.Capabilities

namespace HybridPLCore

def listMemEquiv {α : Type} (xs ys : List α) : Prop :=
  ∀ x, x ∈ xs ↔ x ∈ ys

structure CapEquiv (c1 c2 : CapInterface) : Prop where
  classReps : listMemEquiv c1.classReps c2.classReps
  attrReps : listMemEquiv c1.attrReps c2.attrReps
  refReps : listMemEquiv c1.refReps c2.refReps
  constructors : listMemEquiv c1.constructors c2.constructors
  sites : listMemEquiv c1.sites c2.sites
  scopes : listMemEquiv c1.scopes c2.scopes

theorem CapEquiv.refl (c : CapInterface) : CapEquiv c c :=
  ⟨fun _ => Iff.rfl, fun _ => Iff.rfl, fun _ => Iff.rfl,
   fun _ => Iff.rfl, fun _ => Iff.rfl, fun _ => Iff.rfl⟩

theorem CapEquiv.symm {c1 c2 : CapInterface} (h : CapEquiv c1 c2) : CapEquiv c2 c1 :=
  ⟨fun x => (h.classReps x).symm, fun x => (h.attrReps x).symm,
   fun x => (h.refReps x).symm, fun x => (h.constructors x).symm,
   fun x => (h.sites x).symm, fun x => (h.scopes x).symm⟩

theorem CapEquiv.trans {c1 c2 c3 : CapInterface}
    (h1 : CapEquiv c1 c2) (h2 : CapEquiv c2 c3) : CapEquiv c1 c3 :=
  ⟨fun x => (h1.classReps x).trans (h2.classReps x),
   fun x => (h1.attrReps x).trans (h2.attrReps x),
   fun x => (h1.refReps x).trans (h2.refReps x),
   fun x => (h1.constructors x).trans (h2.constructors x),
   fun x => (h1.sites x).trans (h2.sites x),
   fun x => (h1.scopes x).trans (h2.scopes x)⟩

theorem composeCap_congr_right (ctx c1 c2 : CapInterface) (h : CapEquiv c1 c2) :
    CapEquiv (composeCap ctx c1) (composeCap ctx c2) := by
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩ <;> intro x <;> simp only [composeCap, List.mem_append]
  · rw [h.classReps x]
  · rw [h.attrReps x]
  · rw [h.refReps x]
  · rw [h.constructors x]
  · rw [h.sites x]
  · rw [h.scopes x]

/--
  Compositional capability extraction:
  Extracting capabilities from a composed hybrid language agrees (up to CapEquiv)
  with composing the capability interfaces extracted from its components.
-/
theorem extractCap_compositional (L1 L2 : HybridLanguage) :
    CapEquiv (extractCap (composeLang L1 L2)) (composeCap (extractCap L1) (extractCap L2)) := by
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩ <;> intro x <;>
    simp only [extractCap, composeCap, composeLang, extractGraphCap, extractTextCap,
      List.map_append, List.flatMap_append, List.mem_append]
  · constructor
    · rintro (((h | h) | (h | h)) | (h | h)) <;> simp [h]
    · rintro (((h | h) | h) | ((h | h) | h)) <;> simp [h]
  · constructor
    · rintro (((h | h) | (h | h)) | (h | h)) <;> simp [h]
    · rintro (((h | h) | h) | ((h | h) | h)) <;> simp [h]
  · constructor
    · rintro (h | h) <;> rcases h with h | h <;> simp [h]
    · rintro ((h | h) | (h | h)) <;> simp [h]
  · constructor
    · rintro (h | h) <;> rcases h with h | h <;> simp [h]
    · rintro ((h | h) | (h | h)) <;> simp [h]
  · simp

end HybridPLCore
