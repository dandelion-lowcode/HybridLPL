/-
  HybridPLCore.Specialization: Specialization of a 150% LiftedLanguage under
  a configuration c, and the correspondence between specialization and direct composition
  (used for the paper's Theorem 1).
-/
import HybridPLCore.Composition
import HybridPLCore.Lifted

namespace HybridPLCore

def filterGuarded {α : Type} (xs : List (Guarded α)) (c : Config) : List α :=
  (xs.filter (fun p => evalBExpr p.1 c)).map Prod.snd

def specializeLifted (L : LiftedLanguage) (c : Config) : HybridLanguage :=
  let siteRefs := filterGuarded L.siteTermRefinements c
  let attrRefs := filterGuarded L.attrDomainRefinements c
  { abs :=
      { classes := filterGuarded L.classes c
        attrs := (filterGuarded L.attrs c).map (applyAttrRefinements attrRefs)
        disjAttrInvs := filterGuarded L.disjAttrInvs c
        refs := filterGuarded L.refs c }
    graph :=
      { nodeMappings := filterGuarded L.nodeMappings c
        edgeMappings := filterGuarded L.edgeMappings c
        tools := (filterGuarded L.tools c).map (applyToolRefinements attrRefs)
        refEdgeMappings := filterGuarded L.refEdgeMappings c }
    text :=
      { predefinedTerminals := filterGuarded L.predefinedTerminals c
        productions := (filterGuarded L.productions c).map (applySiteRefinements siteRefs) }
    integ :=
      { attachments := filterGuarded L.attachments c
        scopes := filterGuarded L.scopes c }
    intents :=
      { repReqs := filterGuarded L.repReqs c
        constrReqs := filterGuarded L.constrReqs c
        addrReqs := filterGuarded L.addrReqs c
        internalAttrs := filterGuarded L.internalAttrs c } }

theorem filterGuarded_flatMap {α : Type}
    (ms : List LanguageModule) (f : LanguageModule → List α) (c : Config) :
    filterGuarded (ms.flatMap fun m => (f m).map (fun x => (m.activation, x))) c =
      (ms.filter (fun m => moduleActive m c)).flatMap f := by
  induction ms with
  | nil => simp [filterGuarded]
  | cons m rest ih =>
    simp only [List.flatMap_cons, filterGuarded, List.filter_append, List.map_append] at ih ⊢
    by_cases hact : evalBExpr m.activation c = true
    · have hm : moduleActive m c = true := hact
      simp only [List.filter_cons, hm, ↓reduceIte, List.flatMap_cons]
      have hfm : ((f m).map (fun x => (m.activation, x))).filter (fun p => evalBExpr p.1 c) =
          (f m).map (fun x => (m.activation, x)) := by
        induction (f m) with
        | nil => rfl
        | cons y ys ihy => simp [hact, ihy]
      have hm2 : (((f m).map (fun x => (m.activation, x))).filter (fun p => evalBExpr p.1 c)).map Prod.snd = f m := by
        rw [hfm, List.map_map]
        induction (f m) with
        | nil => rfl
        | cons y ys ihy => simp [ihy]
      rw [hm2]
      exact congrArg (f m ++ ·) ih
    · have hm : moduleActive m c = false := Bool.eq_false_iff.mpr hact
      have hact_f : evalBExpr m.activation c = false := hm
      simp only [List.filter_cons, hm, Bool.false_eq_true, ↓reduceIte]
      have hfm : ((f m).map (fun x => (m.activation, x))).filter (fun p => evalBExpr p.1 c) = [] := by
        induction (f m) with
        | nil => rfl
        | cons y ys ihy => simp [hact_f, ihy]
      rw [hfm]
      simpa using ih

private theorem provides_iff (ps : List (Guarded String)) (k : String) (c : Config) :
    evalBExpr (bOrList (ps.filterMap fun (g,i) => if i = k then some g else none)) c = true ↔
      k ∈ filterGuarded ps c := by
  rw [evalBExpr_bOrList]
  simp only [filterGuarded, List.mem_filterMap, List.mem_map, List.mem_filter]
  constructor
  · rintro ⟨g, ⟨⟨h,i⟩, hm, he⟩, hg⟩
    have hik : i = k := by
      by_cases h : i = k
      · exact h
      · simp [h] at he
    have hhg : h = g := by
      have hs := he
      simp [hik] at hs
      exact hs
    subst h
    exact ⟨(g, i), ⟨hm, hg⟩, hik⟩
  · rintro ⟨⟨g,i⟩, ⟨hm,hg⟩, hik⟩
    exact ⟨g, ⟨(g,i), hm, by simpa using hik⟩, hg⟩

private theorem filterGuarded_cons {α : Type} (x : Guarded α)
    (xs : List (Guarded α)) (c : Config) :
    filterGuarded (x :: xs) c =
      (if evalBExpr x.1 c = true then [x.2] else []) ++ filterGuarded xs c := by
  by_cases h : evalBExpr x.1 c = true <;> simp [filterGuarded, h]

private theorem optional_spec {α : Type} (ps : List (Guarded String))
    (rs : List (Guarded (String × α))) (c : Config) :
    filterGuarded (guardOptional ps rs) c =
      (filterGuarded rs c).filter (fun r => r.1 ∈ filterGuarded ps c) := by
  induction rs with
  | nil => rfl
  | cons x xs ih =>
    obtain ⟨g,r⟩ := x
    have hprov :
        evalBExpr (bOrList (ps.filterMap fun (h,k) => if k = r.1 then some h else none)) c =
          decide (r.1 ∈ filterGuarded ps c) := by
      by_cases hp : r.1 ∈ filterGuarded ps c
      · have he := (provides_iff ps r.1 c).mpr hp
        simp [he, hp]
      · have he : evalBExpr
            (bOrList (ps.filterMap fun (h,k) => if k = r.1 then some h else none)) c = false := by
          cases h : evalBExpr
            (bOrList (ps.filterMap fun (h,k) => if k = r.1 then some h else none)) c with
          | false => rfl
          | true => exact (hp ((provides_iff ps r.1 c).mp h)).elim
        simp [he, hp]
    change filterGuarded
      ((BExpr.and g (bOrList (ps.filterMap fun (h,k) =>
        if k = r.1 then some h else none)), r) :: guardOptional ps xs) c =
      (filterGuarded ((g, r) :: xs) c).filter (fun r => r.1 ∈ filterGuarded ps c)
    rw [filterGuarded_cons, filterGuarded_cons, ih]
    simp only [List.filter_append]
    by_cases hg : evalBExpr g c = true <;> by_cases hp : r.1 ∈ filterGuarded ps c <;>
      simp [evalBExpr, hg, hp, hprov]

theorem liftRefs_spec {α : Type} (ms : List LanguageModule) (ids : LanguageModule → List String)
    (req opt : LanguageModule → List (String × α)) (c : Config) :
    filterGuarded (liftRefs ms ids req opt) c = effectiveRefs (ms.filter (fun m => moduleActive m c)) ids req opt := by
  have append {β : Type} (xs ys : List (Guarded β)) :
      filterGuarded (xs ++ ys) c = filterGuarded xs c ++ filterGuarded ys c := by
    simp [filterGuarded]
  simp only [liftRefs, effectiveRefs, append, optional_spec, tagContributions, filterGuarded_flatMap]

/--
  Composition correspondence (unchecked; `specialize_checked_eq_direct` lifts it to checked
  composition for the paper's Theorem 1):
  Lifting a LanguageFamily to a 150% LiftedLanguage and specializing it under any
  configuration c produces the exact same HybridLanguage as direct module composition.
-/
theorem specialize_lift_eq_deriveDirect (fam : LanguageFamily) (c : Config) :
    specializeLifted (liftFamily fam) c = deriveProductDirect fam c := by
  simp only [specializeLifted, liftFamily, liftModules, deriveProductDirect, composeModules]
  simp only [filterGuarded_flatMap, liftRefs_spec, effectiveAttrs, effectiveSites]

end HybridPLCore
