/-
  HybridPLCore.CounterexampleBounds: Constructive completeness of reference-site
  addressability over `RealizableSchema`, explicit lexical/omission/collision
  counterexample witnesses, small-model counterexample size bound
  `X.objs.length ≤ modelBound L.abs`, and exact intention-level
  addressability for `everyActiveSite`, `someActiveSiteAllTargets`, and `everyTargetSomeSite`
  (a single bounded model refuting every active site for target-wise intentions).
-/
import HybridPLCore.Addressability
import HybridPLCore.NestedModels
import HybridPLCore.WellFormed

namespace HybridPLCore

/-! ## 1. Resolution Refutation Primitives and a Fixed Star-Schema Witness -/

theorem collision_precludes_resolution (A : AbstractSyntax) (s : RefSite) (key : AttrId)
    (X : DomainModel) (u x y : SemObj) (hy : y ∈ X.objs) (hc : A.conforms y.cls s.targetClass = true)
    (hne : y.oid ≠ x.oid) (he : y.attrs key = x.attrs key) :
    ¬ ResolvesUniquelyAtSite A s .global key X u x := by
  rintro ⟨t, _, sp, ⟨ha, v, hd, hx, _⟩, hu⟩
  exact hne (hu y hy hc ⟨ha, v, hd, he.trans hx, rfl⟩)

theorem none_attr_precludes_resolution (A : AbstractSyntax) (s : RefSite) (sc : ScopeKind) (key : AttrId)
    (X : DomainModel) (u x : SemObj) (hnone : x.attrs key = Option.none) :
    ¬ ResolvesUniquelyAtSite A s sc key X u x := by
  rintro ⟨t, _, sp, ⟨_, v, _, hx, _⟩, _⟩
  rw [hnone] at hx; cases hx

/-- Fixed star schema: a container `R` holding `T` objects through `children`, and a reference
    `r` from `R` to `T` named by the non-key attribute `T.name`. `star_has_bounded_collision`
    refutes resolution with three objects; the general bounded witnesses follow below. -/
def starSchema (d : LexDomain) (required hasDefault : Bool) : AbstractSyntax :=
  ⟨[⟨"R", false, []⟩, ⟨"T", false, []⟩], [⟨"name", "T", d, required, hasDefault, false⟩],
    [⟨"children", "R", "T", true, false, false⟩, ⟨"r", "R", "T", false, false, true⟩], []⟩

private def starRootObj : SemObj := ⟨0, "R", Option.none, fun _ => Option.none, fun _ => []⟩
private def starChild (id : Nat) (v : SemVal) : SemObj :=
  ⟨id, "T", some (0, "children"), fun k => if k = "name" then some v else Option.none, fun _ => []⟩
private def starCollisionModel (d : LexDomain) : DomainModel :=
  ⟨[starRootObj, starChild 1 (sampleValForDomain d 0), starChild 2 (sampleValForDomain d 0)]⟩

private theorem starCollision_admissible (d : LexDomain) (rq df : Bool) :
    Admissible (starSchema d rq df) (starCollisionModel d) := by
  simp [Admissible, starCollisionModel, starSchema, starRootObj, starChild,
    sampleValForDomain_inLexDomain, ClosedObjectGraph, AbstractSyntax.conforms, RefMultiplicityOk]
  exact ⟨id, by decide, by decide⟩

theorem star_has_bounded_collision (A : AbstractSyntax) (d : LexDomain) (rq df : Bool)
    (fragment : A = starSchema d rq df) (ts : List TerminalKind) :
    ∃ X : DomainModel, Admissible A X ∧ X.objs.length = 3 ∧
      (X.objs.filter (fun o => o.cls == "T")).length = 2 ∧
      ∃ u, IsRefContextFor A X "r" u ∧ ∃ x ∈ X.objs, x.cls = "T" ∧
        ¬ ResolvesUniquelyAtSite A ⟨"s", "r", "T", ts⟩ .global "name" X u x := by
  subst A
  refine ⟨starCollisionModel d, starCollision_admissible d rq df, rfl, rfl, starRootObj, ?_,
    starChild 1 (sampleValForDomain d 0), by simp [starCollisionModel], rfl, ?_⟩
  · exact ⟨by simp [starCollisionModel], ⟨"r", "R", "T", false, false, true⟩,
      by simp [starSchema], rfl, rfl, AbstractSyntax.conforms_self _ _⟩
  · exact collision_precludes_resolution _ _ _ _ _ _ (starChild 2 (sampleValForDomain d 0))
      (by simp [starCollisionModel]) (AbstractSyntax.conforms_self _ _) (by change (2 : Nat) ≠ 1; decide) rfl

/-! ## 2. Constructive Lexical, Omission, Undeclared-Attribute, and Collision Witnesses -/

/-- Constructive Lexical Counterexample:
    When no terminal at `s` covers `na.domain`, assigning `hardWitnessVal na.domain` to the
    representative target object of a canonical tree model yields an admissible model of size at
    most `modelBound A` refuting `ResolvesUniquelyAtSite`. -/
theorem lexical_mismatch_counterexample (A : AbstractSyntax) (hreal : RealizableSchema A)
    (s : RefSite) {r : RefDecl} (hr : r ∈ A.refs) (hrid : r.id = s.ref)
    (hrtgt : r.target = s.targetClass) (hnon : r.isContainment = false)
    {na : AttrDecl} (hna : na ∈ A.attrs) (hnaOwn : na.owner = s.targetClass)
    (hfail : ∀ t ∈ s.terminals, domainLeq na.domain t = false) :
    ∃ X : DomainModel,
      Admissible A X ∧
      X.objs.length ≤ modelBound A ∧
      ∃ u, IsRefContextFor A X s.ref u ∧
        ∃ x ∈ X.objs, x.cls = s.targetClass ∧
          ¬ ResolvesUniquelyAtSite A s .global na.id X u x := by
  obtain ⟨P, hP, hlen⟩ := canonical_posSet A hreal
  let patch := FlatPatch.setVal (repOid P s.targetClass) na.id (hardWitnessVal na.domain)
  have hadm := hardWitness_model_admissible A hreal hP (repOid P s.targetClass) hna
  obtain ⟨⟨u, hu⟩, x, hxMem, hxOid, hxCls⟩ := treeModel_ref_context A hreal hP patch hr hnon
  rw [hrid] at hu
  rw [hrtgt] at hxOid hxCls
  refine ⟨treeModel A patch P, hadm, by rw [treeModel_length]; exact hlen, u, hu, x, hxMem, hxCls, ?_⟩
  rintro ⟨t, ht, sp, ⟨hacc, v, hdec, hxval, _⟩, _⟩
  have hxHard : x.attrs na.id = some (hardWitnessVal na.domain) := by
    rw [treeModel_attrs hxMem, hxCls, hxOid,
      attrsFor_of_attr A patch hreal.attrs_ids_nodup hna hnaOwn]
    simp [patch, patchAttrVal]
  have hvEq : v = hardWitnessVal na.domain := Option.some.inj (hxval.symm.trans hxHard)
  subst v
  exact hardWitnessVal_defeats_noncovering na.domain s.terminals hfail t ht sp hacc hdec

/-- Constructive Omission Counterexample:
    When `isAttrForcedPresent A na = false`, omitting `na` yields an admissible model of size at
    most `modelBound A` satisfying all presence invariants while refuting resolution. -/
theorem unforced_naming_counterexample (A : AbstractSyntax) (hreal : RealizableSchema A)
    (s : RefSite) {r : RefDecl} (hr : r ∈ A.refs) (hrid : r.id = s.ref)
    (hnon : r.isContainment = false)
    {na : AttrDecl} (hna : na ∈ A.attrs) (hnaOwn : na.owner = s.targetClass)
    (hunf : isAttrForcedPresent A na = false) :
    ∃ X : DomainModel,
      Admissible A X ∧
      X.objs.length ≤ modelBound A ∧
      ∃ u, IsRefContextFor A X s.ref u ∧
        ∃ x ∈ X.objs, x.cls = s.targetClass ∧
          ¬ ResolvesUniquelyAtSite A s .global na.id X u x := by
  obtain ⟨X, hadm, hlen, hctxAll, x, hxMem, hxCls, hxNone⟩ :=
    unforced_attr_omission_model A hreal hna hunf
  obtain ⟨u, hu⟩ := hctxAll r hr hnon
  rw [hrid] at hu
  exact ⟨X, hadm, hlen, u, hu, x, hxMem, hxCls.trans hnaOwn,
    none_attr_precludes_resolution A s .global na.id X u x hxNone⟩

/-- Constructive Ambiguity/Collision Counterexample:
    When `na` is not a key (`na.isUnique = false`), an admissible collision model of size at most `modelBound A` with two distinct target objects
    refutes unique resolution. -/
theorem nonUnique_naming_counterexample (A : AbstractSyntax) (hreal : RealizableSchema A)
    (s : RefSite) {r : RefDecl} (hr : r ∈ A.refs) (hrid : r.id = s.ref)
    (hnon : r.isContainment = false)
    {na : AttrDecl} (hna : na ∈ A.attrs) (hnaOwn : na.owner = s.targetClass)
    (hnotUniq : na.isUnique = false) :
    ∃ X : DomainModel,
      Admissible A X ∧
      X.objs.length ≤ modelBound A ∧
      ∃ u, IsRefContextFor A X s.ref u ∧
        ∃ x ∈ X.objs, ∃ y ∈ X.objs,
          x.cls = s.targetClass ∧ y.cls = s.targetClass ∧ y.oid ≠ x.oid ∧
          ¬ ResolvesUniquelyAtSite A s .global na.id X u x := by
  obtain ⟨X, hadm, hlen, hctxAll, x, hxMem, y, hyMem, hxCls, hyCls, hoidNe, _, hvalEq⟩ :=
    nonUnique_collision_model A hreal hna hnotUniq
  obtain ⟨u, hu⟩ := hctxAll r hr hnon
  rw [hrid] at hu
  have hxTgt : x.cls = s.targetClass := hxCls.trans hnaOwn
  have hyTgt : y.cls = s.targetClass := hyCls.trans hnaOwn
  exact ⟨X, hadm, hlen, u, hu, x, hxMem, y, hyMem, hxTgt, hyTgt, hoidNe,
    collision_precludes_resolution A s na.id X u x y hyMem (A.conforms_of_eq hyTgt) hoidNe hvalEq⟩

/-- Constructive Undeclared/Wrong-Owner Naming Counterexample:
    If `key` is not declared on `s.targetClass`, the canonical model has `x.attrs key = none`. -/
theorem undeclared_naming_counterexample (A : AbstractSyntax) (hreal : RealizableSchema A)
    (s : RefSite) {r : RefDecl} (hr : r ∈ A.refs) (hrid : r.id = s.ref)
    (hrtgt : r.target = s.targetClass) (hnon : r.isContainment = false)
    (key : AttrId) (hnoAttr : ∀ na ∈ A.attrs, na.id = key → na.owner ≠ s.targetClass) :
    ∃ X : DomainModel,
      Admissible A X ∧
      X.objs.length ≤ modelBound A ∧
      ∃ u, IsRefContextFor A X s.ref u ∧
        ∃ x ∈ X.objs, x.cls = s.targetClass ∧
          ¬ ResolvesUniquelyAtSite A s .global key X u x := by
  obtain ⟨P, hP, hlen⟩ := canonical_posSet A hreal
  have hadm := treeModel_admissible A hreal P hP .none (patchOk_none A hreal P)
  obtain ⟨⟨u, hu⟩, x, hxMem, _, hxCls⟩ := treeModel_ref_context A hreal hP .none hr hnon
  rw [hrid] at hu
  rw [hrtgt] at hxCls
  refine ⟨treeModel A .none P, hadm, by rw [treeModel_length]; exact hlen, u, hu, x, hxMem, hxCls, ?_⟩
  apply none_attr_precludes_resolution
  cases hv : x.attrs key with
  | none => rfl
  | some v =>
    obtain ⟨_, _, _, _, _, _, _, _, _, _, _, hclosedAttrs, _⟩ := hadm
    obtain ⟨na, hna, hnaid, hnaown⟩ := hclosedAttrs x hxMem key v hv
    have hnaown' := (A.conforms_iff_eq hreal.no_inheritance).mp hnaown
    exact False.elim (hnoAttr na hna hnaid (hnaown'.symm.trans hxCls))

/-! ## 3. Unified Bounded Counterexample & Exact Semantic Site Addressability -/

/-- Unified constructive completeness lemma for a single global scope binding `sc`:
    whenever `BindingDesignOk L s sc` fails on a `RealizableSchema`, there exists an
    admissible domain model of total size `≤ modelBound L.abs` refuting
    `ResolvesUniquelyAtSite`. -/
theorem not_bindingDesignOk_counterexample (L : HybridLanguage) (s : RefSite) (sc : ScopeBinding)
    (hreal : RealizableSchema L.abs)
    {r : RefDecl} (hr : r ∈ L.abs.refs) (hrid : r.id = s.ref)
    (hrtgt : r.target = s.targetClass) (hnon : r.isContainment = false)
    (hsid : sc.siteId = s.id) (hglob : sc.scope = .global)
    (hnotOk : ¬ BindingDesignOk L s sc) :
    ∃ X : DomainModel,
      Admissible L.abs X ∧
      X.objs.length ≤ modelBound L.abs ∧
      ∃ u, IsRefContextFor L.abs X s.ref u ∧
        ∃ x ∈ X.objs, x.cls = s.targetClass ∧
          ¬ ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x := by
  rw [hglob]
  by_cases hnaEx : ∃ na ∈ L.abs.attrs, na.id = sc.namingAttr ∧ na.owner = s.targetClass
  · obtain ⟨na, hna, hnaid, hnaown⟩ := hnaEx
    rw [← hnaid]
    cases hforced : isAttrForcedPresent L.abs na with
    | false =>
      obtain ⟨X, hadm, hlen, hrest⟩ :=
        unforced_naming_counterexample L.abs hreal s hr hrid hnon hna hnaown hforced
      exact ⟨X, hadm, by omega, hrest⟩
    | true =>
      by_cases huniq : na.isUnique = true
      · by_cases hcov : ∃ t ∈ s.terminals, domainLeq na.domain t = true
        · exfalso
          have hTdecl : ∃ k ∈ L.abs.classes, k.id = s.targetClass := by
            obtain ⟨_, k, hk, hkid⟩ := hreal.ref_endpoints_class r hr
            exact ⟨k, hk, hkid.trans hrtgt⟩
          exact hnotOk ⟨hsid, hglob, na, hna, hnaid,
            (L.abs.inherits_iff_eq hreal.no_inheritance hTdecl).mpr hnaown.symm, hforced, huniq, hcov⟩
        · have hfail : ∀ t ∈ s.terminals, domainLeq na.domain t = false := by
            intro t ht
            cases hd : domainLeq na.domain t with
            | false => rfl
            | true => exact False.elim (hcov ⟨t, ht, hd⟩)
          exact lexical_mismatch_counterexample L.abs hreal s hr hrid hrtgt hnon hna hnaown hfail
      · have hnotU : na.isUnique = false := by
          cases hu : na.isUnique
          · rfl
          · exact False.elim (huniq hu)
        obtain ⟨X, hadm, hlen, u, hu, x, hxMem, _, _, hxCls, _, _, hnotRes⟩ :=
          nonUnique_naming_counterexample L.abs hreal s hr hrid hnon hna hnaown hnotU
        exact ⟨X, hadm, hlen, u, hu, x, hxMem, hxCls, hnotRes⟩
  · have hnoAttr : ∀ na ∈ L.abs.attrs, na.id = sc.namingAttr → na.owner ≠ s.targetClass := by
      intro na hna hid hown
      exact hnaEx ⟨na, hna, hid, hown⟩
    obtain ⟨X, hadm, hlen, hrest⟩ :=
      undeclared_naming_counterexample L.abs hreal s hr hrid hrtgt hnon sc.namingAttr hnoAttr
    exact ⟨X, hadm, by omega, hrest⟩

/-- Independently recognizable structural fragment for exact single-site addressability. -/
def ExactSiteFragment (L : HybridLanguage) (s : RefSite) : Prop :=
  RealizableSchema L.abs ∧
  (∃ r ∈ L.abs.refs, r.id = s.ref ∧ r.target = s.targetClass ∧ r.isContainment = false) ∧
  (∀ sc ∈ L.integ.scopes, sc.siteId = s.id → sc.scope = .global)

/-- Single-binding specialization of `ExactSiteFragment` (where `SiteAddressed` and
    `SiteAddressedUnion` also coincide). -/
def SingleBindingExactSiteFragment (L : HybridLanguage) (s : RefSite) : Prop :=
  ExactSiteFragment L s ∧ AtMostOneSiteBinding L s

/--
  Lemma 1 (Exact Addressability), site level:
  Within `ExactSiteFragment`, the structural `SiteDesignOk L s` (some binding meets the
  declaration, presence, key-uniqueness, and lexical-coverage conditions of `BindingDesignOk`)
  is BOTH necessary and sufficient for semantic `SiteAddressed L s` across all finite admissible
  models of unbounded size.
-/
theorem exact_site_addressability (L : HybridLanguage) (s : RefSite)
    (hfrag : ExactSiteFragment L s) :
    SiteDesignOk L s ↔ SiteAddressed L s := by
  constructor
  · exact siteDesignOk_implies_siteAddressed L s
  · rintro ⟨sc, hsc, hsid, hfor⟩
    obtain ⟨hreal, ⟨r, hr, hrid, hrtgt, hnon⟩, hallGlob⟩ := hfrag
    have hglob : sc.scope = .global := hallGlob sc hsc hsid
    by_cases hbok : BindingDesignOk L s sc
    · exact ⟨sc, hsc, hbok⟩
    · obtain ⟨X, hadm, _, u, hctx, x, hx, hxcls, hnotRes⟩ :=
        not_bindingDesignOk_counterexample L s sc hreal hr hrid hrtgt hnon hsid hglob hbok
      exact False.elim (hnotRes (hfor X hadm u hctx x hx (L.abs.conforms_of_eq hxcls)))

/-- Corollary under `SingleBindingExactSiteFragment`: `SiteDesignOk L s` characterizes
    BOTH `SiteAddressed L s` and combined set-valued `SiteAddressedUnion L s`. -/
theorem exact_site_addressability_union (L : HybridLanguage) (s : RefSite)
    (hfrag : SingleBindingExactSiteFragment L s) :
    SiteDesignOk L s ↔ SiteAddressedUnion L s :=
  (exact_site_addressability L s hfrag.1).trans
    (siteAddressed_iff_union_of_unique_binding L s hfrag.2)

/--
  Lemma 1 (Exact Addressability), bounded counterexamples:
  Whenever semantic `SiteAddressed L s` fails for a site `s` in `ExactSiteFragment`
  that possesses a scope binding `sc ∈ L.integ.scopes` (`sc.siteId = s.id`), there exists
  a finite admissible violating model `X` of total object count at most
  `modelBound L.abs = (|classes| + 1) · maxComp L.abs` (the paper's β(A) = (n+1)k; a canonical
  forest: one top-level object per class and at most one extra top-level target instance, each
  with its mandatory completion).
-/
theorem bounded_site_counterexample (L : HybridLanguage) (s : RefSite)
    (hfrag : ExactSiteFragment L s)
    {sc : ScopeBinding} (hsc : sc ∈ L.integ.scopes) (hsid : sc.siteId = s.id)
    (hnotAddr : ¬ SiteAddressed L s) :
    ∃ X : DomainModel,
      Admissible L.abs X ∧
      X.objs.length ≤ modelBound L.abs ∧
      ∃ u, IsRefContextFor L.abs X s.ref u ∧
        ∃ x ∈ X.objs, x.cls = s.targetClass ∧
          ¬ ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x := by
  obtain ⟨hreal, ⟨r, hr, hrid, hrtgt, hnon⟩, hallGlob⟩ := hfrag
  have hglob : sc.scope = .global := hallGlob sc hsc hsid
  have hnotBok : ¬ BindingDesignOk L s sc := fun hbok =>
    hnotAddr (siteDesignOk_implies_siteAddressed L s ⟨sc, hsc, hbok⟩)
  exact not_bindingDesignOk_counterexample L s sc hreal hr hrid hrtgt hnon hsid hglob hnotBok

/-! ## 4. Intention-Level Exactness for `everyActiveSite` and `someActiveSiteAllTargets` -/

theorem wellFormed_activeSite_in_exactFragment (L : HybridLanguage)
    (wf : WellFormed L) (hreal : RealizableSchema L.abs)
    {rid : RefId} {s : RefSite} (hs : s ∈ prodActiveSitesForRef L rid)
    (hglob : ∀ sc ∈ L.integ.scopes, sc.siteId = s.id → sc.scope = .global) :
    ExactSiteFragment L s := by
  obtain ⟨p, hp, _, hsp, _⟩ := (mem_activeSite_iff L rid s).mp hs
  have hts : TypedSite L p s := (wf.2.2.2.2.2.1.1 p hp).2.2.2 s hsp
  obtain ⟨r, hr, hrid⟩ := hts.1
  obtain ⟨_, hrtgt, hnon⟩ := hts.2 r hr hrid
  exact ⟨hreal, ⟨r, hr, hrid, hrtgt, hnon⟩, hglob⟩

/-- A failed existential site intention has a separate bounded explanation for
    every candidate site and every binding of that site. Models may depend on both. -/
theorem alternative_sites_bounded_counterexamples (L : HybridLanguage) (req : AddrReq)
    (wf : WellFormed L) (hreal : RealizableSchema L.abs)
    (hglob : ∀ sc ∈ L.integ.scopes, sc.scope = .global)
    (hmode : req.mode = .someActiveSiteAllTargets)
    (hne : prodActiveSitesForRef L req.refId ≠ [])
    (hfail : ¬ SiteWideAddressable L req) :
    ∀ s ∈ prodActiveSitesForRef L req.refId,
      (∀ sc ∈ L.integ.scopes, sc.siteId ≠ s.id) ∨
      (∀ sc ∈ L.integ.scopes, sc.siteId = s.id →
        ∃ X : DomainModel, Admissible L.abs X ∧
          X.objs.length ≤ modelBound L.abs ∧
          ∃ u, IsRefContextFor L.abs X s.ref u ∧
            ∃ x ∈ X.objs, x.cls = s.targetClass ∧
              ¬ ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x) := by
  classical
  intro s hs
  have hnot : ¬ SiteAddressed L s := by
    intro haddr
    apply hfail
    unfold SiteWideAddressable
    rw [semanticSites_eq, hmode]
    exact ⟨fun _ => hne, fun _ => ⟨s, hs, haddr⟩⟩
  by_cases missing : ∀ sc ∈ L.integ.scopes, sc.siteId ≠ s.id
  · exact Or.inl missing
  · exact Or.inr fun sc hsc hid => bounded_site_counterexample L s
      (wellFormed_activeSite_in_exactFragment L wf hreal hs (fun sc hsc _ => hglob sc hsc)) hsc hid hnot

/-! ## 5. Intention-Level Exactness for `everyTargetSomeSite` -/

theorem inherits_self (A : AbstractSyntax) (c : ClassId) : A.inherits c c = true := by
  simp [AbstractSyntax.inherits, List.all_eq_true]

/-- In a well-formed language, every active site of `rid` targets the target class of every
    declared reference with identifier `rid`. -/
theorem wellFormed_activeSite_target (L : HybridLanguage) (wf : WellFormed L) {rid : RefId}
    {s : RefSite} (hs : s ∈ prodActiveSitesForRef L rid) :
    ∀ r ∈ L.abs.refs, r.id = rid → s.targetClass = r.target ∧ r.isContainment = false := by
  intro r hr hid
  obtain ⟨p, hp, _, hsp, href⟩ := (mem_activeSite_iff L rid s).mp hs
  obtain ⟨_, htgt, hnon⟩ := ((wf.2.2.2.2.2.1.1 p hp).2.2.2 s hsp).2 r hr (hid.trans href.symm)
  exact ⟨htgt.symm, hnon⟩

/-- Attribute assignment of the target-wise counterexample. The object `xo` of class `T` stores
    exactly its attributes that are not eligible (`elig`), with the hard witness value for keys
    and a shared sample value otherwise. Every other object stores every attribute: keys with
    distinct sample values, other attributes with the shared value. -/
def twAssign (elig : AttrDecl → Bool) (T : ClassId) (xo : Nat)
    (oid : Nat) (a : AttrDecl) : Option SemVal :=
  if (oid == xo && a.owner == T) = true then
    if elig a = true then Option.none
    else some (if a.isUnique = true then hardWitnessVal a.domain
      else sampleValForDomain a.domain 0)
  else some (if a.isUnique = true then sampleValForDomain a.domain (oid + 1)
    else sampleValForDomain a.domain 0)

theorem twAssign_inLexDomain {elig : AttrDecl → Bool} {T : ClassId} {xo oid : Nat}
    {a : AttrDecl} {v : SemVal} (h : twAssign elig T xo oid a = some v) :
    inLexDomain a.domain v = true := by
  unfold twAssign at h
  split at h
  · split at h
    · cases h
    · rw [← Option.some.inj h]
      split
      · exact hardWitnessVal_inLexDomain _
      · exact sampleValForDomain_inLexDomain _ _
  · rw [← Option.some.inj h]
    split <;> exact sampleValForDomain_inLexDomain _ _

theorem twAssign_key {elig : AttrDecl → Bool} {T : ClassId} {xo oid : Nat}
    {a : AttrDecl} {v : SemVal} (hu : a.isUnique = true)
    (h : twAssign elig T xo oid a = some v) :
    (oid = xo ∧ v = hardWitnessVal a.domain) ∨ v = sampleValForDomain a.domain (oid + 1) := by
  unfold twAssign at h
  by_cases hc : (oid == xo && a.owner == T) = true
  · by_cases he : elig a = true
    · simp [hc, he] at h
    · simp only [hc, he, hu, ↓reduceIte, Bool.false_eq_true, Option.some.injEq] at h
      simp only [Bool.and_eq_true, beq_iff_eq] at hc
      exact Or.inl ⟨hc.1, h.symm⟩
  · simp only [hc, hu, ↓reduceIte, Bool.false_eq_true, Option.some.injEq] at h
    exact Or.inr h.symm

theorem twAssign_other {elig : AttrDecl → Bool} {T : ClassId} {xo oid : Nat}
    (a : AttrDecl) (hne : oid ≠ xo) :
    twAssign elig T xo oid a = some (if a.isUnique = true then
      sampleValForDomain a.domain (oid + 1) else sampleValForDomain a.domain 0) := by
  have hc : (oid == xo && a.owner == T) = false := by simp [hne]
  simp only [twAssign, hc, Bool.false_eq_true, ↓reduceIte]

/--
  Constructive Target-Wise Counterexample:
  For a well-formed language over a `RealizableSchema` whose bindings on the active sites of
  `areq.refId` are global, if the active sites are nonempty and `TwGuaranteed L areq` fails, then
  some admissible model of size `≤ modelBound L.abs` has a reference context
  `u` and an intended target `x` that resolves uniquely at NO active site through ANY binding.
-/
theorem targetWise_counterexample (L : HybridLanguage) (areq : AddrReq) (wf : WellFormed L)
    (hreal : RealizableSchema L.abs)
    (hglob : ∀ s ∈ prodActiveSitesForRef L areq.refId, ∀ sc ∈ L.integ.scopes,
      sc.siteId = s.id → sc.scope = .global)
    (hne : prodActiveSitesForRef L areq.refId ≠ [])
    (hnot : ¬ TwGuaranteed L areq) :
    ∃ X : DomainModel, Admissible L.abs X ∧
      X.objs.length ≤ modelBound L.abs ∧
      ∃ u, IsRefContextFor L.abs X areq.refId u ∧
        ∃ tgt ∈ L.abs.refs, tgt.id = areq.refId ∧
          ∃ x ∈ X.objs, x.cls = tgt.target ∧
            ∀ s ∈ prodActiveSitesForRef L areq.refId, ∀ sc ∈ L.integ.scopes, sc.siteId = s.id →
              ¬ ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x := by
  obtain ⟨s0, hs0⟩ := List.exists_mem_of_ne_nil _ hne
  obtain ⟨p0, hp0, _, hsp0, href0⟩ := (mem_activeSite_iff L areq.refId s0).mp hs0
  obtain ⟨r, hr, hrid0⟩ := ((wf.2.2.2.2.2.1.1 p0 hp0).2.2.2 s0 hsp0).1
  have hrid : r.id = areq.refId := hrid0.trans href0
  have hnon : r.isContainment = false := (wellFormed_activeSite_target L wf hs0 r hr hrid).2
  obtain ⟨_, ⟨c, hc, hcid⟩⟩ := hreal.ref_endpoints_class r hr
  have hsT : ∀ s ∈ prodActiveSitesForRef L areq.refId, s.targetClass = c.id :=
    fun s hs => (wellFormed_activeSite_target L wf hs r hr hrid).1.trans hcid.symm
  -- failure of `TwGuaranteed`, split by disjunct
  have hnotReq : ∀ na ∈ L.abs.attrs, na.required = true → na.hasDefault = false →
      ¬ TwEligible L areq na :=
    fun na hna h1 h2 he => hnot (Or.inl ⟨na, hna, h1, h2, he⟩)
  have hnotInv : ∀ inv ∈ L.abs.disjAttrInvs, inv.cls = c.id →
      ∃ k ∈ inv.attrs, ∀ na ∈ L.abs.attrs, na.id = k → ¬ TwEligible L areq na := by
    intro inv hinv hcls
    apply Classical.byContradiction
    intro hcon
    apply hnot
    refine Or.inr ⟨inv, hinv, ⟨s0, hs0, by rw [hsT s0 hs0, ← hcls]; exact inherits_self _ _⟩, ?_⟩
    intro k hk
    apply Classical.byContradiction
    intro hk'
    exact hcon ⟨k, hk, fun na hna hid he => hk' ⟨na, hna, hid, he⟩⟩
  obtain ⟨P, hP, hlenP, hyP⟩ := twoTargets_posSet L.abs hreal hc
  let xo := repOid P c.id
  let F := twAssign (fun a => decide (TwEligible L areq a)) c.id xo
  have hmand : ∀ a ∈ L.abs.attrs, a.required = true → a.hasDefault = false →
      ∀ oid : Nat, (patchAttrVal (.assign F) a oid).isSome = true := by
    intro a ha hreq hndef oid
    have he : decide (TwEligible L areq a) = false := decide_eq_false (hnotReq a ha hreq hndef)
    simp only [patchAttrVal, F, twAssign, he]
    split <;> simp
  have hdom : ∀ a ∈ L.abs.attrs, ∀ oid : Nat, ∀ v : SemVal,
      patchAttrVal (.assign F) a oid = some v → inLexDomain a.domain v = true :=
    fun _ _ _ _ hv => twAssign_inLexDomain (show F _ _ = _ from hv)
  have hdisj : ∀ inv ∈ L.abs.disjAttrInvs, ∀ oid : Nat, ∃ a ∈ L.abs.attrs,
      a.id ∈ inv.attrs ∧ a.owner = inv.cls ∧ (patchAttrVal (.assign F) a oid).isSome = true := by
    intro inv hinv oid
    by_cases hsel : oid = xo ∧ inv.cls = c.id
    · obtain ⟨k, hk, hknot⟩ := hnotInv inv hinv hsel.2
      obtain ⟨a, ha, haid, haown⟩ := (hreal.disj_inv_attrs inv hinv).2 k hk
      have he : decide (TwEligible L areq a) = false := decide_eq_false (hknot a ha haid)
      refine ⟨a, ha, haid ▸ hk, haown, ?_⟩
      simp only [patchAttrVal, F, twAssign, he]
      split <;> simp
    · obtain ⟨a, ha, hm, ho⟩ := hreal.disj_witness hinv
      refine ⟨a, ha, hm, ho, ?_⟩
      have hc' : (oid == xo && a.owner == c.id) = false := by
        cases h1 : (oid == xo) <;> cases h2 : (a.owner == c.id) <;> simp_all
      simp only [patchAttrVal, F, twAssign, hc', Bool.false_eq_true, ↓reduceIte, Option.isSome_some]
  have huniq : ∀ a ∈ L.abs.attrs, a.isUnique = true → ∀ o1 o2 : Nat, ∀ v : SemVal,
      patchAttrVal (.assign F) a o1 = some v → patchAttrVal (.assign F) a o2 = some v → o1 = o2 := by
    intro a _ hu o1 o2 v h1 h2
    rcases twAssign_key hu (show F _ _ = _ from h1) with ⟨e1, v1⟩ | v1 <;>
      rcases twAssign_key hu (show F _ _ = _ from h2) with ⟨e2, v2⟩ | v2
    · exact e1.trans e2.symm
    · exact absurd (v1.symm.trans v2) (hardWitnessVal_ne_sampleValSucc _ _)
    · exact absurd (v2.symm.trans v1) (hardWitnessVal_ne_sampleValSucc _ _)
    · have := sampleValForDomain_inj a.domain (v1.symm.trans v2); omega
  let X := treeModel L.abs (.assign F) P
  have hadm : Admissible L.abs X :=
    treeModel_admissible L.abs hreal P hP _ (PatchOk.of_uniform hmand hdom hdisj huniq)
  have hlen : X.objs.length ≤ modelBound L.abs := by rw [treeModel_length]; exact hlenP
  have hattrsX : ∀ o ∈ X.objs, o.attrs = attrsFor L.abs (.assign F) o.cls o.oid :=
    fun _ ho => treeModel_attrs ho
  have hctxX : ∀ r ∈ L.abs.refs, r.isContainment = false → HasRefContext L.abs X r.id :=
    fun r hr hnon => (treeModel_ref_context L.abs hreal hP _ hr hnon).1
  obtain ⟨x, hx, hxoid, hxcls⟩ := treeModel_class_realized hP (.assign F) hc
  have hyEx : ∃ y ∈ X.objs, y.cls = c.id ∧ y.oid ≠ xo := by
    obtain ⟨y, hy, hyc, hyne⟩ := hyP
    exact ⟨treeObj L.abs (.assign F) P y, treeObj_mem hy, hyc, hyne⟩
  obtain ⟨u, hu⟩ := hctxX r hr hnon
  refine ⟨X, hadm, hlen, u, hrid ▸ hu, r, hr, hrid, x, hx, hxcls.trans hcid, ?_⟩
  intro s hs sc hsc hsid
  have hsTc := hsT s hs
  rw [hglob s hs sc hsc hsid]
  cases hv : x.attrs sc.namingAttr with
  | none => exact none_attr_precludes_resolution _ _ _ _ _ _ _ hv
  | some v =>
    have hxa : x.attrs = attrsFor L.abs (.assign F) c.id xo := by
      rw [hattrsX x hx, hxcls, hxoid]
    obtain ⟨a, ha, haid, haown⟩ := attrsFor_some_owner L.abs (.assign F) (hxa ▸ hv)
    have hxav : x.attrs a.id = F xo a := by
      rw [hxa]; exact attrsFor_of_attr L.abs _ hreal.attrs_ids_nodup ha haown
    have hFv : F xo a = some v := by rw [← hxav, haid]; exact hv
    have hcond : (xo == xo && a.owner == c.id) = true := by simp [haown]
    have hnotE : ¬ TwEligible L areq a := by
      intro he
      have hd : decide (TwEligible L areq a) = true := decide_eq_true he
      simp only [F, twAssign, hcond, hd, ↓reduceIte] at hFv
      cases hFv
    have hd : decide (TwEligible L areq a) = false := decide_eq_false hnotE
    have hfail : ¬ (a.isUnique = true ∧
        ∃ t ∈ s.terminals, domainLeq a.domain t = true) := fun ⟨hk, hcov⟩ =>
      hnotE ⟨s, hs, sc, hsc, hsid, hglob s hs sc hsc hsid, haid.symm,
        by rw [hsTc, ← haown]; exact inherits_self _ _, hk, hcov⟩
    by_cases hkey : a.isUnique = true
    · have hvh : v = hardWitnessVal a.domain := by
        simp only [F, twAssign, hcond, hd, hkey, ↓reduceIte, Bool.false_eq_true,
          Option.some.injEq] at hFv
        exact hFv.symm
      have hcovF : ∀ t ∈ s.terminals, domainLeq a.domain t = false := by
        intro t ht
        cases hdl : domainLeq a.domain t with
        | false => rfl
        | true => exact absurd ⟨hkey, t, ht, hdl⟩ hfail
      rintro ⟨t, ht, sp, ⟨hacc, w, hdec, hxw, _⟩, _⟩
      rw [hv] at hxw
      have hvw : v = w := Option.some.inj hxw
      subst hvw
      exact not_domainLeq_unencodable a.domain t (hcovF t ht) sp hacc (hvh ▸ hdec)
    · have hnu : a.isUnique = false := by
        cases h : a.isUnique
        · rfl
        · exact absurd h hkey
      have hvs : v = sampleValForDomain a.domain 0 := by
        simp only [F, twAssign, hcond, hd, hnu, ↓reduceIte, Bool.false_eq_true,
          Option.some.injEq] at hFv
        exact hFv.symm
      obtain ⟨y, hy, hycls, hyoid⟩ := hyEx
      have hya : y.attrs a.id = some (sampleValForDomain a.domain 0) := by
        rw [hattrsX y hy, hycls, attrsFor_of_attr L.abs _ hreal.attrs_ids_nodup ha haown]
        change F y.oid a = _
        simp only [F]
        rw [twAssign_other a hyoid, hnu]
        rfl
      apply collision_precludes_resolution L.abs s sc.namingAttr X u x y hy
        (L.abs.conforms_of_eq (hycls.trans hsTc.symm)) (by rw [hxoid]; exact hyoid)
      rw [← haid, hya, ← hvs, ← hv, haid]

/-- Within `RealizableSchema` with global bindings on the active sites of `areq.refId`,
    `TwGuaranteed L areq` (when some site is active) is necessary and sufficient for the
    target-wise clause of `SiteWideAddressable`. -/
theorem exact_targetWise_addressability (L : HybridLanguage) (areq : AddrReq) (wf : WellFormed L)
    (hreal : RealizableSchema L.abs)
    (hglob : ∀ s ∈ prodActiveSitesForRef L areq.refId, ∀ sc ∈ L.integ.scopes,
      sc.siteId = s.id → sc.scope = .global)
    (hne : prodActiveSitesForRef L areq.refId ≠ []) :
    TwGuaranteed L areq ↔
      ∀ X : DomainModel, Admissible L.abs X → ∀ u, IsRefContextFor L.abs X areq.refId u →
        ∀ tgt ∈ L.abs.refs.filter (fun r => r.id == areq.refId),
          ∀ x ∈ X.objs, L.abs.conforms x.cls tgt.target = true →
            ∃ s ∈ prodActiveSitesForRef L areq.refId, ∃ sc ∈ L.integ.scopes, sc.siteId = s.id ∧
              ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x := by
  constructor
  · exact twGuaranteed_sound L areq
      (fun r hr hid s hs => (wellFormed_activeSite_target L wf hs r hr hid).1)
  · intro hsem
    apply Classical.byContradiction
    intro hnot
    obtain ⟨X, hadm, _, u, hctx, tgt, htgt, htid, x, hx, hxcls, hnres⟩ :=
      targetWise_counterexample L areq wf hreal hglob hne hnot
    obtain ⟨s, hs, sc, hsc, hsid, hres⟩ := hsem X hadm u hctx tgt
      (List.mem_filter.mpr ⟨htgt, by simp [htid]⟩) x hx (L.abs.conforms_of_eq hxcls)
    exact hnres s hs sc hsc hsid hres

/--
  Intention-level exact addressability (Lemma 1 lifted to the three site modes, using the
  target-wise characterization for `everyTargetSomeSite`):
  For any well-formed language over a `RealizableSchema` with global scopes and any
  addressability requirement `areq` (`.everyActiveSite`, `.someActiveSiteAllTargets`, or
  `.everyTargetSomeSite`), `AddrReqDesignOk L areq` is necessary and sufficient for
  `SiteWideAddressable L areq`.
-/
theorem exact_addrReq_addressability (L : HybridLanguage) (areq : AddrReq)
    (wf : WellFormed L) (hreal : RealizableSchema L.abs)
    (hglob : ∀ sc ∈ L.integ.scopes, sc.scope = .global) :
    AddrReqDesignOk L areq ↔ SiteWideAddressable L areq := by
  unfold AddrReqDesignOk SiteWideAddressable
  rw [semanticSites_eq]
  cases hm : areq.mode with
  | everyActiveSite =>
    refine and_congr_right fun _ => ⟨fun h s hs => ?_, fun h s hs => ?_⟩
    · exact (exact_site_addressability L s (wellFormed_activeSite_in_exactFragment L wf hreal hs (fun sc hsc _ => hglob sc hsc))).mp (h s hs)
    · exact (exact_site_addressability L s (wellFormed_activeSite_in_exactFragment L wf hreal hs (fun sc hsc _ => hglob sc hsc))).mpr (h s hs)
  | someActiveSiteAllTargets =>
    refine and_congr_right fun _ => imp_congr_right fun _ => ?_
    constructor
    · rintro ⟨s, hs, hok⟩
      exact ⟨s, hs, (exact_site_addressability L s (wellFormed_activeSite_in_exactFragment L wf hreal hs (fun sc hsc _ => hglob sc hsc))).mp hok⟩
    · rintro ⟨s, hs, haddr⟩
      exact ⟨s, hs, (exact_site_addressability L s (wellFormed_activeSite_in_exactFragment L wf hreal hs (fun sc hsc _ => hglob sc hsc))).mpr haddr⟩
  | everyTargetSomeSite =>
    refine and_congr_right fun _ => imp_congr_right fun hne => ?_
    exact exact_targetWise_addressability L areq wf hreal (fun _ _ sc hsc _ => hglob sc hsc) hne

end HybridPLCore
