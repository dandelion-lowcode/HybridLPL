/-
  HybridPLCore.Addressability: Independent relational name-resolution semantics,
  quantifier discipline (SiteWide vs. TargetWise), and soundness of the structural design
  conditions over all finite admissible models.
-/
import HybridPLCore.DomainSemantics
import HybridPLCore.SymbolicCapabilities
import HybridPLCore.WellFormed

namespace HybridPLCore

/-- The active sites are exactly the sites of relationally reachable productions. -/
theorem mem_activeSite_iff (L : HybridLanguage) (rid : RefId) (s : RefSite) :
    s ∈ prodActiveSitesForRef L rid ↔
      ∃ p ∈ L.text.productions, Reachable L p.id ∧ s ∈ p.sites ∧ s.ref = rid := by
  simp only [prodActiveSitesForRef, prodReachableProds, List.mem_flatMap, List.mem_filter, beq_iff_eq]
  constructor
  · rintro ⟨p, ⟨hp, hr⟩, hs, hid⟩
    exact ⟨p, hp, (mem_prodReachable_iff L p hp).mp (of_decide_eq_true hr), hs, hid⟩
  · rintro ⟨p, hp, hr, hs, hid⟩
    exact ⟨p, ⟨hp, decide_eq_true ((mem_prodReachable_iff L p hp).mpr hr)⟩, hs, hid⟩

noncomputable def semanticSites (L : HybridLanguage) (rid : RefId) : List RefSite := by
  classical
  exact (L.text.productions.filter fun p => decide (Reachable L p.id)).flatMap
    (fun p => p.sites.filter fun s => s.ref == rid)

theorem semanticSites_eq (L : HybridLanguage) (rid : RefId) :
    semanticSites L rid = prodActiveSitesForRef L rid := by
  classical
  unfold semanticSites prodActiveSitesForRef prodReachableProds
  congr 1
  apply List.filter_congr
  intro p hp
  simp [(mem_prodReachable_iff L p hp).symm]

def SiteAddressed (L : HybridLanguage) (s : RefSite) : Prop :=
  ∃ sc ∈ L.integ.scopes, sc.siteId = s.id ∧
    ∀ X : DomainModel, Admissible L.abs X → ∀ u, IsRefContextFor L.abs X s.ref u →
      ∀ x ∈ X.objs, L.abs.conforms x.cls s.targetClass = true →
        ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x

/-- Set-valued (union) resolution across all declared scope bindings for site `s`. -/
def ResolvesViaAnyBinding (L : HybridLanguage) (s : RefSite) (t : TerminalKind)
    (u : SemObj) (sp : Spelling) (y : SemObj) : Prop :=
  ∃ sc ∈ L.integ.scopes, sc.siteId = s.id ∧
    ResolvesTo sc.scope sc.namingAttr t u sp y

def ResolvesUniquelyUnion (L : HybridLanguage) (s : RefSite)
    (X : DomainModel) (u : SemObj) (x : SemObj) : Prop :=
  ∃ t ∈ s.terminals, ∃ sp : Spelling,
    ResolvesViaAnyBinding L s t u sp x ∧
    (∀ y ∈ X.objs, L.abs.conforms y.cls s.targetClass = true → ResolvesViaAnyBinding L s t u sp y →
      y.oid = x.oid)

def SiteAddressedUnion (L : HybridLanguage) (s : RefSite) : Prop :=
  (∃ sc ∈ L.integ.scopes, sc.siteId = s.id) ∧
  ∀ X : DomainModel, Admissible L.abs X → ∀ u, IsRefContextFor L.abs X s.ref u →
    ∀ x ∈ X.objs, L.abs.conforms x.cls s.targetClass = true →
      ResolvesUniquelyUnion L s X u x

/-- Structural single-binding discipline per site (eliminating union-vs-choice ambiguity). -/
def AtMostOneSiteBinding (L : HybridLanguage) (s : RefSite) : Prop :=
  ∀ sc1 ∈ L.integ.scopes, ∀ sc2 ∈ L.integ.scopes,
    sc1.siteId = s.id → sc2.siteId = s.id → sc1 = sc2

/-- All bindings of site `s` agree on scope and naming attribute. -/
def SiteBindingsAgree (L : HybridLanguage) (s : RefSite) : Prop :=
  ∀ sc1 ∈ L.integ.scopes, ∀ sc2 ∈ L.integ.scopes, sc1.siteId = s.id → sc2.siteId = s.id →
    sc1.scope = sc2.scope ∧ sc1.namingAttr = sc2.namingAttr

/-- Well-formed languages have agreeing bindings at every site. -/
theorem wellFormed_bindingsAgree {L : HybridLanguage} (wf : WellFormed L) (s : RefSite) :
    SiteBindingsAgree L s := by
  intro sc1 h1 sc2 h2 e1 e2
  obtain ⟨hs, hn⟩ := (wf.2.2.2.2.2.1.2.2 sc2 h2).2 sc1 h1 (e1.trans e2.symm)
  exact ⟨hs, hn⟩

/-- When the bindings of a site agree, existential binding selection (`SiteAddressed`),
    resolution through the first binding, and combined set-valued union resolution
    (`SiteAddressedUnion`) coincide. -/
theorem siteAddressed_iff_union_of_agree (L : HybridLanguage) (s : RefSite)
    (hag : SiteBindingsAgree L s) :
    SiteAddressed L s ↔ SiteAddressedUnion L s := by
  constructor
  · rintro ⟨sc, hsc, heqid, hfor⟩
    refine ⟨⟨sc, hsc, heqid⟩, ?_⟩
    intro X hadm u hctx x hx hxcls
    obtain ⟨t, ht, sp, hres, hunq⟩ := hfor X hadm u hctx x hx hxcls
    refine ⟨t, ht, sp, ⟨sc, hsc, heqid, hres⟩, ?_⟩
    rintro y hy hycls ⟨sc', hsc', heqid', hres'⟩
    obtain ⟨hs1, hn1⟩ := hag sc' hsc' sc hsc heqid' heqid
    rw [hs1, hn1] at hres'
    exact hunq y hy hycls hres'
  · rintro ⟨⟨sc, hsc, heqid⟩, hfor⟩
    refine ⟨sc, hsc, heqid, ?_⟩
    intro X hadm u hctx x hx hxcls
    obtain ⟨t, ht, sp, ⟨sc', hsc', heqid', hres⟩, hunq⟩ := hfor X hadm u hctx x hx hxcls
    obtain ⟨hs1, hn1⟩ := hag sc' hsc' sc hsc heqid' heqid
    rw [hs1, hn1] at hres
    refine ⟨t, ht, sp, hres, ?_⟩
    intro y hy hycls hresy
    exact hunq y hy hycls ⟨sc, hsc, heqid, hresy⟩

/-- In well-formed languages, existential and union resolution coincide at every site. -/
theorem siteAddressed_iff_union (L : HybridLanguage) (wf : WellFormed L) (s : RefSite) :
    SiteAddressed L s ↔ SiteAddressedUnion L s :=
  siteAddressed_iff_union_of_agree L s (wellFormed_bindingsAgree wf s)

/-- Element-wise addressability of multi-valued references: when site `s` is addressed, every
    target stored by a referrer for the site's reference resolves uniquely at the site. -/
theorem siteAddressed_eachStoredTarget (L : HybridLanguage) (s : RefSite)
    (hs : SiteAddressed L s) (X : DomainModel) (hadm : Admissible L.abs X) (u : SemObj)
    (hctx : IsRefContextFor L.abs X s.ref u)
    (htyped : ∀ r ∈ L.abs.refs, r.id = s.ref → r.target = s.targetClass) :
    ∃ sc ∈ L.integ.scopes, sc.siteId = s.id ∧
      ∀ oid ∈ u.refs s.ref, ∃ x ∈ X.objs, x.oid = oid ∧
        ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x := by
  obtain ⟨sc, hsc, hid, hfor⟩ := hs
  obtain ⟨hu, r, hr, hrid, hnon, hown⟩ := hctx
  refine ⟨sc, hsc, hid, fun oid hoid => ?_⟩
  have hmem : oid ∈ u.refs r.id := hrid ▸ hoid
  obtain ⟨x, hx, hxoid, hxcls⟩ := (hadm.2.2.2.2.2.2.1 u hu r hr hown hnon).2 oid hmem
  rw [htyped r hr hrid] at hxcls
  exact ⟨x, hx, hxoid, hfor X hadm u ⟨hu, r, hr, hrid, hnon, hown⟩ x hx hxcls⟩

/-- Under `AtMostOneSiteBinding`, existential binding selection (`SiteAddressed`) and
    combined set-valued union resolution (`SiteAddressedUnion`) coincide. -/
theorem siteAddressed_iff_union_of_unique_binding (L : HybridLanguage) (s : RefSite)
    (huniq : AtMostOneSiteBinding L s) :
    SiteAddressed L s ↔ SiteAddressedUnion L s :=
  siteAddressed_iff_union_of_agree L s fun sc1 h1 sc2 h2 e1 e2 => by
    rw [huniq sc1 h1 sc2 h2 e1 e2]; exact ⟨rfl, rfl⟩

/-- Existential site quantifier OUTSIDE universal model/target quantification (SOME_ACTIVE_SITE_ALL_TARGETS). -/
def SiteWideAddressable (L : HybridLanguage) (areq : AddrReq) : Prop :=
  let sites := semanticSites L areq.refId
  (areq.requireSite = true → sites ≠ []) ∧
  match areq.mode with
  | .everyActiveSite => ∀ s ∈ sites, SiteAddressed L s
  | .someActiveSiteAllTargets => sites ≠ [] → ∃ s ∈ sites, SiteAddressed L s
  | .everyTargetSomeSite => sites ≠ [] →
    ∀ X : DomainModel, Admissible L.abs X → ∀ u, IsRefContextFor L.abs X areq.refId u →
      ∀ tgt ∈ L.abs.refs.filter (fun r => r.id == areq.refId),
        ∀ x ∈ X.objs, L.abs.conforms x.cls tgt.target = true →
          ∃ s ∈ sites, ∃ sc ∈ L.integ.scopes, sc.siteId = s.id ∧
            ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x

/-- Universal model/target quantification OUTSIDE existential site quantification (TargetWise). -/
def TargetWiseAddressable (L : HybridLanguage) (rid : RefId) (tgtCls : ClassId) : Prop :=
  ∀ X : DomainModel, Admissible L.abs X → ∀ u, IsRefContextFor L.abs X rid u →
    ∀ x ∈ X.objs, L.abs.conforms x.cls tgtCls = true →
      ∃ s ∈ semanticSites L rid, ∃ sc ∈ L.integ.scopes, sc.siteId = s.id ∧
        ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x

theorem siteWide_implies_targetWise (L : HybridLanguage) (rid : RefId) (tgtCls : ClassId)
    (_hsites : semanticSites L rid ≠ [])
    (hsw : ∃ s ∈ semanticSites L rid, s.targetClass = tgtCls ∧ SiteAddressed L s) :
    TargetWiseAddressable L rid tgtCls := by
  rcases hsw with ⟨s, hs, htc, sc, hsc, heqid, haddr⟩
  have hsref : s.ref = rid := by
    simp only [semanticSites_eq, prodActiveSitesForRef, List.mem_flatMap, List.mem_filter, beq_iff_eq] at hs
    rcases hs with ⟨_, _, _, href⟩
    exact href
  rw [hsref] at haddr
  intro X hadm u hctx x hx hxcls
  exact ⟨s, hs, sc, hsc, heqid, haddr X hadm u hctx x hx (htc ▸ hxcls)⟩

/-- Structural design-contract predicate for a single binding `sc` at site `s`. -/
def BindingDesignOk (L : HybridLanguage) (s : RefSite) (sc : ScopeBinding) : Prop :=
  sc.siteId = s.id ∧
  sc.scope = .global ∧
  ∃ na ∈ L.abs.attrs, na.id = sc.namingAttr ∧
    L.abs.inherits s.targetClass na.owner = true ∧
    isAttrForcedPresent L.abs na = true ∧
    na.isUnique = true ∧
    ∃ t ∈ s.terminals, domainLeq na.domain t = true

/-- Structural design-contract predicate for a single site `s`. -/
def SiteDesignOk (L : HybridLanguage) (s : RefSite) : Prop :=
  ∃ sc ∈ L.integ.scopes, BindingDesignOk L s sc

/-- Attribute `na` can name the targets of intention `areq`: some active site of `areq.refId` has
    a global binding naming by `na`, every instance of the site's target class has `na`, `na` is a
    key, and some terminal of the site covers the domain of `na` (the body of `BindingDesignOk`
    without forced presence). -/
def TwEligible (L : HybridLanguage) (areq : AddrReq) (na : AttrDecl) : Prop :=
  ∃ s ∈ prodActiveSitesForRef L areq.refId, ∃ sc ∈ L.integ.scopes,
    sc.siteId = s.id ∧ sc.scope = .global ∧ sc.namingAttr = na.id ∧
    L.abs.inherits s.targetClass na.owner = true ∧
    na.isUnique = true ∧
    ∃ t ∈ s.terminals, domainLeq na.domain t = true

instance (L : HybridLanguage) (areq : AddrReq) (na : AttrDecl) : Decidable (TwEligible L areq na) := by
  unfold TwEligible; infer_instance

/-- Every target of intention `areq` stores an eligible attribute: some eligible attribute is
    mandatory without default, or some presence invariant of a class inherited by the target class
    of an active site lists only eligible attributes. -/
def TwGuaranteed (L : HybridLanguage) (areq : AddrReq) : Prop :=
  (∃ na ∈ L.abs.attrs, na.required = true ∧ na.hasDefault = false ∧ TwEligible L areq na) ∨
  (∃ inv ∈ L.abs.disjAttrInvs,
    (∃ s ∈ prodActiveSitesForRef L areq.refId, L.abs.inherits s.targetClass inv.cls = true) ∧
    ∀ k ∈ inv.attrs, ∃ na ∈ L.abs.attrs, na.id = k ∧ TwEligible L areq na)

def AddrReqDesignOk (L : HybridLanguage) (areq : AddrReq) : Prop :=
  let sites := prodActiveSitesForRef L areq.refId
  (areq.requireSite = true → sites ≠ []) ∧
  match areq.mode with
  | .everyActiveSite => ∀ s ∈ sites, SiteDesignOk L s
  | .someActiveSiteAllTargets => sites ≠ [] → ∃ s ∈ sites, SiteDesignOk L s
  | .everyTargetSomeSite => sites ≠ [] → TwGuaranteed L areq

/-- An object of an admissible model that is an instance of `c` is an instance of every class
    that `c` inherits. -/
theorem conforms_of_inherits_obj {A : AbstractSyntax} {X : DomainModel} (hadm : Admissible A X)
    {x : SemObj} (hx : x ∈ X.objs) {c d : ClassId} (hinh : A.inherits c d = true)
    (hxc : A.conforms x.cls c = true) : A.conforms x.cls d = true := by
  obtain ⟨k, hk, hkid, _⟩ := hadm.1 x hx
  exact hkid ▸ A.conforms_of_inherits hinh hk (hkid ▸ hxc)

/-- Unique resolution through a global binding naming by a key whose domain some terminal of the
    site covers, for a target object storing the naming attribute. -/
theorem resolves_of_present (A : AbstractSyntax) (s : RefSite) (sc : ScopeBinding) {na : AttrDecl}
    (hna : na ∈ A.attrs) (hnaid : na.id = sc.namingAttr) (hglob : sc.scope = .global)
    (hnaown : A.inherits s.targetClass na.owner = true)
    (huniq : na.isUnique = true)
    {t : TerminalKind} (ht : t ∈ s.terminals) (hdleq : domainLeq na.domain t = true)
    {X : DomainModel} (hadm : Admissible A X) (u : SemObj) {x : SemObj} (hx : x ∈ X.objs)
    (hxcls : A.conforms x.cls s.targetClass = true) (hsome : (x.attrs na.id).isSome = true) :
    ResolvesUniquelyAtSite A s sc.scope sc.namingAttr X u x := by
  have hmodel := hadm
  obtain ⟨_, _, _, _, hattrs, _, _, hunqAttr, _⟩ := hadm
  have hown : ∀ y ∈ X.objs, A.conforms y.cls s.targetClass = true →
      A.conforms y.cls na.owner = true :=
    fun y hy hyc => conforms_of_inherits_obj hmodel hy hnaown hyc
  have hxna := hattrs x hx na hna (hown x hx hxcls)
  cases hval : x.attrs na.id with
  | none => simp [hval] at hsome
  | some w =>
    have hin : inLexDomain na.domain w = true := hxna.2 w hval
    obtain ⟨sp, hacc, hdecode⟩ := domainLeq_encodes_spelling _ _ _ hdleq hin
    refine ⟨t, ht, sp, ⟨hacc, w, hdecode, by simpa [hnaid] using hval,
      by simp [inScopeRel, hglob]⟩, ?_⟩
    rintro y hy hycls ⟨_, v, hv, hyattr, _⟩
    have := Option.some.inj (hv.symm.trans hdecode)
    subst v
    exact hunqAttr na hna huniq y hy x hx (hown y hy hycls)
      (hown x hx hxcls) w (by simpa [hnaid] using hyattr) hval

/-- Soundness of `TwGuaranteed`: when the active sites of `areq.refId` target the referenced
    class, every intended target of every admissible model resolves uniquely at some active site. -/
theorem twGuaranteed_sound (L : HybridLanguage) (areq : AddrReq)
    (htgt : ∀ r ∈ L.abs.refs, r.id = areq.refId →
      ∀ s ∈ prodActiveSitesForRef L areq.refId, s.targetClass = r.target)
    (hg : TwGuaranteed L areq) :
    ∀ X : DomainModel, Admissible L.abs X → ∀ u, IsRefContextFor L.abs X areq.refId u →
      ∀ tgt ∈ L.abs.refs.filter (fun r => r.id == areq.refId),
        ∀ x ∈ X.objs, L.abs.conforms x.cls tgt.target = true →
          ∃ s ∈ prodActiveSitesForRef L areq.refId, ∃ sc ∈ L.integ.scopes, sc.siteId = s.id ∧
            ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x := by
  intro X hadm u _hctx tgt htg x hx hxcls
  simp only [List.mem_filter, beq_iff_eq] at htg
  have hxs : ∀ s ∈ prodActiveSitesForRef L areq.refId, L.abs.conforms x.cls s.targetClass = true :=
    fun s hs => by rw [htgt tgt htg.1 htg.2 s hs]; exact hxcls
  have hres : ∀ na ∈ L.abs.attrs, TwEligible L areq na → (x.attrs na.id).isSome = true →
      ∃ s ∈ prodActiveSitesForRef L areq.refId, ∃ sc ∈ L.integ.scopes, sc.siteId = s.id ∧
        ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x := by
    rintro na hna ⟨s, hs, sc, hsc, hsid, hglob, hnaid, hinh, huniq, t, ht, hdleq⟩ hsome
    exact ⟨s, hs, sc, hsc, hsid, resolves_of_present L.abs s sc hna hnaid.symm hglob hinh huniq
      ht hdleq hadm u hx (hxs s hs) hsome⟩
  rcases hg with ⟨na, hna, hreq, hndef, helig⟩ | ⟨inv, hinv, ⟨s, hs, hinh⟩, hall⟩
  · apply hres na hna helig
    obtain ⟨s, hs, _, _, _, _, _, hinh, _⟩ := helig
    exact (hadm.2.2.2.2.1 x hx na hna
      (conforms_of_inherits_obj hadm hx hinh (hxs s hs))).1 hreq hndef
  · obtain ⟨k, hk, hksome⟩ := hadm.2.2.2.2.2.1 inv hinv x hx
      (conforms_of_inherits_obj hadm hx hinh (hxs s hs))
    obtain ⟨na, hna, hnaid, helig⟩ := hall k hk
    exact hres na hna helig (hnaid ▸ hksome)

theorem bindingDesignOk_implies_resolves (L : HybridLanguage) (s : RefSite) (sc : ScopeBinding)
    (hok : BindingDesignOk L s sc) :
    ∀ X : DomainModel, Admissible L.abs X → ∀ u, IsRefContextFor L.abs X s.ref u →
      ∀ x ∈ X.objs, L.abs.conforms x.cls s.targetClass = true →
        ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x := by
  rcases hok with ⟨_heqid, hglob, na, hna, hnaid, hnaown, hforced, huniq, t, ht, hdleq⟩
  intro X hadm u _hctx x hx hxcls
  exact resolves_of_present L.abs s sc hna hnaid hglob hnaown huniq ht hdleq hadm u hx hxcls
    (forcedPresent_implies_isSome hadm hna hforced hx (conforms_of_inherits_obj hadm hx hnaown hxcls))

theorem siteDesignOk_implies_siteAddressed (L : HybridLanguage) (s : RefSite)
    (hok : SiteDesignOk L s) : SiteAddressed L s := by
  rcases hok with ⟨sc, hsc, hbok⟩
  exact ⟨sc, hsc, hbok.1, bindingDesignOk_implies_resolves L s sc hbok⟩

/--
  Semantic soundness of addressability (the sufficiency direction of the paper's Lemma 1,
  lifted to addressability intentions; it needs no realizability assumption):
  If AddrReqDesignOk holds for L (and active sites for `areq.refId` target the
  referenced class), then SiteWideAddressable holds for EVERY unbounded finite
  admissible model X and EVERY intended target x in X.
-/
theorem derivedGoodAddr_sound (L : HybridLanguage) (areq : AddrReq)
    (htgt : ∀ r ∈ L.abs.refs, r.id = areq.refId → ∀ s ∈ prodActiveSitesForRef L areq.refId, s.targetClass = r.target)
    (h : AddrReqDesignOk L areq) : SiteWideAddressable L areq := by
  unfold SiteWideAddressable
  rw [semanticSites_eq]
  rcases h with ⟨hreq, hmode⟩
  refine ⟨hreq, ?_⟩
  cases hm : areq.mode with
  | everyActiveSite =>
    simp only [hm] at hmode ⊢
    intro s hs
    exact siteDesignOk_implies_siteAddressed L s (hmode s hs)
  | someActiveSiteAllTargets =>
    simp only [hm] at hmode ⊢
    intro hne
    rcases hmode hne with ⟨s, hs, hok⟩
    exact ⟨s, hs, siteDesignOk_implies_siteAddressed L s hok⟩
  | everyTargetSomeSite =>
    simp only [hm] at hmode ⊢
    intro hne
    exact twGuaranteed_sound L areq htgt (hmode hne)

end HybridPLCore
