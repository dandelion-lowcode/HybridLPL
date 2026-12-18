/-
  HybridPLCore.ContextualEquivalence: Contextual substitutability.
  Interface-driven compatibility depends only on (abs, intents) and the CapInterface,
  so any two modules with equivalent CapInterface (and same abs/intents) are
  contextually substitutable in any context C[·].
-/
import HybridPLCore.Interfaces
import HybridPLCore.DomainSemantics

namespace HybridPLCore

def hasScopeFor (scopes : List ScopeBinding) (sid : SiteId) : Bool :=
  scopes.any (fun sc => sc.siteId == sid)

def siteMeetsDesignContract (A : AbstractSyntax) (scopes : List ScopeBinding)
    (sc_s : SiteCapSummary) : Bool :=
  scopes.any fun sc =>
    (sc.siteId == sc_s.siteId) &&
    A.attrs.any fun na =>
      (na.id == sc.namingAttr) &&
      (na.owner == sc_s.targetClass) &&
      (na.domain != .eint) &&
      na.required &&
      na.isUnique &&
      sc_s.terminals.any (fun t => domainLeq na.domain t)

def interfaceSatisfiesIntentions (A : AbstractSyntax) (D : DesignIntentions)
    (cap : CapInterface) : Prop :=
  (∀ req ∈ D.repReqs,
    match req.attrOpt with
    | none => req.classId ∈ cap.classReps
    | some aid => aid ∈ cap.attrReps) ∧
  (∀ creq ∈ D.constrReqs,
    let ops := cap.constructors.filter (fun o => o.domainClass == creq.classId)
    let mandAttrs := (A.attrs.filter (fun a => a.owner == creq.classId && a.required && !a.hasDefault)).map (·.id)
    let mandRefs := (A.refs.filter (fun r => r.owner == creq.classId && !r.isContainment && r.required)).map (·.id)
    let adequate (o : ToolCapSummary) : Bool :=
      mandAttrs.all (fun a => a ∈ o.initAttrs) && mandRefs.all (fun r => r ∈ o.initRefs)
    match creq.mode with
    | .atLeastOne => ∃ o ∈ ops, adequate o = true
    | .everyEnabled => ops ≠ [] ∧ ∀ o ∈ ops, adequate o = true) ∧
  (∀ areq ∈ D.addrReqs,
    let sites := cap.sites.filter (fun s => s.refId == areq.refId)
    (areq.requireSite = true → sites ≠ []) ∧
    match areq.mode with
    | .everyActiveSite => ∀ s ∈ sites, siteMeetsDesignContract A cap.scopes s = true
    | .someActiveSiteAllTargets => sites ≠ [] → ∃ s ∈ sites, siteMeetsDesignContract A cap.scopes s = true
    | .everyTargetSomeSite => sites ≠ [] → ∃ s ∈ sites, siteMeetsDesignContract A cap.scopes s = true)

private theorem siteMeetsDesignContract_congr (A : AbstractSyntax) {sc1 sc2 : List ScopeBinding}
    (h : ∀ x, x ∈ sc1 ↔ x ∈ sc2) (s : SiteCapSummary) :
    siteMeetsDesignContract A sc1 s = siteMeetsDesignContract A sc2 s := by
  apply Bool.eq_iff_iff.mpr
  simp only [siteMeetsDesignContract, List.any_eq_true]
  constructor
  · rintro ⟨sc, hmem, hok⟩
    exact ⟨sc, (h sc).mp hmem, hok⟩
  · rintro ⟨sc, hmem, hok⟩
    exact ⟨sc, (h sc).mpr hmem, hok⟩

private theorem filter_ne_nil_of_mem_equiv {α : Type} {xs ys : List α} (p : α → Bool)
    (h : ∀ x, x ∈ xs ↔ x ∈ ys) (hne : xs.filter p ≠ []) : ys.filter p ≠ [] := by
  intro hemp
  apply hne
  cases hf : xs.filter p with
  | nil => rfl
  | cons a _ =>
    have ha : a ∈ xs.filter p := by simp [hf]
    simp only [List.mem_filter] at ha
    have ha' : a ∈ ys.filter p := by simp only [List.mem_filter]; exact ⟨(h a).mp ha.1, ha.2⟩
    simp [hemp] at ha'

private theorem interfaceSatisfiesIntentions_imp (A : AbstractSyntax) (D : DesignIntentions)
    {c1 c2 : CapInterface} (h : CapEquiv c1 c2) :
    interfaceSatisfiesIntentions A D c1 → interfaceSatisfiesIntentions A D c2 := by
  rintro ⟨hrep, hcon, haddr⟩
  refine ⟨?_, ?_, ?_⟩
  · intro req hreq
    have h1 := hrep req hreq
    cases hattr : req.attrOpt with
    | none => simp only [hattr] at h1 ⊢; exact (h.classReps req.classId).mp h1
    | some aid => simp only [hattr] at h1 ⊢; exact (h.attrReps aid).mp h1
  · intro creq hcreq
    have h1 := hcon creq hcreq
    cases hmode : creq.mode with
    | atLeastOne =>
      simp only [hmode] at h1 ⊢
      rcases h1 with ⟨o, ho, had⟩
      simp only [List.mem_filter] at ho ⊢
      exact ⟨o, ⟨(h.constructors o).mp ho.1, ho.2⟩, had⟩
    | everyEnabled =>
      simp only [hmode] at h1 ⊢
      rcases h1 with ⟨hne, hall⟩
      refine ⟨filter_ne_nil_of_mem_equiv _ h.constructors hne, ?_⟩
      intro o ho
      simp only [List.mem_filter] at ho
      exact hall o (by simp only [List.mem_filter]; exact ⟨(h.constructors o).mpr ho.1, ho.2⟩)
  · intro areq hareq
    rcases haddr areq hareq with ⟨hreq, hmode⟩
    refine ⟨fun hq => filter_ne_nil_of_mem_equiv _ h.sites (hreq hq), ?_⟩
    cases hm : areq.mode with
    | everyActiveSite =>
      simp only [hm] at hmode ⊢
      intro s hs
      simp only [List.mem_filter] at hs
      rw [← siteMeetsDesignContract_congr A h.scopes s]
      exact hmode s (by simp only [List.mem_filter]; exact ⟨(h.sites s).mpr hs.1, hs.2⟩)
    | someActiveSiteAllTargets =>
      simp only [hm] at hmode ⊢
      intro hne
      rcases hmode (filter_ne_nil_of_mem_equiv _ (fun x => (h.sites x).symm) hne) with ⟨s, hs, hok⟩
      simp only [List.mem_filter] at hs
      refine ⟨s, by simp only [List.mem_filter]; exact ⟨(h.sites s).mp hs.1, hs.2⟩, ?_⟩
      rw [← siteMeetsDesignContract_congr A h.scopes s]; exact hok
    | everyTargetSomeSite =>
      simp only [hm] at hmode ⊢
      intro hne
      rcases hmode (filter_ne_nil_of_mem_equiv _ (fun x => (h.sites x).symm) hne) with ⟨s, hs, hok⟩
      simp only [List.mem_filter] at hs
      refine ⟨s, by simp only [List.mem_filter]; exact ⟨(h.sites s).mp hs.1, hs.2⟩, ?_⟩
      rw [← siteMeetsDesignContract_congr A h.scopes s]; exact hok

theorem interfaceSatisfiesIntentions_congr (A : AbstractSyntax) (D : DesignIntentions)
    {c1 c2 : CapInterface} (h : CapEquiv c1 c2) :
    interfaceSatisfiesIntentions A D c1 ↔ interfaceSatisfiesIntentions A D c2 :=
  ⟨interfaceSatisfiesIntentions_imp A D h, interfaceSatisfiesIntentions_imp A D (CapEquiv.symm h)⟩

/--
  Contextual substitutability:
  If M1 and M2 share the same abstract syntax and design intentions and have
  equivalent extracted capability interfaces (`CapEquiv (extractCap M1) (extractCap M2)`),
  then for any context language `C`, `composeLang C M1` satisfies its intentions
  iff `composeLang C M2` does.
-/
theorem contextual_substitutability (C M1 M2 : HybridLanguage)
    (habs : M1.abs = M2.abs) (hint : M1.intents = M2.intents)
    (hcap : CapEquiv (extractCap M1) (extractCap M2)) :
    interfaceSatisfiesIntentions (composeLang C M1).abs (composeLang C M1).intents
      (extractCap (composeLang C M1)) ↔
    interfaceSatisfiesIntentions (composeLang C M2).abs (composeLang C M2).intents
      (extractCap (composeLang C M2)) := by
  have hcap1 := extractCap_compositional C M1
  have hcap2 := extractCap_compositional C M2
  have hcomp : CapEquiv (composeCap (extractCap C) (extractCap M1))
      (composeCap (extractCap C) (extractCap M2)) := by
    refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩ <;> intro x <;>
      simp only [composeCap, List.mem_append]
    · exact or_congr Iff.rfl (hcap.classReps x)
    · exact or_congr Iff.rfl (hcap.attrReps x)
    · exact or_congr Iff.rfl (hcap.refReps x)
    · exact or_congr Iff.rfl (hcap.constructors x)
    · exact or_congr Iff.rfl (hcap.sites x)
    · exact or_congr Iff.rfl (hcap.scopes x)
  have heqCap : CapEquiv (extractCap (composeLang C M1)) (extractCap (composeLang C M2)) :=
    CapEquiv.trans hcap1 (CapEquiv.trans hcomp (CapEquiv.symm hcap2))
  have hA : (composeLang C M1).abs = (composeLang C M2).abs := by
    simp [composeLang, habs]
  have hD : (composeLang C M1).intents = (composeLang C M2).intents := by
    simp [composeLang, hint]
  rw [hA, hD]
  exact interfaceSatisfiesIntentions_congr (composeLang C M2).abs (composeLang C M2).intents heqCap

end HybridPLCore
