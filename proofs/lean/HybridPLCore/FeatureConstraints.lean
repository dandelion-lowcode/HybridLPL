/-
  HybridPLCore.FeatureConstraints: derived feature constraints and their guarantees:
  analyzer-relative weakest sufficient conditions, conservative exclusion soundness, the
  addressability-inclusive exact fragment and its symbolic recognition, the paper's Theorem 3
  (Semantic Soundness and Restricted Exactness: `checked_positive`,
  `checked_export_never_excludes`, `checked_exact`, `checked_weakest_restriction`), and
  failure witness classification.
-/
import HybridPLCore.Soundness
import HybridPLCore.SymbolicConflicts

namespace HybridPLCore

def exportedConstraint (so : SymOutcomes) : BExpr :=
  BExpr.not (phiI so)

/-- Exported constraint accepts iff outcome is not `incompatible`. -/
theorem eval_exportedConstraint_iff (so : SymOutcomes) (c : Config) :
    evalBExpr (exportedConstraint so) c = true ↔ evalSymOutcomes so c ≠ .incompatible := by
  simp only [exportedConstraint, evalBExpr, Bool.not_eq_true', ne_eq]
  rw [evalSymOutcomes_iff_phiI]
  cases evalBExpr (phiI so) c <;> simp

/--
  Conservative exclusion soundness:
  An exported constraint NEVER excludes any configuration whose outcome is `.compatible`
  (or `.undetermined`). It rejects ONLY `.incompatible` configurations.
-/
theorem exportedConstraint_never_excludes_compatible (so : SymOutcomes) (c : Config)
    (hc : evalSymOutcomes so c = .compatible) :
    evalBExpr (exportedConstraint so) c = true := by
  rw [eval_exportedConstraint_iff]
  intro h; rw [hc] at h; cases h

/--
  Analyzer-relative weakest sufficient condition (outcome level; the paper's Theorem 3(iii) is
  `checked_weakest_restriction`):
  On any feature model where `uCond` and `dCond` are false,
  `exportedConstraint so` is logically equivalent to `.compatible`, and is the WEAKEST
  sufficient condition among all BExpr formulas implying `.compatible` on valid configs.
-/
theorem weakest_sufficient_constraint (fm : FeatureModel) (so : SymOutcomes)
    (hu : ∀ c, ValidConfig fm c → evalBExpr so.uCond c = false)
    (hd : ∀ c, ValidConfig fm c → evalBExpr so.dCond c = false) :
    (∀ c, ValidConfig fm c → (evalBExpr (exportedConstraint so) c = true ↔ evalSymOutcomes so c = .compatible)) ∧
    (∀ psi : BExpr, (∀ c, ValidConfig fm c → evalBExpr psi c = true → evalSymOutcomes so c = .compatible) →
      BImplies fm psi (exportedConstraint so)) := by
  constructor
  · intro c hvc
    rw [eval_exportedConstraint_iff]
    simp only [evalSymOutcomes, combineOutcomes, hu c hvc, hd c hvc, Bool.false_eq_true, ↓reduceIte]
    cases evalBExpr so.iCond c <;> simp
  · intro psi hpsi c hvc hpc
    have hcomp := hpsi c hvc hpc
    exact exportedConstraint_never_excludes_compatible so c hcomp

/-- Unconditional weakest sufficient formula for `.compatible`: `phiC so` characterizes
    `evalSymOutcomes so c = .compatible` across ALL configurations, and any sufficient `psi` implies `phiC so`. -/
theorem phiC_weakest_sufficient (fm : FeatureModel) (so : SymOutcomes) :
    (∀ c, evalBExpr (phiC so) c = true ↔ evalSymOutcomes so c = .compatible) ∧
    (∀ psi : BExpr, (∀ c, ValidConfig fm c → evalBExpr psi c = true → evalSymOutcomes so c = .compatible) →
      BImplies fm psi (phiC so)) := by
  constructor
  · intro c; exact (evalSymOutcomes_iff_phiC so c).symm
  · intro psi hpsi c hvc hpc
    exact (evalSymOutcomes_iff_phiC so c).mp (hpsi c hvc hpc)

theorem phiC_semantic (f : LanguageFamily) (c : Config)
    (wf : WellFormed (deriveProductDirect f c))
    (h : evalBExpr (phiC (analyzeFamilySym (liftFamily f))) c = true) :
    SemanticCompatible (deriveProductDirect f c) := by
  apply compatible_sound _ wf
  rw [← eval_analyzeFamilySym_eq_analyzeProduct]
  exact (evalSymOutcomes_iff_phiC ..).mpr h

theorem phiI_semantic (f : LanguageFamily) (c : Config)
    (h : evalBExpr (phiI (analyzeFamilySym (liftFamily f))) c = true) :
    ¬ SemanticCompatible (deriveProductDirect f c) := by
  apply incompatible_sound
  rw [← eval_analyzeFamilySym_eq_analyzeProduct]
  exact (evalSymOutcomes_iff_phiI ..).mpr h

theorem semantic_export (f : LanguageFamily) (c : Config)
    (h : SemanticCompatible (deriveProductDirect f c)) :
    evalBExpr (exportedConstraint (analyzeFamilySym (liftFamily f))) c = true := by
  rw [eval_exportedConstraint_iff, eval_analyzeFamilySym_eq_analyzeProduct]
  exact fun hi => incompatible_sound _ hi h

/-! ## Addressability-Inclusive Exact Fragment and Symbolic Exactness -/

/-- Addressability-inclusive exact fragment: a well-formed language whose abstract syntax is in
    `RealizableSchema` (nested containment) if it has addressability intentions
    (`everyActiveSite`, `someActiveSiteAllTargets`, or `everyTargetSomeSite`), whose bindings on
    the sites of those intentions are global and name by supported domains (any number per site),
    and whose sites use declared terminals only. Representation and constructor intentions are
    unrestricted. -/
abbrev ExactFragment (L : HybridLanguage) : Prop :=
  WellFormed L ∧
  (∀ _req ∈ L.intents.addrReqs, RealizableSchema L.abs) ∧
  (∀ sc ∈ L.integ.scopes, scopeOnIntendedSite L sc = true →
    sc.scope = .global ∧ namingDomainSupported L sc = true) ∧
  ∀ p ∈ L.text.productions, ∀ s ∈ p.sites, ∀ t ∈ s.terminals, t ∈ L.text.predefinedTerminals

/-- Symbolic `BExpr` compilation of `ExactFragment` over a `LiftedLanguage` (no product enumeration). -/
def symExactFragment (l : LiftedLanguage) : BExpr :=
  .and (symWellFormed l)
    (.and
      (symAll l.addrReqs fun _ => symRealizable l)
      (.and
        (symAll l.scopes fun sc =>
          .implies (symScopeOnIntendedSite l sc)
            (.and (.const (sc.scope == .global)) (symNamingDomainSupported l sc)))
        (symAll l.productions fun p =>
          bAllMap p.sites fun s =>
            symSiteTerminals l s fun ts =>
              bAllMap ts fun t =>
                symAny l.predefinedTerminals fun pt => .const (pt == t))))

theorem symExactFragment_spec (l : LiftedLanguage) (c : Config) :
    evalBExpr (symExactFragment l) c = true ↔ ExactFragment (specializeLifted l c) := by
  simp only [symExactFragment, ExactFragment, evalBExpr, Bool.and_eq_true, symWellFormed_spec,
    eval_symAll, eval_bAllMap, eval_symSiteTerminals, eval_symAny, eval_symRealizable,
    checkRealizable_iff, evalBExpr_implies, List.all_eq_true, List.any_eq_true, beq_iff_eq]
  refine and_congr_right fun _ => and_congr ?_ (and_congr ?_ ?_)
  · rfl
  · simp only [eval_symScopeOnIntendedSite, eval_symNamingDomainSupported]
    rfl
  · have hpr : (specializeLifted l c).text.productions =
        (filterGuarded l.productions c).map (applySiteRefinements (filterGuarded l.siteTermRefinements c)) := rfl
    have hpt : (specializeLifted l c).text.predefinedTerminals = filterGuarded l.predefinedTerminals c := rfl
    rw [hpr, hpt, List.forall_mem_map]
    refine forall_congr' fun p => imp_congr_right fun _ => ?_
    simp only [applySiteRefinements_sites, List.forall_mem_map]
    grind

/-- Within `ExactFragment`, any addressability undeterminedness flag implies definite incompatibility. -/
theorem exactFragment_undeterm_implies_incompat (L : HybridLanguage) (hf : ExactFragment L)
    {req : AddrReq} (hreq : req ∈ L.intents.addrReqs)
    (hd : productAddrReqUndeterm L req = true) :
    productAddrReqIncompat L req = true := by
  have hreal := hf.2.1 req hreq
  have hglob : ∀ s ∈ prodActiveSitesForRef L req.refId, ∀ sc ∈ L.integ.scopes,
      sc.siteId = s.id → sc.scope = .global ∧ namingDomainSupported L sc = true :=
    fun s hs sc hsc hsid => hf.2.2.1 sc hsc (scopeOnIntendedSite_of_site hreq hs hsid)
  unfold productAddrReqUndeterm at hd
  unfold productAddrReqIncompat
  cases hm : req.mode with
  | everyActiveSite =>
    simp only [hm, Bool.not_eq_true', List.all_eq_false, Bool.not_eq_true] at hd
    obtain ⟨s, hs, hnotOk⟩ := hd
    simp only [Bool.or_eq_true, List.any_eq_true]
    exact Or.inr ⟨s, hs, not_productSiteDesignOk_implies_incompat L s hreal (hglob s hs) hnotOk⟩
  | someActiveSiteAllTargets =>
    simp only [hm, Bool.and_eq_true, List.any_eq_true, Bool.not_eq_true', List.any_eq_false] at hd
    obtain ⟨⟨s0, hs0, _⟩, hallNotOk⟩ := hd
    simp only [Bool.or_eq_true, Bool.and_eq_true, Bool.not_not, List.any_eq_true, List.all_eq_true]
    refine Or.inr ⟨⟨s0, hs0, trivial⟩, ?_⟩
    intro s hs
    have hfalse : productSiteDesignOk L s = false :=
      Bool.eq_false_iff.mpr (hallNotOk s hs)
    exact not_productSiteDesignOk_implies_incompat L s hreal (hglob s hs) hfalse
  | everyTargetSomeSite =>
    simp only [hm, Bool.and_eq_true] at hd
    simp only [Bool.or_eq_true, productTwIncompat, Bool.and_eq_true]
    exact Or.inr ⟨⟨⟨hd.1, (checkRealizable_iff L.abs).mpr hreal⟩,
      (productTwBindingsOk_iff L req).mpr hglob⟩, hd.2⟩

theorem exactFragment_outcome_dichotomy (L : HybridLanguage) (hf : ExactFragment L) :
    analyzeProduct L = .compatible ∨ analyzeProduct L = .incompatible := by
  have hu : productUnsupported L = false := by
    simp only [productUnsupported, Bool.or_eq_false_iff, List.any_eq_false]
    constructor
    · intro sc hsc
      cases ho : scopeOnIntendedSite L sc
      · simp
      · obtain ⟨hg, hn⟩ := hf.2.2.1 sc hsc ho
        simp [hg, hn]
    · intro p hp
      have hp' := (List.mem_filter.mp hp).1
      simpa [List.any_eq_true] using hf.2.2.2 p hp'
  unfold analyzeProduct
  rw [hu]
  cases hi : (L.intents.repReqs.any (productRepFail L) ||
              L.intents.constrReqs.any (productConstrReqFail L) ||
              L.intents.addrReqs.any (productAddrReqIncompat L)) with
  | true => exact Or.inr rfl
  | false =>
    have hd : L.intents.addrReqs.any (productAddrReqUndeterm L) = false := by
      apply List.any_eq_false.mpr
      intro req hreq hdTrue
      have hincTrue := exactFragment_undeterm_implies_incompat L hf hreq hdTrue
      simp only [Bool.or_eq_false_iff, List.any_eq_false] at hi
      exact hi.2 req hreq hincTrue
    rw [hd]
    exact Or.inl rfl

theorem exact_no_undetermined (f : LanguageFamily) (c : Config)
    (hf : ExactFragment (deriveProductDirect f c)) :
    evalBExpr (phiD (analyzeFamilySym (liftFamily f))) c = false := by
  apply Bool.eq_false_iff.mpr
  intro hD
  have hOut := (evalSymOutcomes_iff_phiD (analyzeFamilySym (liftFamily f)) c).mpr hD
  rw [eval_analyzeFamilySym_eq_analyzeProduct] at hOut
  rcases exactFragment_outcome_dichotomy (deriveProductDirect f c) hf with hc | hi
  · rw [hOut] at hc; cases hc
  · rw [hOut] at hi; cases hi

theorem exact_semantic (f : LanguageFamily) (c : Config)
    (hf : ExactFragment (deriveProductDirect f c)) :
    evalBExpr (phiC (analyzeFamilySym (liftFamily f))) c = true ↔
      SemanticCompatible (deriveProductDirect f c) := by
  refine ⟨phiC_semantic f c hf.1, ?_⟩
  intro hs
  rw [← evalSymOutcomes_iff_phiC, eval_analyzeFamilySym_eq_analyzeProduct]
  rcases exactFragment_outcome_dichotomy (deriveProductDirect f c) hf with hc | hi
  · exact hc
  · exact False.elim (incompatible_sound _ hi hs)

theorem exact_exportedConstraint (f : LanguageFamily) (c : Config)
    (hf : ExactFragment (deriveProductDirect f c)) :
    evalBExpr (exportedConstraint (analyzeFamilySym (liftFamily f))) c = true ↔
      SemanticCompatible (deriveProductDirect f c) := by
  refine ⟨?_, semantic_export f c⟩
  intro hexp
  rw [eval_exportedConstraint_iff, eval_analyzeFamilySym_eq_analyzeProduct] at hexp
  rcases exactFragment_outcome_dichotomy (deriveProductDirect f c) hf with hc | hi
  · exact compatible_sound _ hf.1 hc
  · exact False.elim (hexp hi)

theorem weakest_semantic_constraint (f : LanguageFamily)
    (hf : ∀ c, ValidConfig f.fm c → ExactFragment (deriveProductDirect f c)) (ψ : BExpr)
    (hs : ∀ c, ValidConfig f.fm c → evalBExpr ψ c = true → SemanticCompatible (deriveProductDirect f c)) :
    BImplies f.fm ψ (phiC (analyzeFamilySym (liftFamily f))) :=
  fun c hv hψ => (exact_semantic f c (hf c hv)).mpr (hs c hv hψ)

def SemanticProduct (f : LanguageFamily) (c : Config) : Prop :=
  ∃ L, ValidComposition (f.modules.filter (fun m => moduleActive m c)) L ∧ SemanticCompatible L

def checkedPhiC (l : LiftedLanguage) := BExpr.and (.not (compositionConflict l)) (phiC (analyzeFamilySym l))
def checkedExport (l : LiftedLanguage) :=
  BExpr.and (.not (compositionConflict l)) (exportedConstraint (analyzeFamilySym l))

/-- Theorem 3(i), first implication: `c ⊨ ¬B ∧ Φ_C` implies `GoodProduct(c)`. -/
theorem checked_positive (f : LanguageFamily) (c : Config)
    (h : evalBExpr (checkedPhiC (liftFamily f)) c = true) : SemanticProduct f c := by
  obtain ⟨hcf, hc⟩ : evalBExpr (compositionConflict (liftFamily f)) c = false ∧
      evalBExpr (phiC (analyzeFamilySym (liftFamily f))) c = true := by
    simpa [checkedPhiC, evalBExpr] using h
  have hs := (conflict_free_iff _ _).mp hcf
  rw [specialize_checked_eq_direct, specialize_lift_eq_deriveDirect] at hs
  have hv := (compose_success_iff ..).mp hs
  exact ⟨_, hv, phiC_semantic f c hv.1 hc⟩

/-- Theorem 3(i), second implication: `GoodProduct(c)` implies `c ⊨ ¬B ∧ ¬Φ_I`. -/
theorem checked_export_never_excludes (f : LanguageFamily) (c : Config)
    (h : SemanticProduct f c) : evalBExpr (checkedExport (liftFamily f)) c = true := by
  obtain ⟨L, hv, hsem⟩ := h
  have hs := (compose_success_iff ..).mpr hv
  have he : deriveProductDirect f c = L := success_language hs
  subst L
  have hcf := (conflict_free_iff (liftFamily f) c).mpr (by
    rw [specialize_checked_eq_direct, specialize_lift_eq_deriveDirect]; exact hs)
  simp [checkedExport, evalBExpr, hcf, semantic_export f c hsem]

/-- Theorem 3(ii) (Restricted exactness): if `c` lies in the exact fragment, then
    `c ⊨ ¬B ∧ Φ_C` iff `GoodProduct(c)`. -/
theorem checked_exact (f : LanguageFamily) (c : Config)
    (hf : ∀ L, ValidComposition (f.modules.filter (fun m => moduleActive m c)) L →
      ExactFragment L) :
    evalBExpr (checkedPhiC (liftFamily f)) c = true ↔ SemanticProduct f c := by
  refine ⟨checked_positive f c, ?_⟩
  rintro h
  obtain ⟨hcf, _⟩ : evalBExpr (compositionConflict (liftFamily f)) c = false ∧ _ := by
    simpa [checkedExport, evalBExpr] using checked_export_never_excludes f c h
  obtain ⟨L, hv, hs⟩ := h
  have he : deriveProductDirect f c = L := success_language ((compose_success_iff ..).mpr hv)
  subst L
  simp [checkedPhiC, evalBExpr, hcf, (exact_semantic f c (hf _ hv)).mpr hs]

/-- Configuration `c` lies in the exact fragment (paper, Section 5.5): every successfully
    composed product at `c` lies in `ExactFragment`. -/
def InExactFragment (f : LanguageFamily) (c : Config) : Prop :=
  ∀ L, ValidComposition (f.modules.filter (fun m => moduleActive m c)) L →
    ExactFragment L

/-- `ψ` is a sufficient compatibility restriction on the configurations satisfying `S`:
    `c ⊨ ψ` implies `GoodProduct(f, c)` (`SemanticProduct f c`) for every such `c`. -/
def SufficientRestriction (f : LanguageFamily) (S : Config → Prop) (ψ : BExpr) : Prop :=
  ∀ c, S c → evalBExpr ψ c = true → SemanticProduct f c

/--
  Theorem 3(iii) (Weakest sufficient restriction). On the valid configurations of `f` in the
  exact fragment, the strict restriction `¬B ∧ Φ_C` (`checkedPhiC`) is a sufficient compatibility
  restriction, and every sufficient compatibility restriction `ψ` implies it there (logical
  weakness: implication, not formula size). If every valid configuration lies in the exact
  fragment, the same holds over all valid configurations, with implication relative to `F`.
-/
theorem checked_weakest_restriction (f : LanguageFamily) :
    (SufficientRestriction f (fun c => ValidConfig f.fm c ∧ InExactFragment f c)
        (checkedPhiC (liftFamily f)) ∧
      ∀ ψ : BExpr, SufficientRestriction f (fun c => ValidConfig f.fm c ∧ InExactFragment f c) ψ →
        ∀ c, ValidConfig f.fm c → InExactFragment f c →
          evalBExpr ψ c = true → evalBExpr (checkedPhiC (liftFamily f)) c = true) ∧
    ((∀ c, ValidConfig f.fm c → InExactFragment f c) →
      SufficientRestriction f (ValidConfig f.fm) (checkedPhiC (liftFamily f)) ∧
      ∀ ψ : BExpr, SufficientRestriction f (ValidConfig f.fm) ψ →
        BImplies f.fm ψ (checkedPhiC (liftFamily f))) :=
  ⟨⟨fun c _ h => checked_positive f c h,
    fun _ hψ c hv hex h => (checked_exact f c hex).mpr (hψ c ⟨hv, hex⟩ h)⟩,
   fun hall => ⟨fun c _ h => checked_positive f c h,
    fun _ hψ c hv h => (checked_exact f c (hall c hv)).mpr (hψ c hv h)⟩⟩

/--
  Exact failure witness classification:
  Whenever `checkedPhiC (liftFamily f)` evaluates to `false` on a configuration whose
  composed product (if valid) lies in `ExactFragment`, the configuration suffers from EITHER:
  1. A checked module-composition conflict (`composeChecked ... = .failure e`), OR
  2. A valid product `L` exhibiting:
     (a) an independently established representation or constructor violation, OR
     (b) a missing required reference site or missing site scope binding, OR
     (c) a genuine bounded admissible semantic addressability counterexample `X`
         of size `X.objs.length ≤ modelBound L.abs` at one site and binding, OR
     (d) for a target-wise intention, a single bounded admissible model `X` of the same size
         with an intended target that resolves uniquely at NO active site through ANY binding.
-/
theorem checkedPhiC_failure_witness (f : LanguageFamily) (c : Config)
    (hf : ∀ L, ValidComposition (f.modules.filter (fun m => moduleActive m c)) L →
      ExactFragment L)
    (hfail : evalBExpr (checkedPhiC (liftFamily f)) c = false) :
    (∃ e, composeChecked (f.modules.filter (fun m => moduleActive m c)) = .failure e) ∨
    (∃ L, ValidComposition (f.modules.filter (fun m => moduleActive m c)) L ∧
      ((¬ SemanticRepCoverageOk L ∨ ¬ SemanticInitAdequacyOk L) ∨
       (∃ req ∈ L.intents.addrReqs,
         (req.requireSite = true ∧ prodActiveSitesForRef L req.refId = []) ∨
         (∃ s ∈ prodActiveSitesForRef L req.refId, ∀ sc ∈ L.integ.scopes, sc.siteId ≠ s.id)) ∨
       (∃ req ∈ L.intents.addrReqs, ¬ SiteWideAddressable L req ∧
         ∃ s ∈ prodActiveSitesForRef L req.refId, ∃ sc ∈ L.integ.scopes, sc.siteId = s.id ∧
           ∃ X : DomainModel, Admissible L.abs X ∧
             X.objs.length ≤ modelBound L.abs ∧
             ∃ u, IsRefContextFor L.abs X s.ref u ∧
               ∃ x ∈ X.objs, x.cls = s.targetClass ∧
                 ¬ ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x) ∨
       (∃ req ∈ L.intents.addrReqs, req.mode = .everyTargetSomeSite ∧ ¬ SiteWideAddressable L req ∧
         ∃ X : DomainModel, Admissible L.abs X ∧
           X.objs.length ≤ modelBound L.abs ∧
           ∃ u, IsRefContextFor L.abs X req.refId u ∧
             ∃ tgt ∈ L.abs.refs, tgt.id = req.refId ∧
               ∃ x ∈ X.objs, x.cls = tgt.target ∧
                 ∀ s ∈ prodActiveSitesForRef L req.refId, ∀ sc ∈ L.integ.scopes, sc.siteId = s.id →
                   ¬ ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x))) := by
  cases hcf : evalBExpr (compositionConflict (liftFamily f)) c with
  | true =>
    exact Or.inl ((symbolic_conflict_iff_failure f c).mp hcf)
  | false =>
    right
    have hs := (conflict_free_iff (liftFamily f) c).mp hcf
    rw [specialize_checked_eq_direct, specialize_lift_eq_deriveDirect] at hs
    have hv := (compose_success_iff ..).mp hs
    let L := deriveProductDirect f c
    have hexact : ExactFragment L := hf L hv
    have hphiCFalse : evalBExpr (phiC (analyzeFamilySym (liftFamily f))) c = false := by
      simpa [checkedPhiC, evalBExpr, hcf] using hfail
    have hnotComp : ¬ SemanticCompatible L := fun hsem => by
      have htrue := (exact_semantic f c hexact).mpr hsem
      rw [htrue] at hphiCFalse; cases hphiCFalse
    refine ⟨L, hv, ?_⟩
    by_cases hrep : SemanticRepCoverageOk L
    · by_cases hinit : SemanticInitAdequacyOk L
      · right
        have hnotAllAddr : ¬ ∀ req ∈ L.intents.addrReqs, SiteWideAddressable L req :=
          fun hall => hnotComp ⟨hexact.1, hrep, hinit, hall⟩
        -- Locate the failing `req ∈ L.intents.addrReqs` via `productAddrReqIncompat`
        have houtInc : analyzeProduct L = .incompatible := by
          rcases exactFragment_outcome_dichotomy L hexact with hc | hi
          · exact False.elim (hnotComp (compatible_sound L hexact.1 hc))
          · exact hi
        have hiFlag : L.intents.addrReqs.any (productAddrReqIncompat L) = true := by
          have bad (u i d : Bool) : combineOutcomes u i d = .incompatible → i = true := by
            cases u <;> cases i <;> cases d <;> decide
          have hi := bad _ _ _ houtInc
          simp only [Bool.or_eq_true, List.any_eq_true] at hi
          rcases hi with ((⟨r, hr, hrf⟩ | ⟨r, hr, hcf'⟩) | ⟨r, hr, haf⟩)
          · rw [(rep_pass_iff L hexact.1 r hr).mpr (hrep r hr)] at hrf; cases hrf
          · rw [(init_pass_iff L r).mpr (hinit r hr)] at hcf'; cases hcf'
          · exact List.any_eq_true.mpr ⟨r, hr, haf⟩
        obtain ⟨req, hreq, hreqInc⟩ := List.any_eq_true.mp hiFlag
        have hnotSw : ¬ SiteWideAddressable L req := addr_incompat_sound L hexact.1 req hreqInc
        have hreal := hexact.2.1 req hreq
        unfold productAddrReqIncompat at hreqInc
        simp only [Bool.or_eq_true, Bool.and_eq_true] at hreqInc
        rcases hreqInc with ⟨hreqSite, hnoSite⟩ | hmFail
        · left
          refine ⟨req, hreq, Or.inl ⟨hreqSite, ?_⟩⟩
          simp only [Bool.not_eq_true', List.any_eq_false] at hnoSite
          exact List.eq_nil_iff_forall_not_mem.mpr fun s hs => by simpa using hnoSite s hs
        · by_cases htw : req.mode = .everyTargetSomeSite
          · simp only [htw] at hmFail
            obtain ⟨_, X, hadm, hlen, u, hctx, tgt, htgt, htid, x, hx, hxcls, hnres⟩ :=
              productTwIncompat_counterexample L req hexact.1 hmFail
            exact Or.inr (Or.inr ⟨req, hreq, htw, hnotSw, X, hadm, hlen, u, hctx, tgt, htgt, htid,
              x, hx, hxcls, hnres⟩)
          have hexSiteInc : ∃ s ∈ prodActiveSitesForRef L req.refId, productSiteIncompat L s = true := by
            cases hm : req.mode with
            | everyActiveSite =>
              simp only [hm, List.any_eq_true] at hmFail
              exact hmFail
            | someActiveSiteAllTargets =>
              simp only [hm, Bool.and_eq_true, Bool.not_not, List.any_eq_true, List.all_eq_true] at hmFail
              obtain ⟨⟨s0, hs0, _⟩, hallInc⟩ := hmFail
              exact ⟨s0, hs0, hallInc s0 hs0⟩
            | everyTargetSomeSite =>
              exact False.elim (htw hm)
          obtain ⟨s, hs, hsInc⟩ := hexSiteInc
          by_cases hhasSc : ∃ sc ∈ L.integ.scopes, sc.siteId = s.id
          · obtain ⟨sc, hsc, hsid⟩ := hhasSc
            have hnotSiteAddr : ¬ SiteAddressed L s :=
              productSiteIncompat_refutes_siteAddressed L hexact.1 hs hsInc
            have hsFrag : ExactSiteFragment L s :=
              wellFormed_activeSite_in_exactFragment L hexact.1 hreal hs
                (fun sc hsc hsid => (hexact.2.2.1 sc hsc (scopeOnIntendedSite_of_site hreq hs hsid)).1)
            obtain ⟨X, hadm, hlen, hctx⟩ :=
              bounded_site_counterexample L s hsFrag hsc hsid hnotSiteAddr
            exact Or.inr (Or.inl ⟨req, hreq, hnotSw, s, hs, sc, hsc, hsid, X, hadm, hlen, hctx⟩)
          · left
            refine ⟨req, hreq, Or.inr ⟨s, hs, ?_⟩⟩
            intro sc hsc hsid
            exact hhasSc ⟨sc, hsc, hsid⟩
      · exact Or.inl (Or.inr hinit)
    · exact Or.inl (Or.inl hrep)

end HybridPLCore
