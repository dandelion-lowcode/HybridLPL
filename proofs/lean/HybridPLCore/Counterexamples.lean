/-
  HybridPLCore.Counterexamples: Machine-checked adversarial counterexamples,
  quantifier boundaries, fragment boundary demonstrations, adversarial cases 1–14
  (Cases 10 and 11 in Part I), and regressions.
-/
import HybridPLCore.OpenInterface
import HybridPLCore.Interfaces
import HybridPLCore.FeatureConstraints

namespace HybridPLCore

/-! ## Part I: Fragment-Boundary Counterexamples -/

private def entry : DocAttachment := ⟨"doc", "P", "R", "", true⟩
private def grammar (calls : List ProdId) : LanguageModule :=
  {id := "grammar", activation := .const true
   productions := [⟨"P", "R", calls, [], [], []⟩, ⟨"Q", "T", [], [], [], []⟩]}
private def context : LanguageModule :=
  {id := "context", activation := .const true, attachments := [entry]
   absClasses := [⟨"R", false, []⟩, ⟨"T", false, []⟩], repReqs := [⟨"T", Option.none⟩]}

theorem forgotten_call_changes_analysis :
    CapEquiv (extractCap (composeModules [grammar ["Q"]]))
      (extractCap (composeModules [grammar []])) ∧
    analyzeContext [context] [] (grammar ["Q"]) (fun _ => false) = .analyzed .compatible ∧
    analyzeContext [context] [] (grammar []) (fun _ => false) = .analyzed .incompatible := by
  exact ⟨CapEquiv.refl _, by decide, by decide⟩

private def absSite : RefSite := ⟨"s", "r", "T", [.id]⟩
private def absScope : ScopeBinding := ⟨"sc", "s", .global, "name"⟩
private def absReq : AddrReq := ⟨"r", .everyActiveSite, true⟩
private def abstractModule : LanguageModule :=
  {id := "abstract", activation := .const true
   absClasses := [⟨"R", false, []⟩, ⟨"T", true, []⟩]
   absAttrs := [⟨"name", "T", .estring, true, false, true⟩]
   absRefs := [⟨"r", "R", "T", false, false, true⟩]
   productions := [⟨"P", "R", [], [], [absSite], []⟩]
   attachments := [entry], scopes := [absScope], predefinedTerminals := [.id], addrReqs := [absReq]}
private def absLanguage := composeModules [abstractModule]

private def oldViable (L : HybridLanguage) (s : RefSite) : Bool :=
  match L.integ.scopes.find? (fun sc => sc.siteId == s.id) with
  | none => false
  | some sc =>
    (sc.scope == .global) &&
    match L.abs.attrs.find? (fun a => a.id == sc.namingAttr) with
    | none => false
    | some na =>
      (na.owner == s.targetClass) &&
      s.terminals.any (fun t => domainLeq na.domain t)

private def oldEverySiteReject (L : HybridLanguage) (rid : RefId) :=
  !((prodActiveSitesForRef L rid).all (oldViable L))

/-- Adversarial Case 10: Abstract target classes outside `RealizableSchema` remain conservative. -/
theorem abstract_lexical_counterexample :
    ¬ RealizableSchema absLanguage.abs ∧
    oldEverySiteReject absLanguage "r" = true ∧
    SemanticCompatible absLanguage ∧ analyzeProduct absLanguage = .undetermined := by
  refine ⟨?_, by decide, ⟨by decide, ?_, ?_, ?_⟩, by decide⟩
  · intro hf
    have hb := (checkRealizable_iff absLanguage.abs).mpr hf
    revert hb; decide
  · intro r hr; contradiction
  · intro r hr; contradiction
  · intro req hr
    have eqReq : req = absReq := List.mem_singleton.mp hr
    subst req
    unfold SiteWideAddressable
    rw [semanticSites_eq]
    change (_ → [absSite] ≠ []) ∧ ∀ s ∈ [absSite], SiteAddressed absLanguage s
    refine ⟨by simp, ?_⟩
    intro s hs
    obtain rfl := List.mem_singleton.mp hs
    refine ⟨absScope, by decide, rfl, ?_⟩
    intro X hadm u hu x hx hc
    obtain ⟨cls, hcls, hid, hcon⟩ := hadm.1 x hx
    change cls ∈ [⟨"R", false, []⟩, ⟨"T", true, []⟩] at hcls
    simp only [List.mem_cons, List.not_mem_nil, or_false] at hcls
    rcases hcls with rfl | rfl
    · have hc' := (AbstractSyntax.conforms_iff_eq (A := absLanguage.abs) (by decide)).mp hc
      exact False.elim (by change x.cls = "T" at hc'; simp [hc'] at hid)
    · contradiction

private def keySite (k : String) : RefSite := ⟨k, "r", "R", [.id]⟩
private def binding (k : String) : ScopeBinding := ⟨k, k, .global, k⟩
private def keyAttr (k : String) : AttrDecl := ⟨k, "R", .id, false, false, true⟩
private def partitionModule : LanguageModule :=
  {id := "keys", activation := .const true, absClasses := [⟨"R", false, []⟩]
   absRefs := [⟨"r", "R", "R", false, false, true⟩], absAttrs := [keyAttr "a", keyAttr "b"]
   disjAttrInvs := [⟨"R", ["a", "b"]⟩], predefinedTerminals := [.id]
   productions := [⟨"P", "R", [], [], [keySite "a", keySite "b"], []⟩]
   attachments := [entry], scopes := [binding "a", binding "b"]}
private def partitionLanguage := composeModules [partitionModule]
private theorem sites_eq : semanticSites partitionLanguage "r" = [keySite "a", keySite "b"] := by
  rw [semanticSites_eq]; rfl

private theorem resolves_present_key (X : DomainModel) (hadm : Admissible partitionLanguage.abs X)
    (u x : SemObj) (hx : x ∈ X.objs) (hc : x.cls = "R") (k : String)
    (ha : keyAttr k ∈ partitionLanguage.abs.attrs) (hv : (x.attrs k).isSome) :
    ResolvesUniquelyAtSite partitionLanguage.abs (keySite k) .global k X u x := by
  have hc' : partitionLanguage.abs.conforms x.cls "R" = true := AbstractSyntax.conforms_of_eq _ hc
  have hat := hadm.2.2.2.2.1 x hx (keyAttr k) ha hc'
  have hu := hadm.2.2.2.2.2.2.2.1 (keyAttr k) ha rfl
  cases hval : x.attrs k with
  | none => simp [hval] at hv
  | some v =>
    obtain ⟨sp, hsp, hd⟩ := domainLeq_encodes_spelling .id .id v rfl (hat.2 v hval)
    refine ⟨.id, by simp [keySite], sp, ⟨hsp, v, hd, hval, rfl⟩, ?_⟩
    rintro y hy hyc ⟨_, w, hw, hyw, _⟩
    obtain rfl := Option.some.inj (hw.symm.trans hd)
    exact hu y hy x hx hyc hc' _ hyw hval

private def single (k : String) : SemObj :=
  ⟨0, "R", Option.none, fun a => if a = k then some (.idVal 0) else Option.none, fun _ => []⟩

private theorem single_admissible (k : String) (hk : k = "a" ∨ k = "b") :
    Admissible partitionLanguage.abs ⟨[single k]⟩ := by
  rcases hk with rfl | rfl <;>
    simp [Admissible, partitionLanguage, composeModules, partitionModule, applyAttrRefinements,
      keyAttr, single, inLexDomain, ClosedObjectGraph, AbstractSyntax.conforms] <;> decide

theorem targetWise_does_not_imply_siteWide :
    TargetWiseAddressable partitionLanguage "r" "R" ∧
    ¬ SiteWideAddressable partitionLanguage ⟨"r", .someActiveSiteAllTargets, true⟩ := by
  constructor
  · intro X h u _ x hx hcc
    obtain ⟨k, hk, hkv⟩ := h.2.2.2.2.2.1 ⟨"R", ["a", "b"]⟩ (by decide) x hx hcc
    have hc := (AbstractSyntax.conforms_iff_eq (A := partitionLanguage.abs) (by decide)).mp hcc
    have hor : (x.attrs "a").isSome = true ∨ (x.attrs "b").isSome = true := by
      simp only [List.mem_cons, List.not_mem_nil, or_false] at hk
      rcases hk with rfl | rfl
      · exact Or.inl hkv
      · exact Or.inr hkv
    rcases hor with ha | hb
    · exact ⟨keySite "a", by rw [sites_eq]; simp, binding "a", by decide, rfl,
        resolves_present_key X h u x hx hc "a" (by decide) ha⟩
    · exact ⟨keySite "b", by rw [sites_eq]; simp, binding "b", by decide, rfl,
        resolves_present_key X h u x hx hc "b" (by decide) hb⟩
  · intro h
    obtain ⟨s, hs, sc, hsc, hid, resolves⟩ := h.2 (by rw [sites_eq]; simp)
    rw [sites_eq] at hs
    change sc ∈ [binding "a", binding "b"] at hsc
    simp only [List.mem_cons, List.not_mem_nil, or_false] at hs hsc
    have fails (k other : String) (hk : other = "a" ∨ other = "b") (hne : k ≠ other) :
        ¬ (∀ X, Admissible partitionLanguage.abs X → ∀ u, IsRefContextFor partitionLanguage.abs X "r" u →
          ∀ x ∈ X.objs, partitionLanguage.abs.conforms x.cls "R" = true →
            ResolvesUniquelyAtSite partitionLanguage.abs (keySite k) .global k X u x) := by
      intro hall
      let x := single other
      have ctx : IsRefContextFor partitionLanguage.abs ⟨[x]⟩ "r" x :=
        ⟨by simp, ⟨"r", "R", "R", false, false, true⟩, by decide, rfl, rfl,
          AbstractSyntax.conforms_self _ _⟩
      obtain ⟨_, _, _, ⟨_, _, _, hv, _⟩, _⟩ := hall _ (single_admissible other hk) x ctx x
        (by exact List.mem_cons_self) (AbstractSyntax.conforms_self _ _)
      simp [x, single, hne] at hv
    rcases hs with rfl | rfl <;> rcases hsc with rfl | rfl
    · exact fails "a" "b" (Or.inr rfl) (by decide) resolves
    · contradiction
    · contradiction
    · exact fails "b" "a" (Or.inl rfl) (by decide) resolves

private def twReq : AddrReq := ⟨"r", .everyTargetSomeSite, true⟩
private def partitionTwLanguage :=
  composeModules [{partitionModule with addrReqs := [twReq]}]
private def noInvariantTwLanguage :=
  composeModules [{partitionModule with disjAttrInvs := [], addrReqs := [twReq]}]

/-- Exact target-wise addressability on the partition language of
    `targetWise_does_not_imply_siteWide`: the presence invariant `a ∨ b` over two keys, each
    named at its own site, guarantees the target-wise intention (`.compatible`, hence semantically
    compatible), and without the invariant the intention is `.incompatible` (a target storing
    neither key resolves at no site). -/
theorem targetWise_partition_exact :
    productTwGuaranteed partitionTwLanguage twReq = true ∧
    analyzeProduct partitionTwLanguage = .compatible ∧
    SemanticCompatible partitionTwLanguage ∧
    productTwGuaranteed noInvariantTwLanguage twReq = false ∧
    analyzeProduct noInvariantTwLanguage = .incompatible ∧
    ¬ SemanticCompatible noInvariantTwLanguage :=
  ⟨by decide, by decide, compatible_sound _ (by decide) (by decide), by decide, by decide,
    incompatible_sound _ (by decide)⟩

private def collisionTwModule (key : Bool) : LanguageModule :=
  {id := "collision", activation := .const true
   absClasses := [⟨"R", false, []⟩, ⟨"T", false, []⟩]
   absAttrs := [⟨"name", "T", .id, true, false, key⟩]
   absRefs := [⟨"ts", "R", "T", true, false, false⟩, ⟨"r", "R", "T", false, false, true⟩]
   productions := [⟨"P", "R", [], [], [⟨"s", "r", "T", [.id]⟩], []⟩]
   attachments := [entry], scopes := [⟨"sc", "s", .global, "name"⟩],
   predefinedTerminals := [.id], addrReqs := [twReq]}
private def collisionTwLanguage (key : Bool) := composeModules [collisionTwModule key]

/-- Target-wise collision boundary: a mandatory naming attribute of a target class held by a
    repeatable containment is `.compatible` as a key and `.incompatible` otherwise (two targets
    sharing a name resolve at no site). -/
theorem targetWise_key_vs_collision_exact :
    analyzeProduct (collisionTwLanguage true) = .compatible ∧
    SemanticCompatible (collisionTwLanguage true) ∧
    analyzeProduct (collisionTwLanguage false) = .incompatible ∧
    ¬ SemanticCompatible (collisionTwLanguage false) :=
  ⟨by decide, compatible_sound _ (by decide) (by decide), by decide,
    incompatible_sound _ (by decide)⟩

/-- Adversarial Case 11: Concrete target with uninstantiable abstract reference owner
    (absent reference context outside `RealizableSchema`, conservatively `.undetermined`). -/
private def noContextModule : LanguageModule :=
  {abstractModule with
    absClasses := [⟨"R", false, []⟩, ⟨"Owner", true, []⟩]
    absAttrs := [⟨"name", "R", .estring, false, false, false⟩]
    absRefs := [⟨"r", "Owner", "R", false, false, true⟩]
    productions := [⟨"P", "R", ["Q"], [], [], []⟩,
      ⟨"Q", "Owner", [], [], [⟨"s", "r", "R", [.id]⟩], []⟩]}

private def noContextLanguage := composeModules [noContextModule]

theorem absent_context_with_concrete_target :
    ¬ RealizableSchema noContextLanguage.abs ∧
    analyzeProduct noContextLanguage = .undetermined ∧
    (∃ X, Admissible noContextLanguage.abs X ∧ ∃ x ∈ X.objs, x.cls = "R") ∧
    SemanticCompatible noContextLanguage := by
  let x : SemObj := ⟨0, "R", Option.none, fun _ => Option.none, fun _ => []⟩
  refine ⟨?_, by decide, ⟨⟨[x]⟩, ?_, x, List.mem_cons_self, rfl⟩,
    by decide, (fun _ hr => by contradiction), (fun _ hr => by contradiction), ?_⟩
  · intro hf
    have hb := (checkRealizable_iff noContextLanguage.abs).mpr hf
    revert hb; decide
  · simp [Admissible, ClosedObjectGraph, noContextLanguage, composeModules, noContextModule,
      abstractModule, applyAttrRefinements, x, AbstractSyntax.conforms] <;> decide
  · intro req hr
    obtain rfl := List.mem_singleton.mp hr
    unfold SiteWideAddressable
    rw [semanticSites_eq]
    change (_ → [_] ≠ []) ∧ ∀ s ∈ [_], _
    refine ⟨by simp, ?_⟩
    intro s hs
    obtain rfl := List.mem_singleton.mp hs
    refine ⟨absScope, by decide, rfl, ?_⟩
    rintro X hadm u ⟨hu, r, hr', _, _, hcls⟩
    obtain rfl := List.mem_singleton.mp hr'
    obtain ⟨c, hc, he, hcon⟩ := hadm.1 u hu
    change c ∈ [⟨"R", false, []⟩, ⟨"Owner", true, []⟩] at hc
    replace hcls := (AbstractSyntax.conforms_iff_eq (A := noContextLanguage.abs) (by decide)).mp hcls
    change u.cls = "Owner" at hcls
    simp only [List.mem_cons, List.not_mem_nil, or_false] at hc
    rcases hc with rfl | rfl <;> simp_all

private def alternatives : HybridLanguage :=
  composeModules [{partitionModule with
    absAttrs := [keyAttr "a", ⟨"b", "R", .id, true, false, true⟩]
    scopes := [binding "a", ⟨"alternate", "a", .global, "b"⟩, binding "b"]
    addrReqs := [⟨"r", .everyActiveSite, true⟩]}]

/-- Two bindings of one site with different naming attributes (an optional and a mandatory key)
    are rejected by well-formedness: an editor resolving through the first binding, or through
    both, would not behave like resolution through the better one. -/
theorem alternative_bindings_rejected : ¬ WellFormed alternatives := by decide

/-! ## Part II: Adversarial Cases 1–9 and 12–14 -/

/-- Adversarial Case 1: Arbitrarily many (`k : Nat`) unrelated concrete classes and containment roles. -/
private def uClsId (i : Nat) : ClassId := String.ofList ('U' :: List.replicate i 'x')
private def uRoleId (i : Nat) : RefId := String.ofList ('u' :: List.replicate i 'x')

private theorem uClsId_inj (i j : Nat) (h : uClsId i = uClsId j) : i = j := by
  have hl : (uClsId i).toList.length = (uClsId j).toList.length :=
    congrArg (fun s => s.toList.length) h
  simp [uClsId] at hl; omega

private theorem uRoleId_inj (i j : Nat) (h : uRoleId i = uRoleId j) : i = j := by
  have hl : (uRoleId i).toList.length = (uRoleId j).toList.length :=
    congrArg (fun s => s.toList.length) h
  simp [uRoleId] at hl; omega

private theorem uClsId_ne_R (i : Nat) : uClsId i ≠ "R" := by
  intro h; have hd := congrArg String.toList h; simp [uClsId] at hd

private theorem uClsId_ne_T (i : Nat) : uClsId i ≠ "T" := by
  intro h; have hd := congrArg String.toList h; simp [uClsId] at hd

private theorem uRoleId_ne_children (i : Nat) : uRoleId i ≠ "children" := by
  intro h; have hd := congrArg String.toList h; simp [uRoleId] at hd

private theorem uRoleId_ne_r (i : Nat) : uRoleId i ≠ "r" := by
  intro h; have hd := congrArg String.toList h; simp [uRoleId] at hd

def manyUnrelatedSchema (k : Nat) : AbstractSyntax :=
  { classes := ⟨"R", false, []⟩ :: ⟨"T", false, []⟩ :: (List.range k).map (fun i => ⟨uClsId i, false, []⟩)
    attrs := [⟨"name", "T", .id, true, false, false⟩]
    refs := { id := "children", owner := "R", target := "T", isContainment := true, required := false, upperBoundOne := false } ::
            { id := "r", owner := "R", target := "T", isContainment := false, required := false, upperBoundOne := true } ::
            (List.range k).map (fun i =>
              { id := uRoleId i, owner := "R", target := uClsId i, isContainment := true, required := true, upperBoundOne := true })
    disjAttrInvs := [] }

private theorem nodup_map_inj {f : Nat → String} (hinj : ∀ i j, f i = f j → i = j)
    {xs : List Nat} (hnd : xs.Nodup) : (xs.map f).Nodup := by
  induction xs with
  | nil => simp
  | cons x rest ih =>
    rw [List.nodup_cons] at hnd
    simp only [List.map_cons, List.nodup_cons, List.mem_map]
    refine ⟨?_, ih hnd.2⟩
    rintro ⟨y, hy, hfy⟩
    exact hnd.1 (hinj y x hfy ▸ hy)

theorem arbitrary_unrelated_classes_exact (k : Nat) :
    RealizableSchema (manyUnrelatedSchema k) ∧
    (∃ X : DomainModel,
      Admissible (manyUnrelatedSchema k) X ∧
      X.objs.length ≤ modelBound (manyUnrelatedSchema k) ∧
      ∃ u, IsRefContextFor (manyUnrelatedSchema k) X "r" u ∧
        ∃ x ∈ X.objs, x.cls = "T" ∧
          ¬ ResolvesUniquelyAtSite (manyUnrelatedSchema k) ⟨"s", "r", "T", [.id]⟩ .global "name" X u x) := by
  have hRT : ("R" : String) ≠ "T" := by decide
  have hTR : ("T" : String) ≠ "R" := by decide
  have hCR : ("children" : String) ≠ "r" := by decide
  have hreal : RealizableSchema (manyUnrelatedSchema k) := by
    refine ⟨?_, by simp [manyUnrelatedSchema], ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
    · simp only [manyUnrelatedSchema, List.map_cons, List.map_map, Function.comp_def, List.nodup_cons,
        List.mem_cons, List.mem_map]
      refine ⟨?_, ?_, nodup_map_inj uClsId_inj List.nodup_range⟩
      · rintro (h | ⟨i, _, hi⟩)
        · exact hRT h
        · exact uClsId_ne_R i hi
      · rintro ⟨i, _, hi⟩; exact uClsId_ne_T i hi
    · simp only [manyUnrelatedSchema, List.map_cons, List.map_map, Function.comp_def, List.nodup_cons,
        List.mem_cons, List.mem_map]
      refine ⟨?_, ?_, nodup_map_inj uRoleId_inj List.nodup_range⟩
      · rintro (h | ⟨i, _, hi⟩)
        · exact hCR h
        · exact uRoleId_ne_children i hi
      · rintro ⟨i, _, hi⟩; exact uRoleId_ne_r i hi
    · intro c hc
      simp only [manyUnrelatedSchema, List.mem_cons, List.mem_map] at hc
      rcases hc with rfl | rfl | ⟨i, _, rfl⟩ <;> rfl
    · intro c _
      have hlen : (manyUnrelatedSchema k).classes.length = k + 1 + 1 := by
        simp [manyUnrelatedSchema]
      have hflat : ∀ q ∈ (manyUnrelatedSchema k).refs, q.isContainment = true →
          q.owner = "R" ∧ q.target ≠ "R" := by
        intro q hq hqc
        simp only [manyUnrelatedSchema, List.mem_cons, List.mem_map] at hq
        rcases hq with rfl | rfl | ⟨i, _, rfl⟩
        · exact ⟨rfl, hTR⟩
        · cases hqc
        · exact ⟨rfl, uClsId_ne_R i⟩
      rw [hlen]
      apply Bool.eq_false_iff.mpr
      intro hw
      simp only [mandWalk, List.any_eq_true, Bool.and_eq_true, beq_iff_eq] at hw
      obtain ⟨r, hr, ⟨⟨hcont, _⟩, _⟩, r', hr', ⟨⟨hcont', _⟩, hown'⟩, _⟩ := hw
      exact (hflat r hr hcont).2 (hown'.symm.trans (hflat r' hr' hcont').1)
    · intro a ha
      simp only [manyUnrelatedSchema, List.mem_singleton] at ha; subst a
      exact ⟨⟨"T", false, []⟩, by simp [manyUnrelatedSchema], rfl⟩
    · intro r hr
      simp only [manyUnrelatedSchema, List.mem_cons, List.mem_map] at hr
      rcases hr with rfl | rfl | ⟨i, hi, rfl⟩
      · exact ⟨⟨⟨"R", false, []⟩, by simp [manyUnrelatedSchema], rfl⟩,
               ⟨⟨"T", false, []⟩, by simp [manyUnrelatedSchema], rfl⟩⟩
      · exact ⟨⟨⟨"R", false, []⟩, by simp [manyUnrelatedSchema], rfl⟩,
               ⟨⟨"T", false, []⟩, by simp [manyUnrelatedSchema], rfl⟩⟩
      · refine ⟨⟨⟨"R", false, []⟩, by simp [manyUnrelatedSchema], rfl⟩,
                ⟨⟨uClsId i, false, []⟩, ?_, rfl⟩⟩
        simp only [manyUnrelatedSchema, List.mem_cons, List.mem_map]
        exact Or.inr (Or.inr ⟨i, hi, rfl⟩)
    · intro inv hinv; cases hinv
    · intro c hc
      simp only [manyUnrelatedSchema, List.mem_cons, List.mem_map] at hc
      rcases hc with rfl | rfl | ⟨i, _, rfl⟩ <;> rfl
    · intro a ha
      simp only [manyUnrelatedSchema, List.mem_singleton] at ha; subst a
      intro h; cases h
  refine ⟨hreal, ?_⟩
  obtain ⟨X, hadm, hlen, u, hu, x, hx, _, _, hxCls, _, _, hnotRes⟩ :=
    nonUnique_naming_counterexample (manyUnrelatedSchema k) hreal ⟨"s", "r", "T", [.id]⟩
      (r := { id := "r", owner := "R", target := "T", isContainment := false, required := false, upperBoundOne := true })
      (by simp [manyUnrelatedSchema]) rfl rfl
      (na := ⟨"name", "T", .id, true, false, false⟩) (by simp [manyUnrelatedSchema]) rfl rfl
  exact ⟨X, hadm, hlen, u, hu, x, hx, hxCls, hnotRes⟩

/-- Adversarial Case 2: Multiple containment roles targeting distinct classes. -/
private def multiRolesLang (uniqA : Bool) : HybridLanguage :=
  composeModules [{
    id := "multiRoles", activation := .const true
    absClasses := [⟨"R", false, []⟩, ⟨"A", false, []⟩, ⟨"B", false, []⟩, ⟨"C", false, []⟩]
    absAttrs := [⟨"nameA", "A", .id, true, false, uniqA⟩, ⟨"nameB", "B", .id, true, false, true⟩]
    absRefs := [{ id := "roleA", owner := "R", target := "A", isContainment := true, required := false, upperBoundOne := false },
                { id := "roleB", owner := "R", target := "B", isContainment := true, required := false, upperBoundOne := true },
                { id := "roleC", owner := "R", target := "C", isContainment := true, required := false, upperBoundOne := false },
                { id := "refA", owner := "B", target := "A", isContainment := false, required := false, upperBoundOne := true }]
    productions := [⟨"P", "R", ["Q"], [], [], []⟩,
                    ⟨"Q", "B", [], [], [⟨"sA", "refA", "A", [.id]⟩], []⟩]
    attachments := [entry]
    scopes := [⟨"scA", "sA", .global, "nameA"⟩]
    predefinedTerminals := [.id]
    addrReqs := [⟨"refA", .everyActiveSite, true⟩]
  }]

theorem multiple_containment_roles_exact :
    RealizableSchema (multiRolesLang true).abs ∧
    analyzeProduct (multiRolesLang true) = .compatible ∧
    SemanticCompatible (multiRolesLang true) ∧
    analyzeProduct (multiRolesLang false) = .incompatible ∧
    ¬ SemanticCompatible (multiRolesLang false) :=
  ⟨(checkRealizable_iff _).mp (by decide), by decide,
   compatible_sound _ (by decide) (by decide),
   by decide, incompatible_sound _ (by decide)⟩

/-- Adversarial Case 3: two single-valued (`upperBoundOne = true`) containment roles targeting
    the same class `T`: `T` has two instances and a non-key name is refuted. -/
private def twoSingleValuedRolesLang : HybridLanguage :=
  composeModules [{
    id := "twoSingleValued", activation := .const true
    absClasses := [⟨"R", false, []⟩, ⟨"T", false, []⟩]
    absAttrs := [⟨"name", "T", .id, true, false, false⟩]
    absRefs := [{ id := "leftSlot", owner := "R", target := "T", isContainment := true, required := false, upperBoundOne := true },
                { id := "rightSlot", owner := "R", target := "T", isContainment := true, required := false, upperBoundOne := true },
                { id := "r", owner := "R", target := "T", isContainment := false, required := false, upperBoundOne := true }]
    productions := [⟨"P", "R", [], [], [⟨"s", "r", "T", [.id]⟩], []⟩]
    attachments := [entry]
    scopes := [⟨"sc", "s", .global, "name"⟩]
    predefinedTerminals := [.id]
    addrReqs := [⟨"r", .everyActiveSite, true⟩]
  }]

theorem single_valued_roles_same_target_incompat :
    RealizableSchema twoSingleValuedRolesLang.abs ∧
    analyzeProduct twoSingleValuedRolesLang = .incompatible ∧
    ¬ SemanticCompatible twoSingleValuedRolesLang ∧
    (∃ X : DomainModel, Admissible twoSingleValuedRolesLang.abs X ∧
      X.objs.length ≤ modelBound twoSingleValuedRolesLang.abs ∧
      ∃ o1 ∈ X.objs, ∃ o2 ∈ X.objs, o1.cls = "T" ∧ o2.cls = "T" ∧ o1.oid ≠ o2.oid) := by
  have hreal : RealizableSchema twoSingleValuedRolesLang.abs :=
    (checkRealizable_iff _).mp (by decide)
  obtain ⟨X, hadm, hlen, _, hw⟩ :=
    every_class_two_instances twoSingleValuedRolesLang.abs hreal
      (c := ⟨"T", false, []⟩) (by decide)
  exact ⟨hreal, by decide, incompatible_sound _ (by decide), X, hadm, hlen, hw⟩

/-- Adversarial Case 4: a class held only by a single-valued containment role is not a
    single-instance class (models are forests: any object may be top-level), so a non-key name
    of it is refuted. -/
private def singleValuedNoKeyLang : HybridLanguage :=
  composeModules [{
    id := "singleValuedNoKey", activation := .const true
    absClasses := [⟨"R", false, []⟩, ⟨"ConfigNode", false, []⟩]
    absAttrs := [⟨"label", "ConfigNode", .id, true, false, false⟩]
    absRefs := [{ id := "cfg", owner := "R", target := "ConfigNode", isContainment := true, required := false, upperBoundOne := true },
                { id := "r", owner := "R", target := "ConfigNode", isContainment := false, required := false, upperBoundOne := true }]
    productions := [⟨"P", "R", [], [], [⟨"s", "r", "ConfigNode", [.id]⟩], []⟩]
    attachments := [entry]
    scopes := [⟨"sc", "s", .global, "label"⟩]
    predefinedTerminals := [.id]
    addrReqs := [⟨"r", .everyActiveSite, true⟩]
  }]

theorem single_valued_target_without_key_incompat :
    RealizableSchema singleValuedNoKeyLang.abs ∧
    (¬ ∀ X : DomainModel, Admissible singleValuedNoKeyLang.abs X →
      ∀ o1 ∈ X.objs, ∀ o2 ∈ X.objs, o1.cls = "ConfigNode" → o2.cls = "ConfigNode" →
        o1.oid = o2.oid) ∧
    analyzeProduct singleValuedNoKeyLang = .incompatible ∧
    ¬ SemanticCompatible singleValuedNoKeyLang := by
  have hreal : RealizableSchema singleValuedNoKeyLang.abs :=
    (checkRealizable_iff _).mp (by decide)
  exact ⟨hreal, no_single_instance_class _ hreal (c := ⟨"ConfigNode", false, []⟩) (by decide),
    by decide, incompatible_sound _ (by decide)⟩

/-- Adversarial Cases 5 & 6: Repeatable target WITH vs WITHOUT explicit name uniqueness. -/
private def repeatableTargetLang (isKey : Bool) : HybridLanguage :=
  composeModules [{
    id := "repTarget", activation := .const true
    absClasses := [⟨"R", false, []⟩, ⟨"Item", false, []⟩]
    absAttrs := [⟨"name", "Item", .id, true, false, isKey⟩]
    absRefs := [{ id := "items", owner := "R", target := "Item", isContainment := true, required := false, upperBoundOne := false },
                { id := "r", owner := "R", target := "Item", isContainment := false, required := false, upperBoundOne := true }]
    productions := [⟨"P", "R", [], [], [⟨"s", "r", "Item", [.id]⟩], []⟩]
    attachments := [entry]
    scopes := [⟨"sc", "s", .global, "name"⟩]
    predefinedTerminals := [.id]
    addrReqs := [⟨"r", .everyActiveSite, true⟩]
  }]

theorem repeatable_target_key_vs_nonkey_exact :
    analyzeProduct (repeatableTargetLang true) = .compatible ∧
    SemanticCompatible (repeatableTargetLang true) ∧
    analyzeProduct (repeatableTargetLang false) = .incompatible ∧
    ¬ SemanticCompatible (repeatableTargetLang false) :=
  ⟨by decide, compatible_sound _ (by decide) (by decide),
   by decide, incompatible_sound _ (by decide)⟩

/-- Adversarial Cases 7, 8, & 9: Unrestricted `.estring` naming domain with `.id`-only site
    (`.incompatible`), repaired across a `LanguageFamily` either by a feature refining site
    terminals to `[.id, .estring]` (Case 8) OR by a feature refining the attribute domain to `.id` (Case 9). -/
private def lexBaseMod : LanguageModule :=
  { id := "base", activation := .const true
    absClasses := [⟨"R", false, []⟩, ⟨"Item", false, []⟩]
    absAttrs := [⟨"name", "Item", .estring, true, false, true⟩]
    absRefs := [{ id := "items", owner := "R", target := "Item", isContainment := true, required := false, upperBoundOne := false },
                { id := "r", owner := "R", target := "Item", isContainment := false, required := false, upperBoundOne := true }]
    productions := [⟨"P", "R", [], [], [⟨"s", "r", "Item", [.id]⟩], []⟩]
    attachments := [entry]
    scopes := [⟨"sc", "s", .global, "name"⟩]
    predefinedTerminals := [.id, .estring]
    addrReqs := [⟨"r", .everyActiveSite, true⟩] }

private def quotedRepairMod : LanguageModule :=
  { id := "quotedRefs", activation := .var "F_Quoted"
    siteTermRefinements := [("s", [.id, .estring])] }

private def domainRestrictMod : LanguageModule :=
  { id := "idNames", activation := .var "F_IdDomain"
    attrDomainRefinements := [("name", .id)] }

private def lexicalRepairFamily : LanguageFamily :=
  { fm := { featureSet := ["F_Quoted", "F_IdDomain"], constraint := .const true }
    modules := [lexBaseMod, quotedRepairMod, domainRestrictMod] }

theorem lexical_mismatch_and_feature_repairs :
    evalBExpr (checkedPhiC (liftFamily lexicalRepairFamily)) (fun _ => false) = false ∧
    evalSymOutcomes (analyzeFamilySym (liftFamily lexicalRepairFamily)) (fun _ => false) = .incompatible ∧
    ¬ SemanticProduct lexicalRepairFamily (fun _ => false) ∧
    evalBExpr (checkedPhiC (liftFamily lexicalRepairFamily)) (fun f => f == "F_Quoted") = true ∧
    SemanticProduct lexicalRepairFamily (fun f => f == "F_Quoted") ∧
    evalBExpr (checkedPhiC (liftFamily lexicalRepairFamily)) (fun f => f == "F_IdDomain") = true ∧
    SemanticProduct lexicalRepairFamily (fun f => f == "F_IdDomain") := by
  refine ⟨by decide, by decide, ?_, by decide,
    checked_positive lexicalRepairFamily (fun f => f == "F_Quoted") (by decide),
    by decide,
    checked_positive lexicalRepairFamily (fun f => f == "F_IdDomain") (by decide)⟩
  intro hsp
  have hexp := checked_export_never_excludes lexicalRepairFamily (fun _ => false) hsp
  revert hexp; decide

/-- Adversarial Case 12: Mandatory cross-references (including mutual mandatory references)
    are populated in constructive bounded counterexample models. -/
private def reqABDecl : RefDecl :=
  { id := "reqAB", owner := "A", target := "B", isContainment := false, required := true, upperBoundOne := true }
private def reqBADecl : RefDecl :=
  { id := "reqBA", owner := "B", target := "A", isContainment := false, required := true, upperBoundOne := true }

private def mandatoryCrossRefLang : HybridLanguage :=
  composeModules [{
    id := "mandRefs", activation := .const true
    absClasses := [⟨"R", false, []⟩, ⟨"A", false, []⟩, ⟨"B", false, []⟩]
    absAttrs := [⟨"nameA", "A", .estring, true, false, true⟩]
    absRefs := [{ id := "cA", owner := "R", target := "A", isContainment := true, required := false, upperBoundOne := false },
                { id := "cB", owner := "R", target := "B", isContainment := true, required := false, upperBoundOne := false },
                reqABDecl, reqBADecl]
    productions := [⟨"P", "R", ["PB"], [], [], []⟩,
                    ⟨"PB", "B", [], [], [⟨"sBA", "reqBA", "A", [.id]⟩], []⟩]
    attachments := [entry]
    scopes := [⟨"scBA", "sBA", .global, "nameA"⟩]
    predefinedTerminals := [.id]
    addrReqs := [⟨"reqBA", .everyActiveSite, true⟩]
  }]

theorem mandatory_cross_refs_populated_in_counterexample :
    RealizableSchema mandatoryCrossRefLang.abs ∧
    analyzeProduct mandatoryCrossRefLang = .incompatible ∧
    ¬ SemanticCompatible mandatoryCrossRefLang ∧
    (∃ X : DomainModel, Admissible mandatoryCrossRefLang.abs X ∧
      X.objs.length ≤ modelBound mandatoryCrossRefLang.abs ∧
      ∃ u, IsRefContextFor mandatoryCrossRefLang.abs X "reqBA" u ∧
        u.refs "reqBA" ≠ [] ∧
        ∃ x ∈ X.objs, x.cls = "A" ∧ x.refs "reqAB" ≠ [] ∧
          ¬ ResolvesUniquelyAtSite mandatoryCrossRefLang.abs ⟨"sBA", "reqBA", "A", [.id]⟩ .global "nameA" X u x) := by
  have hflat : RealizableSchema mandatoryCrossRefLang.abs :=
    (checkRealizable_iff _).mp (by decide)
  have hsFrag : ExactSiteFragment mandatoryCrossRefLang ⟨"sBA", "reqBA", "A", [.id]⟩ :=
    ⟨hflat, ⟨reqBADecl, by decide, rfl, rfl, rfl⟩,
     fun sc hsc _ => by
       change sc ∈ [⟨"scBA", "sBA", .global, "nameA"⟩] at hsc
       rcases List.mem_singleton.mp hsc with rfl; rfl⟩
  have hnotAddr : ¬ SiteAddressed mandatoryCrossRefLang ⟨"sBA", "reqBA", "A", [.id]⟩ :=
    productSiteIncompat_refutes_siteAddressed mandatoryCrossRefLang (by decide)
      (rid := "reqBA") (by decide) (by decide)
  obtain ⟨X, hadm, hlen, u, hu, x, hx, hxCls, hnotRes⟩ :=
    bounded_site_counterexample mandatoryCrossRefLang ⟨"sBA", "reqBA", "A", [.id]⟩ hsFrag
      (sc := ⟨"scBA", "sBA", .global, "nameA"⟩) (by decide) rfl hnotAddr
  have hrefs := hadm.2.2.2.2.2.2.1
  have huCls : u.cls = "B" := by
    rcases hu with ⟨_, r, hr, hrid, _, huOwn⟩
    have hrEq : r = reqBADecl := ref_eq_of_id_eq mandatoryCrossRefLang.abs hflat.refs_ids_nodup
      hr (by decide) hrid
    subst r; exact (AbstractSyntax.conforms_iff_eq hflat.no_inheritance).mp huOwn
  have huReq : u.refs "reqBA" ≠ [] :=
    (hrefs u hu.1 reqBADecl (by decide) (mandatoryCrossRefLang.abs.conforms_of_eq huCls) rfl).1.1 rfl
  have hxReq : x.refs "reqAB" ≠ [] :=
    (hrefs x hx reqABDecl (by decide) (mandatoryCrossRefLang.abs.conforms_of_eq hxCls) rfl).1.1 rfl
  exact ⟨hflat, by decide, incompatible_sound _ (by decide),
    X, hadm, hlen, u, hu, huReq, x, hx, hxCls, hxReq, hnotRes⟩

/-- Adversarial Case 13: Optional naming attributes constrained by disjunctive invariants —
    a binary disjunction `a ∨ b` (`a ≠ b`) does NOT force `a` present on a single site (`.incompatible`),
    whereas a self-disjunction `a ∨ a` DOES force `a` present (`.compatible`). -/
private def disjOptionalLang (secondAttr : AttrId) : HybridLanguage :=
  composeModules [{
    id := "disjOpt", activation := .const true
    absClasses := [⟨"R", false, []⟩, ⟨"T", false, []⟩]
    absAttrs := [⟨"a", "T", .id, false, false, true⟩, ⟨"b", "T", .id, false, false, true⟩]
    absRefs := [{ id := "cT", owner := "R", target := "T", isContainment := true, required := false, upperBoundOne := false },
                { id := "r", owner := "R", target := "T", isContainment := false, required := false, upperBoundOne := true }]
    disjAttrInvs := [⟨"T", ["a", secondAttr]⟩]
    productions := [⟨"P", "R", [], [], [⟨"s", "r", "T", [.id]⟩], []⟩]
    attachments := [entry]
    scopes := [⟨"sc", "s", .global, "a"⟩]
    predefinedTerminals := [.id]
    addrReqs := [⟨"r", .everyActiveSite, true⟩]
  }]

theorem disjunctive_invariant_optional_naming_exact :
    analyzeProduct (disjOptionalLang "b") = .incompatible ∧
    ¬ SemanticCompatible (disjOptionalLang "b") ∧
    analyzeProduct (disjOptionalLang "a") = .compatible ∧
    SemanticCompatible (disjOptionalLang "a") :=
  ⟨by decide, incompatible_sound _ (by decide),
   by decide, compatible_sound _ (by decide) (by decide)⟩

/-- Adversarial Case 14: Two individually unique naming attributes (`keyA`, `keyB`)
    with exchanged values (`Alice`/`Bob` vs `Bob`/`Alice`) satisfy existential binding selection
    (`SiteAddressed`), yet fail set-valued combined resolution (`SiteAddressedUnion`). -/
private def swapSite : RefSite := ⟨"s", "r", "T", [.id]⟩
private def swapScA : ScopeBinding := ⟨"scA", "s", .global, "keyA"⟩
private def swapScB : ScopeBinding := ⟨"scB", "s", .global, "keyB"⟩

private def swapAbs : AbstractSyntax :=
  { classes := [⟨"R", false, []⟩, ⟨"T", false, []⟩]
    attrs := [⟨"keyA", "T", .id, true, false, true⟩,
              ⟨"keyB", "T", .id, true, false, true⟩]
    refs := [{ id := "children", owner := "R", target := "T", isContainment := true, required := false, upperBoundOne := false },
             { id := "r", owner := "R", target := "T", isContainment := false, required := false, upperBoundOne := true }]
    disjAttrInvs := [] }

private def swapLang : HybridLanguage :=
  composeModules [{
    id := "swapKeys", activation := .const true
    absClasses := swapAbs.classes
    absAttrs := swapAbs.attrs
    absRefs := swapAbs.refs
    productions := [⟨"P", "R", [], [], [swapSite], []⟩]
    attachments := [entry]
    scopes := [swapScA, swapScB]
    predefinedTerminals := [.id]
    addrReqs := [⟨"r", .everyActiveSite, true⟩]
  }]

private def aliceVal : SemVal := .idVal 1
private def bobVal : SemVal := .idVal 2

private def swapRoot : SemObj := ⟨0, "R", Option.none, fun _ => Option.none, fun _ => []⟩
private def swapObj1 : SemObj :=
  ⟨1, "T", some (0, "children"),
   fun k => if k = "keyA" then some aliceVal else if k = "keyB" then some bobVal else Option.none,
   fun _ => []⟩
private def swapObj2 : SemObj :=
  ⟨2, "T", some (0, "children"),
   fun k => if k = "keyA" then some bobVal else if k = "keyB" then some aliceVal else Option.none,
   fun _ => []⟩
private def swapModel : DomainModel := ⟨[swapRoot, swapObj1, swapObj2]⟩

private theorem swapModel_admissible : Admissible swapLang.abs swapModel := by
  have habs : swapLang.abs = swapAbs := by decide
  rw [habs]
  simp [Admissible, ClosedObjectGraph, swapAbs, swapModel, swapRoot, swapObj1, swapObj2,
    aliceVal, bobVal, inLexDomain, AbstractSyntax.conforms, RefMultiplicityOk]
  exact ⟨⟨id, by decide, by decide⟩, by grind, by grind⟩

/-- Why well-formedness requires the bindings of a site to agree: two bindings that each resolve
    every target uniquely can be ambiguous together. -/
theorem two_unique_bindings_union_ambiguous :
    ¬ WellFormed swapLang ∧
    RealizableSchema swapLang.abs ∧
    ¬ AtMostOneSiteBinding swapLang swapSite ∧
    SiteAddressed swapLang swapSite ∧
    ¬ SiteAddressedUnion swapLang swapSite := by
  refine ⟨by decide, (checkRealizable_iff _).mp (by decide), ?_, ?_, ?_⟩
  · intro huniq
    have heq : swapScA = swapScB := huniq swapScA (by decide) swapScB (by decide) rfl rfl
    revert heq; decide
  · exact siteDesignOk_implies_siteAddressed swapLang swapSite
      (productSiteDesignOk_implies_siteDesignOk swapLang swapSite (by decide))
  · rintro ⟨_, hfor⟩
    have hctx : IsRefContextFor swapLang.abs swapModel "r" swapRoot :=
      ⟨by simp [swapModel],
       { id := "r", owner := "R", target := "T", isContainment := false, required := false, upperBoundOne := true },
       by decide, rfl, rfl, rfl⟩
    obtain ⟨t, ht, sp, ⟨sc, hsc, _, hacc, v, hdec, hv1, _⟩, hunq⟩ :=
      hfor swapModel swapModel_admissible swapRoot hctx swapObj1 (by simp [swapModel]) rfl
    have htId : t = .id := List.mem_singleton.mp ht
    subst t
    change sc ∈ [swapScA, swapScB] at hsc
    simp only [List.mem_cons, List.not_mem_nil, or_false] at hsc
    rcases hsc with rfl | rfl
    · have hvAlice : v = aliceVal := Option.some.inj (by simpa [swapObj1, swapScA] using hv1.symm)
      subst v
      have hres2 : ResolvesViaAnyBinding swapLang swapSite .id swapRoot sp swapObj2 :=
        ⟨swapScB, by decide, rfl, hacc, aliceVal, hdec, by simp [swapObj2, swapScB], rfl⟩
      have h21 : (2 : Nat) = 1 := hunq swapObj2 (by simp [swapModel]) rfl hres2
      omega
    · have hvBob : v = bobVal := Option.some.inj (by simpa [swapObj1, swapScB] using hv1.symm)
      subst v
      have hres2 : ResolvesViaAnyBinding swapLang swapSite .id swapRoot sp swapObj2 :=
        ⟨swapScA, by decide, rfl, hacc, bobVal, hdec, by simp [swapObj2, swapScA], rfl⟩
      have h21 : (2 : Nat) = 1 := hunq swapObj2 (by simp [swapModel]) rfl hres2
      omega

/-! ### Multi-valued references (regression) -/

private def multiSchema (single : Bool) : AbstractSyntax :=
  ⟨[⟨"R", false, []⟩, ⟨"T", false, []⟩], [],
    [⟨"children", "R", "T", true, false, false⟩, ⟨"r", "R", "T", false, false, single⟩], []⟩

private def multiRoot : SemObj := ⟨0, "R", Option.none, fun _ => Option.none,
  fun k => if k = "r" then [1, 2] else []⟩
private def multiChild (id : Nat) : SemObj :=
  ⟨id, "T", some (0, "children"), fun _ => Option.none, fun _ => []⟩
private def multiModel : DomainModel := ⟨[multiRoot, multiChild 1, multiChild 2]⟩

/-- A multi-valued reference may store several typed targets. -/
theorem multiValued_two_targets_admissible : Admissible (multiSchema false) multiModel := by
  simp [Admissible, ClosedObjectGraph, multiSchema, multiModel, multiRoot, multiChild,
    AbstractSyntax.conforms, RefMultiplicityOk]
  exact ⟨⟨id, by decide, by decide⟩, fun _ _ h _ => h.symm⟩

/-- A single-valued reference storing two targets is rejected. -/
theorem singleValued_two_targets_rejected : ¬ Admissible (multiSchema true) multiModel := by
  intro h
  have hm := (h.2.2.2.2.2.2.1 multiRoot (by simp [multiModel])
    ⟨"r", "R", "T", false, false, true⟩ (by simp [multiSchema]) (by decide) rfl).1.2 rfl
  simp [multiRoot] at hm

/-! ### Opaque datatypes and integer names (regression) -/

/-- A language whose only textual reference resolves targets by an attribute of domain `d`. -/
private def namingDomainLang (d : LexDomain) (t : TerminalKind) : HybridLanguage :=
  composeModules [{
    id := "naming", activation := .const true
    absClasses := [⟨"R", false, []⟩, ⟨"T", false, []⟩]
    absAttrs := [⟨"key", "T", d, true, false, true⟩]
    absRefs := [{ id := "cT", owner := "R", target := "T", isContainment := true, required := false, upperBoundOne := false },
                { id := "r", owner := "R", target := "T", isContainment := false, required := false, upperBoundOne := true }]
    productions := [⟨"P", "R", [], [], [⟨"s", "r", "T", [t]⟩], []⟩]
    attachments := [entry]
    scopes := [⟨"sc", "s", .global, "key"⟩]
    predefinedTerminals := [t]
    addrReqs := [⟨"r", .everyActiveSite, true⟩]
  }]

/-- Naming by an opaque datatype is unsupported, never a proved incompatibility; naming by an
    integer is unsupported even when the terminal is `INT`; identifiers remain compatible. -/
theorem unsupported_naming_domains :
    analyzeProduct (namingDomainLang (.other "EBoolean") .id) = .unsupported ∧
    analyzeProduct (namingDomainLang .eint .eint) = .unsupported ∧
    analyzeProduct (namingDomainLang .id .id) = .compatible :=
  ⟨by decide, by decide, by decide⟩

/-- A key of an opaque datatype leaves the realizable fragment (finite datatypes cannot supply
    the distinct values the canonical witnesses use). -/
theorem opaque_key_not_realizable :
    checkRealizable (namingDomainLang (.other "EBoolean") .id).abs = false ∧
    checkRealizable (namingDomainLang .id .id).abs = true :=
  ⟨by decide, by decide⟩

/-! ### Nested containment (regression) -/

private def nestedRef (tgt : ClassId) : RefDecl :=
  { id := "r", owner := "R", target := tgt, isContainment := false, required := false, upperBoundOne := true }

/-- A language whose only textual reference `r` resolves instances of `tgt` by `name`. -/
private def nestedModule (classes : List ClassDecl) (tgt : ClassId) (key : Bool)
    (roles : List RefDecl) : LanguageModule :=
  { id := "nested", activation := .const true
    absClasses := classes
    absAttrs := [⟨"name", tgt, .id, true, false, key⟩]
    absRefs := roles ++ [nestedRef tgt]
    productions := [⟨"P", "R", [], [], [⟨"s", "r", tgt, [.id]⟩], []⟩]
    attachments := [entry]
    scopes := [⟨"sc", "s", .global, "name"⟩]
    predefinedTerminals := [.id]
    addrReqs := [⟨"r", .everyActiveSite, true⟩] }

/-- `R` contains `A [*]`, `A` contains `B [*]`; names of `B`. -/
private def nestedLang (key : Bool) : HybridLanguage :=
  composeModules [nestedModule [⟨"R", false, []⟩, ⟨"A", false, []⟩, ⟨"B", false, []⟩] "B" key
    [{ id := "as", owner := "R", target := "A", isContainment := true, required := false, upperBoundOne := false },
     { id := "bs", owner := "A", target := "B", isContainment := true, required := false, upperBoundOne := false }]]

/-- Nested containment: a non-key name of a doubly nested class is a proved incompatibility, a
    key is compatible. -/
theorem nested_containment_exact :
    RealizableSchema (nestedLang false).abs ∧
    analyzeProduct (nestedLang false) = .incompatible ∧
    ¬ SemanticCompatible (nestedLang false) ∧
    analyzeProduct (nestedLang true) = .compatible ∧
    SemanticCompatible (nestedLang true) :=
  ⟨(checkRealizable_iff _).mp (by decide), by decide,
   incompatible_sound _ (by decide), by decide, compatible_sound _ (by decide) (by decide)⟩

/-- `R.cfg [0..1] Cfg`, `Cfg.item [0..1] Item`; names of `Item`. -/
private def chainLang : HybridLanguage :=
  composeModules [nestedModule
    [⟨"R", false, []⟩, ⟨"Cfg", false, []⟩, ⟨"Item", false, []⟩] "Item" false
    [{ id := "cfg", owner := "R", target := "Cfg", isContainment := true, required := false, upperBoundOne := true },
     { id := "item", owner := "Cfg", target := "Item", isContainment := true, required := false, upperBoundOne := true }]]

/-- A class reached only through a chain of single-valued containments still has several
    instances (top-level objects), so a non-key name of it is a proved incompatibility. -/
theorem single_valued_chain_incompat :
    RealizableSchema chainLang.abs ∧
    analyzeProduct chainLang = .incompatible ∧
    ¬ SemanticCompatible chainLang :=
  ⟨(checkRealizable_iff _).mp (by decide), by decide, incompatible_sound _ (by decide)⟩

/-- `R.top [0..1] State`, `State.sub [0..1] State` (optional recursion); names of `State`. -/
private def recursiveLang (key : Bool) : HybridLanguage :=
  composeModules [nestedModule [⟨"R", false, []⟩, ⟨"State", false, []⟩] "State" key
    [{ id := "top", owner := "R", target := "State", isContainment := true, required := false, upperBoundOne := true },
     { id := "sub", owner := "State", target := "State", isContainment := true, required := false, upperBoundOne := true }]]

/-- Optional recursive containment is analyzed exactly: a non-key name is incompatible and a key
    compatible. -/
theorem optional_recursion_exact :
    RealizableSchema (recursiveLang false).abs ∧
    analyzeProduct (recursiveLang false) = .incompatible ∧
    ¬ SemanticCompatible (recursiveLang false) ∧
    analyzeProduct (recursiveLang true) = .compatible ∧
    SemanticCompatible (recursiveLang true) :=
  ⟨(checkRealizable_iff _).mp (by decide), by decide,
   incompatible_sound _ (by decide), by decide, compatible_sound _ (by decide) (by decide)⟩

/-- `R.as [*] A`, `A.b [1..1] B`, `B.a [1..1] A` (mandatory cycle); names of `A`. -/
private def mandCycleLang : HybridLanguage :=
  composeModules [nestedModule [⟨"R", false, []⟩, ⟨"A", false, []⟩, ⟨"B", false, []⟩] "A" false
    [{ id := "as", owner := "R", target := "A", isContainment := true, required := false, upperBoundOne := false },
     { id := "b", owner := "A", target := "B", isContainment := true, required := true, upperBoundOne := true },
     { id := "a", owner := "B", target := "A", isContainment := true, required := true, upperBoundOne := true }]]

/-- A mandatory containment cycle leaves the fragment (no finite model contains an `A`): the
    failed design condition is `.undetermined`, never a proved incompatibility. -/
theorem mandatory_cycle_outside_fragment :
    ¬ RealizableSchema mandCycleLang.abs ∧
    analyzeProduct mandCycleLang = .undetermined := by
  refine ⟨fun h => ?_, by decide⟩
  have hb := (checkRealizable_iff mandCycleLang.abs).mpr h
  revert hb; decide

/-! ## Reference edges (regression) -/

/-- Petri net: `Net.places [*] Place`, `Net.transitions [*] Transition`, and the
    non-containment `Transition.inPlaces [*] Place`, drawn as a reference edge from the
    transition node to the place node, labeled with the place name. -/
private def petriModule (edges : List RefEdgeMapping) : LanguageModule :=
  {id := "petri", activation := .const true
   absClasses := [⟨"Net", false, []⟩, ⟨"Place", false, []⟩, ⟨"Transition", false, []⟩]
   absAttrs := [⟨"name", "Place", .id, true, false, false⟩]
   absRefs := [⟨"places", "Net", "Place", true, false, false⟩,
     ⟨"transitions", "Net", "Transition", true, false, false⟩,
     ⟨"inPlaces", "Transition", "Place", false, false, false⟩]
   nodeMappings := [⟨"nPlace", "Place", "places", ["name"], "circle", true⟩,
     ⟨"nTrans", "Transition", "transitions", [], "box", true⟩]
   refEdgeMappings := edges
   tools := [⟨"tPlace", "nPlace", "Place", [("name", .id)], []⟩,
     ⟨"tTrans", "nTrans", "Transition", [], []⟩]
   repReqs := [⟨"Place", some "name"⟩, ⟨"Transition", Option.none⟩]
   constrReqs := [⟨"Place", .atLeastOne⟩, ⟨"Transition", .atLeastOne⟩]}

private def petriLang (edges : List RefEdgeMapping) : HybridLanguage :=
  composeModules [petriModule edges]

/-- Well formed: source `Transition` conforms to the owner, target `Place` to the target. -/
private def goodArc : RefEdgeMapping := ⟨"arc", "inPlaces", "nTrans", "nPlace", ["name"]⟩
/-- Ill formed: the source node shows `Place`, which does not conform to the owner `Transition`. -/
private def ownerMismatchArc : RefEdgeMapping := ⟨"arc", "inPlaces", "nPlace", "nPlace", []⟩

/-- Regression for reference edges: a well-formed reference edge keeps the language well formed
    and leaves the analysis outcome unchanged (it adds no capability fact), while an owner
    mismatch makes the language ill formed, so checked composition fails. -/
theorem refEdge_regression :
    WellFormed (petriLang []) ∧ WellFormed (petriLang [goodArc]) ∧
    analyzeProduct (petriLang [goodArc]) = analyzeProduct (petriLang []) ∧
    analyzeProduct (petriLang [goodArc]) = .compatible ∧
    CapEquiv (extractCap (petriLang [goodArc])) (extractCap (petriLang [])) ∧
    ¬ WellFormed (petriLang [ownerMismatchArc]) ∧
    composeChecked [petriModule [ownerMismatchArc]] = .failure .malformedLanguage :=
  ⟨by decide, by decide, analyzeProduct_withRefEdges (petriLang []) [goodArc], by decide,
   CapEquiv.refl _, by decide, by decide⟩

/-- Reference edges and their node mappings may come from different modules: the edge module
    alone is malformed (its target node mapping is absent), together with the node module it is
    well formed, and the symbolic family check agrees with checked product composition. -/
private def arcModule : LanguageModule :=
  {id := "arcs", activation := .var "Arcs", refEdgeMappings := [goodArc]}
private def placeNodeModule : LanguageModule :=
  {id := "placeNodes", activation := .var "PlaceNodes",
   nodeMappings := [⟨"nPlace", "Place", "places", ["name"], "circle", true⟩]}
private def petriBase : LanguageModule :=
  {petriModule [] with nodeMappings := [⟨"nTrans", "Transition", "transitions", [], "box", true⟩]
                       tools := [⟨"tTrans", "nTrans", "Transition", [], []⟩]
                       repReqs := [], constrReqs := []}
private def petriFamily : LanguageFamily :=
  ⟨⟨["Arcs", "PlaceNodes"], .const true⟩, [petriBase, arcModule, placeNodeModule]⟩

theorem refEdge_family_regression :
    evalCheckedFamily (liftFamily petriFamily) (fun f => f == "Arcs") = Option.none ∧
    evalCheckedFamily (liftFamily petriFamily) (fun _ => true) = some .compatible ∧
    evalCheckedFamily (liftFamily petriFamily) (fun f => f == "PlaceNodes") = some .compatible :=
  ⟨by decide, by decide, by decide⟩

/-! ## Attribute refinements narrow tool inputs (regression) -/

/-- Base of the running-example pattern: `Machine.states [*] State`, `State.name : EString`, a
    state node, and a creation tool whose input sets `name` from a string. -/
private def toolBase (inputDomain : LexDomain) : LanguageModule :=
  {id := "base", activation := .const true
   absClasses := [⟨"Machine", false, []⟩, ⟨"State", false, []⟩]
   absAttrs := [⟨"name", "State", .estring, true, false, true⟩]
   absRefs := [⟨"states", "Machine", "State", true, false, false⟩]
   nodeMappings := [⟨"state_node", "State", "states", ["name"], "circle", true⟩]
   tools := [⟨"create_state", "state_node", "State", [("name", inputDomain)], []⟩]}

/-- Feature `IdentifierNames` restricts `State.name` to identifiers. -/
private def identifierNames : LanguageModule :=
  {id := "identifierNames", activation := .var "IdentifierNames",
   attrDomainRefinements := [("name", .id)]}

private def toolFamily : LanguageFamily :=
  ⟨⟨["IdentifierNames"], .const true⟩, [toolBase .estring, identifierNames]⟩

/-- A refinement of `State.name` to `ID` also narrows the string input of the tool that sets it,
    so both products of the family are well formed (the tool input domain equals the attribute
    domain with and without the refinement), and the symbolic check reports no composition
    conflict in either configuration. -/
theorem toolInit_refinement_wellFormed :
    WellFormed (deriveProductDirect toolFamily (fun _ => true)) ∧
    (deriveProductDirect toolFamily (fun _ => true)).graph.tools.map (·.inits) = [[("name", .id)]] ∧
    WellFormed (deriveProductDirect toolFamily (fun _ => false)) ∧
    (deriveProductDirect toolFamily (fun _ => false)).graph.tools.map (·.inits) =
      [[("name", .estring)]] ∧
    evalBExpr (compositionConflict (liftFamily toolFamily)) (fun _ => true) = false ∧
    evalBExpr (compositionConflict (liftFamily toolFamily)) (fun _ => false) = false :=
  ⟨by decide, by decide, by decide, by decide, by decide, by decide⟩

/-- Without a refinement, a tool input whose domain differs from the attribute domain is still
    ill formed: checked composition fails and the symbolic check reports the conflict. -/
theorem toolInit_unrefined_mismatch_malformed :
    ¬ WellFormed (composeModules [toolBase .id]) ∧
    composeChecked [toolBase .id] = .failure .malformedLanguage ∧
    evalBExpr (compositionConflict (liftModules [toolBase .id])) (fun _ => true) = true :=
  ⟨by decide, by decide, by decide⟩

/-! ## Identity conflicts are per configuration (regression) -/

/-- Base of a family with two mutually exclusive textual variants of transitions. -/
private def exclBase : LanguageModule :=
  {id := "base", activation := .const true
   absClasses := [⟨"State", false, []⟩, ⟨"Transition", false, []⟩]
   absAttrs := [⟨"name", "State", .id, true, false, true⟩]
   absRefs := [⟨"target", "Transition", "State", false, true, true⟩]
   predefinedTerminals := [.id]}

/-- A textual variant of transitions under feature `f`: every variant declares the production
    `Transition`, its site, its document attachment, and its scope binding with the same
    identities, and differs only in its keyword. -/
private def exclText (f : FeatureId) (kw : String) : LanguageModule :=
  {id := "text" ++ f, activation := .var f
   productions := [⟨"Transition", "Transition", [], [], [⟨"Transition.target", "target", "State", [.id]⟩], [kw]⟩]
   attachments := [⟨"transitions", "Transition", "Transition", "", true⟩]
   scopes := [⟨"Transition.target.scope", "Transition.target", .global, "name"⟩]}

private def exclusiveFamily : LanguageFamily :=
  ⟨⟨["A", "B"], .not (.and (.var "A") (.var "B"))⟩,
    [exclBase, exclText "A" "->", exclText "B" "to"]⟩

/-- Two declarations with the same identity in mutually exclusive modules are well formed:
    declaration identities must be distinct only within each configuration (`declarationGroups`
    per product, `distinctIds` per configuration symbolically). Every valid configuration composes
    a well-formed product; selecting both variants (an invalid configuration) duplicates the
    identities, so the product is ill formed and the symbolic check reports a composition
    failure. -/
theorem exclusive_duplicate_ids_wellFormed :
    (∀ c, ValidConfig exclusiveFamily.fm c → WellFormed (deriveProductDirect exclusiveFamily c)) ∧
    ¬ WellFormed (deriveProductDirect exclusiveFamily (fun _ => true)) ∧
    evalCheckedFamily (liftFamily exclusiveFamily) (fun f => f == "A") = some .compatible ∧
    evalCheckedFamily (liftFamily exclusiveFamily) (fun f => f == "B") = some .compatible ∧
    evalCheckedFamily (liftFamily exclusiveFamily) (fun _ => true) = Option.none := by
  refine ⟨fun c hc => ?_, by decide, by decide, by decide, by decide⟩
  obtain ⟨_, _, hc⟩ := hc
  simp only [exclusiveFamily, evalBExpr, Bool.not_eq_true', Bool.and_eq_false_iff] at hc
  unfold deriveProductDirect
  have act : ∀ f kw, moduleActive (exclText f kw) c = c f := fun _ _ => rfl
  have actBase : moduleActive exclBase c = true := rfl
  cases hA : c "A" <;> cases hB : c "B"
  · have h : exclusiveFamily.modules.filter (fun m => moduleActive m c) = [exclBase] := by
      simp [exclusiveFamily, act, actBase, hA, hB]
    rw [h]; decide
  · have h : exclusiveFamily.modules.filter (fun m => moduleActive m c) =
        [exclBase, exclText "B" "to"] := by
      simp [exclusiveFamily, act, actBase, hA, hB]
    rw [h]; decide
  · have h : exclusiveFamily.modules.filter (fun m => moduleActive m c) =
        [exclBase, exclText "A" "->"] := by
      simp [exclusiveFamily, act, actBase, hA, hB]
    rw [h]; decide
  · simp [hA, hB] at hc

end HybridPLCore
