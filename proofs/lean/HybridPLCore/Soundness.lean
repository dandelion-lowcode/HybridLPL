import HybridPLCore.SymbolicAnalysis
import HybridPLCore.WellFormed

namespace HybridPLCore

def SemanticCompatible (L : HybridLanguage) : Prop :=
  WellFormed L ∧ SemanticRepCoverageOk L ∧ SemanticInitAdequacyOk L ∧
  ∀ req ∈ L.intents.addrReqs, SiteWideAddressable L req

private theorem mem_reachable_prods (L : HybridLanguage) (p : Production) :
    p ∈ prodReachableProds L ↔ p ∈ L.text.productions ∧ Reachable L p.id := by
  simp only [prodReachableProds, List.mem_filter, decide_eq_true_eq]
  exact and_congr_right fun hp => mem_prodReachable_iff L p hp

theorem rep_pass_iff (L : HybridLanguage) (wf : WellFormed L) (req : RepReq)
    (hr : req ∈ L.intents.repReqs) :
    productRepFail L req = false ↔ Represented L req := by
  have own := (wf.2.2.2.2.2.2.1.1 req hr).2
  cases h : req.attrOpt with
  | none =>
    simp [productRepFail, Represented, h, prodReachableClassReps,
      mem_reachable_prods, and_assoc, List.any_eq_true]
    grind
  | some aid =>
    have ha := own aid (by simp [h])
    simp [productRepFail, Represented, h, ha, prodReachableAttrReps,
      mem_reachable_prods, and_assoc, List.any_eq_true]
    grind

theorem constructor_mem_iff (L : HybridLanguage) (o : ToolCapSummary) :
    o ∈ prodReachableConstructors L ↔ EnabledOperation L o := by
  simp only [prodReachableConstructors, List.mem_append, List.mem_map,
    mem_reachable_prods, EnabledOperation, toolCapOf, prodCapOf]
  grind

theorem init_pass_iff (L : HybridLanguage) (req : ConstrReq) :
    productConstrReqFail L req = false ↔ InitSatisfied L req := by
  have adequate (o : ToolCapSummary) (hc : o.domainClass = req.classId) :
      productConstructorAdequate L req.classId o = true ↔ ConstructorAdequate L.abs (RefDrawn L) o := by
    simp [productConstructorAdequate, ConstructorAdequate, hc, List.all_eq_true, List.any_eq_true,
      ← refDrawn_iff]
    intro _
    refine forall_congr' fun r => imp_congr_right fun _ => and_congr_right fun _ => ?_
    cases o.graphical <;> simp
  cases hm : req.mode <;>
    simp [productConstrReqFail, InitSatisfied, hm, List.any_eq_true, List.all_eq_true,
      constructor_mem_iff] <;> grind

private theorem addr_pass (L : HybridLanguage) (wf : WellFormed L) (req : AddrReq)
    (hi : productAddrReqIncompat L req = false) (hd : productAddrReqUndeterm L req = false) :
    SiteWideAddressable L req := by
  apply derivedGoodAddr_sound
  · intro r hr hid s hs
    obtain ⟨p, hp, _, hs, href⟩ := (mem_activeSite_iff ..).mp hs
    exact ((wf.2.2.2.2.2.1.1 p hp).2.2.2 s hs |>.2 r hr (hid.trans href.symm)).2.1.symm
  · unfold AddrReqDesignOk
    dsimp only
    constructor
    · intro hreq he
      simp [productAddrReqIncompat, hreq, he] at hi
    · cases hm : req.mode with
      | everyActiveSite =>
        simp [productAddrReqUndeterm, hm, List.all_eq_true] at hd
        exact fun s hs => productSiteDesignOk_implies_siteDesignOk L s (hd s hs)
      | someActiveSiteAllTargets =>
        intro hne
        have hsite : (prodActiveSitesForRef L req.refId).any (fun _ => true) = true := by
          cases hh : prodActiveSitesForRef L req.refId <;> simp_all
        simp [productAddrReqUndeterm, hm, hsite, List.any_eq_true] at hd
        obtain ⟨s, hs, hok⟩ := hd
        exact ⟨s, hs, productSiteDesignOk_implies_siteDesignOk L s hok⟩
      | everyTargetSomeSite =>
        intro hne
        have hsite : (prodActiveSitesForRef L req.refId).any (fun _ => true) = true := by
          cases hh : prodActiveSitesForRef L req.refId <;> simp_all
        simp only [productAddrReqUndeterm, hm, hsite, Bool.true_and, Bool.not_eq_false'] at hd
        exact productTwGuaranteed_sound L req hd

theorem addr_incompat_sound (L : HybridLanguage) (wf : WellFormed L) (req : AddrReq)
    (hf : productAddrReqIncompat L req = true) :
    ¬ SiteWideAddressable L req := by
  intro hsw
  unfold SiteWideAddressable at hsw
  rw [semanticSites_eq] at hsw
  rcases hsw with ⟨hreqSite, hmode⟩
  unfold productAddrReqIncompat at hf
  simp only [Bool.or_eq_true, Bool.and_eq_true] at hf
  rcases hf with ⟨hreq, hnoSite⟩ | hmFail
  · simp only [Bool.not_eq_true', List.any_eq_false] at hnoSite
    exact hreqSite hreq (List.eq_nil_iff_forall_not_mem.mpr fun s hs => by simpa using hnoSite s hs)
  · cases hm : req.mode with
    | everyActiveSite =>
      simp only [hm, List.any_eq_true] at hmFail hmode
      obtain ⟨s, hs, hinc⟩ := hmFail
      exact productSiteIncompat_refutes_siteAddressed L wf hs hinc (hmode s hs)
    | someActiveSiteAllTargets =>
      simp only [hm, Bool.and_eq_true, Bool.not_not, List.any_eq_true, List.all_eq_true] at hmFail
      simp only [hm] at hmode
      obtain ⟨⟨s0, hs0, _⟩, hallInc⟩ := hmFail
      have hne : prodActiveSitesForRef L req.refId ≠ [] := List.ne_nil_of_mem hs0
      obtain ⟨s, hs, hsa⟩ := hmode hne
      exact productSiteIncompat_refutes_siteAddressed L wf hs (hallInc s hs) hsa
    | everyTargetSomeSite =>
      simp only [hm] at hmFail hmode
      obtain ⟨hne, X, hadm, _, u, hctx, tgt, htgt, htid, x, hx, hxcls, hnres⟩ :=
        productTwIncompat_counterexample L req wf hmFail
      obtain ⟨s, hs, sc, hsc, hsid, hres⟩ := hmode hne X hadm u hctx tgt
        (List.mem_filter.mpr ⟨htgt, by simp [htid]⟩) x hx (L.abs.conforms_of_eq hxcls)
      exact hnres s hs sc hsc hsid hres

private theorem compatible_flags (u i d : Bool) :
    combineOutcomes u i d = .compatible ↔ u = false ∧ i = false ∧ d = false := by
  cases u <;> cases i <;> cases d <;> decide

theorem compatible_sound (L : HybridLanguage) (wf : WellFormed L)
    (hc : analyzeProduct L = .compatible) : SemanticCompatible L := by
  obtain ⟨_, hi, hd⟩ := compatible_flags .. |>.mp hc
  simp only [Bool.or_eq_false_iff, List.any_eq_false] at hi hd
  exact ⟨wf, fun r hr => (rep_pass_iff L wf r hr).mp (Bool.eq_false_iff.mpr (hi.1.1 r hr)),
    fun r hr => (init_pass_iff L r).mp (Bool.eq_false_iff.mpr (hi.1.2 r hr)),
    fun r hr => addr_pass L wf r (Bool.eq_false_iff.mpr (hi.2 r hr))
      (Bool.eq_false_iff.mpr (hd r hr))⟩

theorem incompatible_sound (L : HybridLanguage) (hi : analyzeProduct L = .incompatible) :
    ¬ SemanticCompatible L := by
  rintro ⟨wf, hrep, hinit, haddr⟩
  have bad (u i d : Bool) : combineOutcomes u i d = .incompatible → i = true := by
    cases u <;> cases i <;> cases d <;> decide
  have h := bad _ _ _ hi
  simp only [Bool.or_eq_true, List.any_eq_true] at h
  rcases h with ((⟨r, hr, hf⟩ | ⟨r, hr, hf⟩) | ⟨r, hr, hf⟩)
  · rw [(rep_pass_iff L wf r hr).mpr (hrep r hr)] at hf
    contradiction
  · rw [(init_pass_iff L r).mpr (hinit r hr)] at hf
    contradiction
  · exact addr_incompat_sound L wf r hf (haddr r hr)

end HybridPLCore
