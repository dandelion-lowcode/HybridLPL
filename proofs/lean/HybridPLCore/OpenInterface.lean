import HybridPLCore.CheckedComposition
import HybridPLCore.Soundness

namespace HybridPLCore

private def nodeFacts (n : NodeMapping) := {n with shape := ""}
private def edgeFacts (e : EdgeMapping) := {e with lineStyle := ""}

/-- Normal forms retain guarded, unresolved contributions. Only rendering styles
    and the documentary module label disappear. -/
def extractInterface (m : LanguageModule) : LanguageModule :=
  {m with
    id := ""
    nodeMappings := m.nodeMappings.map nodeFacts
    edgeMappings := m.edgeMappings.map edgeFacts}

def openInterfaces (ms : List LanguageModule) := ms.map extractInterface

theorem openInterfaces_append (ms ns : List LanguageModule) :
    openInterfaces (ms ++ ns) = openInterfaces ms ++ openInterfaces ns := List.map_append

private def eraseRendering (L : HybridLanguage) : HybridLanguage :=
  {L with graph := {L.graph with
    nodeMappings := L.graph.nodeMappings.map nodeFacts
    edgeMappings := L.graph.edgeMappings.map edgeFacts}}

theorem compose_interfaces (ms : List LanguageModule) :
    composeModules (openInterfaces ms) = eraseRendering (composeModules ms) := by
  simp [openInterfaces, composeModules, effectiveAttrs, effectiveSites, effectiveRefs, attrIdsOf, siteIdsOf, extractInterface, eraseRendering, List.flatMap_map,
    List.map_flatMap]

private theorem analyze_erase (L : HybridLanguage) :
    analyzeProduct (eraseRendering L) = analyzeProduct L := by
  have reachN (n : Nat) (r : List ProdId) :
      prodReachN n (eraseRendering L) r = prodReachN n L r := by
    induction n generalizing r with
    | zero => rfl
    | succ n ih => exact ih (prodStep L r)
  have rp : prodReachableProds (eraseRendering L) = prodReachableProds L := by
    simp only [prodReachableProds, prodReachable, prodReachableBound, reachN]
    rfl
  have rep (r : RepReq) : productRepFail (eraseRendering L) r = productRepFail L r := by
    cases h : r.attrOpt <;>
      simp only [productRepFail, h, prodReachableClassReps, prodReachableAttrReps, rp] <;>
      simp [eraseRendering, List.map_map, List.flatMap_map, Function.comp_def, nodeFacts, edgeFacts]
  have rd : refDrawn (eraseRendering L) = refDrawn L := by
    funext rid
    simp [refDrawn, eraseRendering, nodeFacts, List.any_map, Function.comp_def]
  have pca : productConstructorAdequate (eraseRendering L) = productConstructorAdequate L := by
    funext cls o
    simp only [productConstructorAdequate, rd]
    rfl
  have con (r : ConstrReq) : productConstrReqFail (eraseRendering L) r = productConstrReqFail L r := by
    simp only [productConstrReqFail, prodReachableConstructors, rp, pca]
    rfl
  have sites : prodActiveSitesForRef (eraseRendering L) = prodActiveSitesForRef L := by
    funext r
    simp only [prodActiveSitesForRef, rp]
  have tg : productTwGuaranteed (eraseRendering L) = productTwGuaranteed L := by
    funext req; simp only [productTwGuaranteed, productTwEligible, sites]; rfl
  have ti : productTwIncompat (eraseRendering L) = productTwIncompat L := by
    funext req; simp only [productTwIncompat, productTwBindingsOk, tg, sites]; rfl
  have ai : productAddrReqIncompat (eraseRendering L) = productAddrReqIncompat L := by
    funext req; simp only [productAddrReqIncompat, sites, ti]; rfl
  have ad : productAddrReqUndeterm (eraseRendering L) = productAddrReqUndeterm L := by
    funext req; simp only [productAddrReqUndeterm, sites, tg]; rfl
  have so : scopeOnIntendedSite (eraseRendering L) = scopeOnIntendedSite L := by
    funext sc; simp only [scopeOnIntendedSite, sites]; rfl
  simp only [analyzeProduct, funext rep, funext con, productUnsupported, rp,
    ai, ad, so]
  rfl

/-- Reference edges are invisible to the analysis: replacing them leaves the outcome unchanged
    (coverage, initialization, and addressability never consult them). -/
theorem analyzeProduct_withRefEdges (L : HybridLanguage) (rs : List RefEdgeMapping) :
    analyzeProduct (L.withRefEdges rs) = analyzeProduct L := by
  have reachN (n : Nat) (r : List ProdId) :
      prodReachN n (L.withRefEdges rs) r = prodReachN n L r := by
    induction n generalizing r with
    | zero => rfl
    | succ n ih => exact ih (prodStep L r)
  have rp : prodReachableProds (L.withRefEdges rs) = prodReachableProds L := by
    simp only [prodReachableProds, prodReachable, prodReachableBound, reachN]
    rfl
  have rep (r : RepReq) : productRepFail (L.withRefEdges rs) r = productRepFail L r := by
    simp only [productRepFail, prodReachableClassReps, prodReachableAttrReps, rp]
    rfl
  have rd : refDrawn (L.withRefEdges rs) = refDrawn L := rfl
  have pca : productConstructorAdequate (L.withRefEdges rs) = productConstructorAdequate L := by
    funext cls o
    simp only [productConstructorAdequate, rd]
    rfl
  have con (r : ConstrReq) : productConstrReqFail (L.withRefEdges rs) r = productConstrReqFail L r := by
    simp only [productConstrReqFail, prodReachableConstructors, rp, pca]
    rfl
  have sites : prodActiveSitesForRef (L.withRefEdges rs) = prodActiveSitesForRef L := by
    funext r
    simp only [prodActiveSitesForRef, rp]
  have tg : productTwGuaranteed (L.withRefEdges rs) = productTwGuaranteed L := by
    funext req; simp only [productTwGuaranteed, productTwEligible, sites]; rfl
  have ti : productTwIncompat (L.withRefEdges rs) = productTwIncompat L := by
    funext req; simp only [productTwIncompat, productTwBindingsOk, tg, sites]; rfl
  have ai : productAddrReqIncompat (L.withRefEdges rs) = productAddrReqIncompat L := by
    funext req; simp only [productAddrReqIncompat, sites, ti]; rfl
  have ad : productAddrReqUndeterm (L.withRefEdges rs) = productAddrReqUndeterm L := by
    funext req; simp only [productAddrReqUndeterm, sites, tg]; rfl
  have so : scopeOnIntendedSite (L.withRefEdges rs) = scopeOnIntendedSite L := by
    funext sc; simp only [scopeOnIntendedSite, sites]; rfl
  simp only [analyzeProduct, funext rep, funext con, productUnsupported, rp, ai, ad, so]
  rfl

private theorem wf_erase (L : HybridLanguage) : WellFormed (eraseRendering L) ↔ WellFormed L := by
  have exmap {α β : Type} (f : α → β) (xs : List α) (P : β → Prop) :
      (∃ x ∈ xs.map f, P x) ↔ ∃ x ∈ xs, P (f x) := by
    simp only [List.mem_map]; grind
  have hn (t : CreateTool) := exmap nodeFacts L.graph.nodeMappings
    (fun n => n.id = t.mappingId ∧ n.domainClass = t.domainClass)
  have he (t : CreateTool) := exmap edgeFacts L.graph.edgeMappings
    (fun e => e.id = t.mappingId ∧ e.domainClass = t.domainClass)
  have hre (re : RefEdgeMapping) : TypedRefEdge (eraseRendering L) re ↔ TypedRefEdge L re := by
    simp only [TypedRefEdge, HasAttr, eraseRendering, exmap, nodeFacts]
  have hg : TypedGraph (eraseRendering L) ↔ TypedGraph L := by
    simp only [TypedGraph, hre]
    simp only [eraseRendering, List.forall_mem_map, hn, he, nodeFacts, edgeFacts]
  have hi : declarationGroups (eraseRendering L) = declarationGroups L := by
    simp [declarationGroups, eraseRendering, List.map_map, Function.comp_def, nodeFacts, edgeFacts, allSites]
  simp only [WellFormed, hi, hg]
  rfl

inductive ContextOutcome where
  | error (reason : CompositionConflict)
  | analyzed (outcome : Outcome)
  deriving DecidableEq, Repr

def observeComposition : CompositionResult → ContextOutcome
  | .failure e => .error e
  | .success L => .analyzed (analyzeProduct L)

def analyzeContext (before after : List LanguageModule)
    (m : LanguageModule) (c : Config) : ContextOutcome :=
  observeComposition (composeChecked ((before ++ [m] ++ after).filter (fun x => moduleActive x c)))

private theorem closeProduct_erase (L : HybridLanguage)
    (ar : List (AttrId × LexDomain)) (sr : List (SiteId × List TerminalKind)) :
    closeProduct (eraseRendering L) ar sr =
      match closeProduct L ar sr with
      | .success K => .success (eraseRendering K)
      | .failure e => .failure e := by
  unfold closeProduct
  have ha : (eraseRendering L).abs = L.abs := rfl
  have hs : allSites (eraseRendering L) = allSites L := rfl
  simp only [ha, hs]
  by_cases hC : ¬ (Consistent ar ∧ Consistent sr)
  · rw [ite_eq_left hC]
    rw [ite_eq_left hC]
  · rw [ite_eq_right hC]
    rw [ite_eq_right hC]
    by_cases hT : ¬ (TargetsPresent ar (L.abs.attrs.map (·.id)) ∧
        TargetsPresent sr ((allSites L).map (·.id)))
    · rw [ite_eq_left hT]
      rw [ite_eq_left hT]
    · rw [ite_eq_right hT]
      rw [ite_eq_right hT]
      by_cases hw : WellFormed L
      · have hwe : WellFormed (eraseRendering L) := (wf_erase L).mpr hw
        rw [ite_eq_left hwe]
        rw [ite_eq_left hw]
      · have hwe : ¬ WellFormed (eraseRendering L) := fun h => hw ((wf_erase L).mp h)
        rw [ite_eq_right hwe]
        rw [ite_eq_right hw]

private theorem effectiveAttrs_open (ms : List LanguageModule) :
    effectiveAttrs (openInterfaces ms) = effectiveAttrs ms := by
  simp [effectiveAttrs, effectiveRefs, attrIdsOf, openInterfaces, extractInterface, List.flatMap_map]

private theorem effectiveSites_open (ms : List LanguageModule) :
    effectiveSites (openInterfaces ms) = effectiveSites ms := by
  simp [effectiveSites, effectiveRefs, siteIdsOf, openInterfaces, extractInterface, List.flatMap_map]

private theorem checked_interfaces (ms : List LanguageModule) :
    observeComposition (composeChecked (openInterfaces ms)) =
    observeComposition (composeChecked ms) := by
  unfold composeChecked
  rw [compose_interfaces, effectiveAttrs_open, effectiveSites_open]
  rw [closeProduct_erase]
  cases h : closeProduct (composeModules ms) (effectiveAttrs ms) (effectiveSites ms) with
  | failure e => rfl
  | success L => exact congrArg ContextOutcome.analyzed (analyze_erase L)

private theorem filter_interfaces (ms : List LanguageModule) (c : Config) :
    openInterfaces (ms.filter (fun x => moduleActive x c)) =
    (openInterfaces ms).filter (fun x => moduleActive x c) := by
  simp [openInterfaces, List.filter_map, Function.comp_def, moduleActive, extractInterface]

theorem contextual_substitutability_analysis (m n : LanguageModule)
    (he : extractInterface m = extractInterface n)
    (before after : List LanguageModule) (c : Config) :
    analyzeContext before after m c = analyzeContext before after n c := by
  unfold analyzeContext
  rw [← checked_interfaces, ← checked_interfaces ((before ++ [n] ++ after).filter _)]
  rw [filter_interfaces, filter_interfaces]
  simp only [openInterfaces, List.map_append, List.map_cons, List.map_nil, he]

theorem observed_guarantee (ms : List LanguageModule) (o : Outcome)
    (h : observeComposition (composeChecked ms) = .analyzed o) :
    ∃ L, ValidComposition ms L ∧
      (o = .compatible → SemanticCompatible L) ∧ (o = .incompatible → ¬ SemanticCompatible L) := by
  cases hs : composeChecked ms with
  | failure e => simp [hs, observeComposition] at h
  | success L =>
    have hv := (compose_success_iff ..).mp hs
    have eqo : analyzeProduct L = o := ContextOutcome.analyzed.inj (by simpa [hs, observeComposition] using h)
    exact ⟨L, hv, fun hc => compatible_sound L hv.1 (eqo.trans hc),
      fun hi => incompatible_sound L (eqo.trans hi)⟩

theorem contextual_semantic_guarantees (m n : LanguageModule) (he : extractInterface m = extractInterface n)
    (before after : List LanguageModule) (c : Config) (o : Outcome)
    (ho : analyzeContext before after m c = .analyzed o) :
    ∃ L, ValidComposition ((before ++ [n] ++ after).filter (fun x => moduleActive x c)) L ∧
      (o = .compatible → SemanticCompatible L) ∧ (o = .incompatible → ¬ SemanticCompatible L) :=
  observed_guarantee _ _ ((contextual_substitutability_analysis m n he before after c).symm.trans ho)

end HybridPLCore
