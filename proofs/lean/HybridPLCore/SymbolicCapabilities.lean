/-
  HybridPLCore.SymbolicCapabilities: Guarded capability extraction layer on
  `LiftedLanguage` and exact specialization correspondence theorems with
  reachability-aware product capabilities.
-/
import HybridPLCore.GuardedCollections
import HybridPLCore.Reachability
import HybridPLCore.Capabilities
import HybridPLCore.Initialization

namespace HybridPLCore

def applySiteRefinementsToSite (refs : List (SiteId × List TerminalKind)) (s : RefSite) : RefSite :=
  match refs.find? (fun r => r.1 == s.id) with
  | some (_, ts) => { s with terminals := ts }
  | none => s

@[simp] theorem applySiteRefinementsToSite_id (refs : List (SiteId × List TerminalKind)) (s : RefSite) :
    (applySiteRefinementsToSite refs s).id = s.id := by
  simp only [applySiteRefinementsToSite]
  cases refs.find? (fun r => r.1 == s.id) <;> rfl

@[simp] theorem applySiteRefinementsToSite_ref (refs : List (SiteId × List TerminalKind)) (s : RefSite) :
    (applySiteRefinementsToSite refs s).ref = s.ref := by
  simp only [applySiteRefinementsToSite]
  cases refs.find? (fun r => r.1 == s.id) <;> rfl

@[simp] theorem applySiteRefinementsToSite_targetClass (refs : List (SiteId × List TerminalKind)) (s : RefSite) :
    (applySiteRefinementsToSite refs s).targetClass = s.targetClass := by
  simp only [applySiteRefinementsToSite]
  cases refs.find? (fun r => r.1 == s.id) <;> rfl

@[simp] theorem applyAttrRefinements_id (refs : List (AttrId × LexDomain)) (a : AttrDecl) :
    (applyAttrRefinements refs a).id = a.id := by
  simp only [applyAttrRefinements]
  cases refs.find? (fun r => r.1 == a.id) <;> rfl

@[simp] theorem applyAttrRefinements_owner (refs : List (AttrId × LexDomain)) (a : AttrDecl) :
    (applyAttrRefinements refs a).owner = a.owner := by
  simp only [applyAttrRefinements]
  cases refs.find? (fun r => r.1 == a.id) <;> rfl

@[simp] theorem applyAttrRefinements_required (refs : List (AttrId × LexDomain)) (a : AttrDecl) :
    (applyAttrRefinements refs a).required = a.required := by
  simp only [applyAttrRefinements]
  cases refs.find? (fun r => r.1 == a.id) <;> rfl

@[simp] theorem applyAttrRefinements_hasDefault (refs : List (AttrId × LexDomain)) (a : AttrDecl) :
    (applyAttrRefinements refs a).hasDefault = a.hasDefault := by
  simp only [applyAttrRefinements]
  cases refs.find? (fun r => r.1 == a.id) <;> rfl

@[simp] theorem applyAttrRefinements_isUnique (refs : List (AttrId × LexDomain)) (a : AttrDecl) :
    (applyAttrRefinements refs a).isUnique = a.isUnique := by
  simp only [applyAttrRefinements]
  cases refs.find? (fun r => r.1 == a.id) <;> rfl

@[simp] theorem applyInitRefinements_fst (refs : List (AttrId × LexDomain)) (i : AttrId × LexDomain) :
    (applyInitRefinements refs i).1 = i.1 := by
  simp only [applyInitRefinements]
  cases refs.find? (fun r => r.1 == i.1) <;> rfl

@[simp] theorem applyToolRefinements_id (refs : List (AttrId × LexDomain)) (t : CreateTool) :
    (applyToolRefinements refs t).id = t.id := rfl

@[simp] theorem applyToolRefinements_mappingId (refs : List (AttrId × LexDomain)) (t : CreateTool) :
    (applyToolRefinements refs t).mappingId = t.mappingId := rfl

@[simp] theorem applyToolRefinements_domainClass (refs : List (AttrId × LexDomain)) (t : CreateTool) :
    (applyToolRefinements refs t).domainClass = t.domainClass := rfl

@[simp] theorem applyToolRefinements_refInits (refs : List (AttrId × LexDomain)) (t : CreateTool) :
    (applyToolRefinements refs t).refInits = t.refInits := rfl

theorem applyToolRefinements_inits (refs : List (AttrId × LexDomain)) (t : CreateTool) :
    (applyToolRefinements refs t).inits = t.inits.map (applyInitRefinements refs) := rfl

@[simp] theorem applyToolRefinements_initAttrs (refs : List (AttrId × LexDomain)) (t : CreateTool) :
    (applyToolRefinements refs t).inits.map Prod.fst = t.inits.map Prod.fst := by
  simp [applyToolRefinements_inits, List.map_map, Function.comp_def]

@[simp] theorem applySiteRefinements_id (refs : List (SiteId × List TerminalKind)) (p : Production) :
    (applySiteRefinements refs p).id = p.id := rfl

@[simp] theorem applySiteRefinements_semanticType (refs : List (SiteId × List TerminalKind)) (p : Production) :
    (applySiteRefinements refs p).semanticType = p.semanticType := rfl

@[simp] theorem applySiteRefinements_assigns (refs : List (SiteId × List TerminalKind)) (p : Production) :
    (applySiteRefinements refs p).assigns = p.assigns := rfl

@[simp] theorem applySiteRefinements_calls (refs : List (SiteId × List TerminalKind)) (p : Production) :
    (applySiteRefinements refs p).calls = p.calls := rfl

theorem applySiteRefinements_sites (refs : List (SiteId × List TerminalKind)) (p : Production) :
    (applySiteRefinements refs p).sites = p.sites.map (applySiteRefinementsToSite refs) := rfl

def toolCapOf (t : CreateTool) : ToolCapSummary :=
  { toolId := t.id
    domainClass := t.domainClass
    initAttrs := t.inits.map Prod.fst
    initRefs := t.refInits
    graphical := true }

def prodCapOf (p : Production) : ToolCapSummary :=
  { toolId := p.id
    domainClass := p.semanticType
    initAttrs := p.assigns.map (·.attr)
    initRefs := p.sites.map (·.ref) }

@[simp] theorem prodCapOf_applySiteRefinements (refs : List (SiteId × List TerminalKind)) (p : Production) :
    prodCapOf (applySiteRefinements refs p) = prodCapOf p := by
  simp only [prodCapOf, applySiteRefinements_id, applySiteRefinements_semanticType,
    applySiteRefinements_assigns, applySiteRefinements_sites, List.map_map]
  congr 1
  exact List.map_congr_left (fun s _ => applySiteRefinementsToSite_ref refs s)

@[simp] theorem toolCapOf_applyToolRefinements (refs : List (AttrId × LexDomain)) (t : CreateTool) :
    toolCapOf (applyToolRefinements refs t) = toolCapOf t := by
  simp only [toolCapOf, applyToolRefinements_id, applyToolRefinements_domainClass,
    applyToolRefinements_initAttrs, applyToolRefinements_refInits]

/-- Reachability-aware product capability extraction. -/
def prodReachableProds (L : HybridLanguage) : List Production :=
  L.text.productions.filter (fun p => p.id ∈ prodReachable L)

def prodReachableClassReps (L : HybridLanguage) : List ClassId :=
  L.graph.nodeMappings.map (·.domainClass) ++
  L.graph.edgeMappings.map (·.domainClass) ++
  (prodReachableProds L).map (·.semanticType)

def prodReachableAttrReps (L : HybridLanguage) : List AttrId :=
  L.graph.nodeMappings.flatMap (·.labels) ++
  L.graph.edgeMappings.flatMap (·.labels) ++
  (prodReachableProds L).flatMap (fun p => p.assigns.map (·.attr))

def prodReachableConstructors (L : HybridLanguage) : List ToolCapSummary :=
  L.graph.tools.map toolCapOf ++ (prodReachableProds L).map prodCapOf

def prodActiveSitesForRef (L : HybridLanguage) (rid : RefId) : List RefSite :=
  (prodReachableProds L).flatMap (fun p => p.sites.filter (fun s => s.ref == rid))

/-- Symbolic guarded capability extraction on LiftedLanguage. -/
def symReachableProds (L : LiftedLanguage) : List (Guarded Production) :=
  L.productions.map (fun (g, p) => (BExpr.and g (symReachable L p.id), p))

def symReachableClassReps (L : LiftedLanguage) : List (Guarded ClassId) :=
  guardAppend
    (guardAppend (guardMap (·.domainClass) L.nodeMappings) (guardMap (·.domainClass) L.edgeMappings))
    (guardMap (·.semanticType) (symReachableProds L))

def symReachableAttrReps (L : LiftedLanguage) : List (Guarded AttrId) :=
  guardAppend
    (guardAppend
      (guardFlatMap (fun nm => nm.labels.map (fun a => (.const true, a))) L.nodeMappings)
      (guardFlatMap (fun em => em.labels.map (fun a => (.const true, a))) L.edgeMappings))
    (guardFlatMap (fun p => p.assigns.map (fun aa => (.const true, aa.attr))) (symReachableProds L))

def symReachableConstructors (L : LiftedLanguage) : List (Guarded ToolCapSummary) :=
  guardAppend (guardMap toolCapOf L.tools) (guardMap prodCapOf (symReachableProds L))

/-- Symbolic class conformance over the guarded class declarations. -/
def symConforms (L : LiftedLanguage) (c d : ClassId) : BExpr :=
  .or (.const (c == d)) (symAny L.classes fun k => .const (k.id == c && k.supers.any (· == d)))

/-- Symbolic `AbstractSyntax.meets`. -/
def symMeets (L : LiftedLanguage) (c d : ClassId) : BExpr :=
  .or (.const (c == d)) (symAny L.classes fun k => .and (symConforms L k.id c) (symConforms L k.id d))

@[simp] theorem eval_symConforms (L : LiftedLanguage) (c d : ClassId) (cfg : Config) :
    evalBExpr (symConforms L c d) cfg = (specializeLifted L cfg).abs.conforms c d := by
  simp [symConforms, AbstractSyntax.conforms, evalBExpr, eval_symAny, specializeLifted]

@[simp] theorem eval_symMeets (L : LiftedLanguage) (c d : ClassId) (cfg : Config) :
    evalBExpr (symMeets L c d) cfg = (specializeLifted L cfg).abs.meets c d := by
  simp only [symMeets, AbstractSyntax.meets, evalBExpr, eval_symAny, eval_symConforms]
  rfl

/-- Symbolic `AbstractSyntax.inherits`. -/
def symInherits (L : LiftedLanguage) (c d : ClassId) : BExpr :=
  symAll L.classes fun k => .or (.not (symConforms L k.id c)) (symConforms L k.id d)

@[simp] theorem eval_symInherits (L : LiftedLanguage) (c d : ClassId) (cfg : Config) :
    evalBExpr (symInherits L c d) cfg = (specializeLifted L cfg).abs.inherits c d := by
  simp only [symInherits, AbstractSyntax.inherits, evalBExpr, eval_symAll, eval_symConforms]
  rfl

/-- Strengthen each guard with a formula of its element. -/
def guardRefine {α : Type} (φ : α → BExpr) (xs : List (Guarded α)) : List (Guarded α) :=
  xs.map fun (g, x) => (.and g (φ x), x)

theorem filterGuarded_guardRefine {α : Type} (φ : α → BExpr) (xs : List (Guarded α)) (c : Config) :
    filterGuarded (guardRefine φ xs) c = (filterGuarded xs c).filter (fun x => evalBExpr (φ x) c) := by
  induction xs with
  | nil => rfl
  | cons x xs ih =>
    obtain ⟨g, a⟩ := x
    simp only [guardRefine, List.map_cons] at ih ⊢
    rw [filterGuarded_cons, filterGuarded_cons, ih]
    cases hg : evalBExpr g c <;> cases hp : evalBExpr (φ a) c <;>
      simp [evalBExpr, hg, hp]

/-- Mandatory attributes of `cls`, declared or inherited, guarded by presence and conformance. -/
def symMandAttrs (L : LiftedLanguage) (cls : ClassId) : List (Guarded AttrId) :=
  guardMap (·.id) (guardRefine (fun a => symConforms L cls a.owner)
    (guardFilter (fun a => a.required && !a.hasDefault) L.attrs))

/-- Mandatory references of `cls`, declared or inherited, guarded by presence and conformance. -/
def symMandRefs (L : LiftedLanguage) (cls : ClassId) : List (Guarded RefId) :=
  guardMap (·.id) (guardRefine (fun r => symConforms L cls r.owner)
    (guardFilter (fun r => !r.isContainment && r.required) L.refs))

def symActiveSitesForRef (L : LiftedLanguage) (rid : RefId) : List (Guarded RefSite) :=
  guardFlatMap (fun p => (p.sites.filter (fun s => s.ref == rid)).map (fun s => (.const true, s)))
    (symReachableProds L)

private theorem filterGuarded_symReachableProds_aux (L : LiftedLanguage) (c : Config)
    (xs : List (Guarded Production))
    (hsub : ∀ gp ∈ xs, gp ∈ L.productions) :
    (filterGuarded (xs.map (fun (g, p) => (BExpr.and g (symReachable L p.id), p))) c).map
      (applySiteRefinements (filterGuarded L.siteTermRefinements c)) =
    ((filterGuarded xs c).map (applySiteRefinements (filterGuarded L.siteTermRefinements c))).filter
      (fun p => p.id ∈ prodReachable (specializeLifted L c)) := by
  induction xs with
  | nil => rfl
  | cons gp rest ih =>
    rcases gp with ⟨g, p⟩
    have ih' := ih (fun x hx => hsub x (List.mem_cons_of_mem (g, p) hx))
    change (filterGuarded ((BExpr.and g (symReachable L p.id), p) ::
        rest.map (fun (g, p) => (BExpr.and g (symReachable L p.id), p))) c).map
        (applySiteRefinements (filterGuarded L.siteTermRefinements c)) = _
    rw [filterGuarded_cons, filterGuarded_cons]
    by_cases hg : evalBExpr g c = true
    · have hp_fg : p ∈ filterGuarded L.productions c := by
        simp only [filterGuarded, List.mem_map, List.mem_filter]
        exact ⟨(g, p), ⟨hsub (g, p) List.mem_cons_self, hg⟩, rfl⟩
      have hlen : (specializeLifted L c).text.productions.length ≤ L.productions.length := by
        simp only [specializeLifted, filterGuarded, List.length_map]
        exact List.length_filter_le _ _
      have hp' : applySiteRefinements (filterGuarded L.siteTermRefinements c) p ∈
          (specializeLifted L c).text.productions := by
        simp only [specializeLifted, List.mem_map]
        exact ⟨p, hp_fg, rfl⟩
      have heq := (eval_symReachable_iff_prodReachableBound L c p.id).trans
        (mem_prodReachableBound_iff_prodReachable L.productions.length (specializeLifted L c) hlen
          (applySiteRefinements (filterGuarded L.siteTermRefinements c) p) hp')
      by_cases hr : evalBExpr (symReachable L p.id) c = true
      · have hrp : (applySiteRefinements (filterGuarded L.siteTermRefinements c) p).id ∈
            prodReachable (specializeLifted L c) := heq.mp hr
        simp only [evalBExpr, hg, hr, Bool.and_true, ↓reduceIte, List.map_cons]
        rw [List.filter_cons_of_pos (p := fun p : Production => decide (p.id ∈ prodReachable (specializeLifted L c))) (decide_eq_true hrp)]
        exact congrArg (_ :: ·) ih'
      · have hrpf : ¬ ((applySiteRefinements (filterGuarded L.siteTermRefinements c) p).id ∈
            prodReachable (specializeLifted L c)) := fun h => hr (heq.mpr h)
        have hrf : evalBExpr (symReachable L p.id) c = false := Bool.eq_false_iff.mpr hr
        simp only [evalBExpr, hg, hrf, Bool.and_false, ↓reduceIte, List.map_cons]
        rw [List.filter_cons_of_neg (p := fun p : Production => decide (p.id ∈ prodReachable (specializeLifted L c))) (fun h => hrpf (of_decide_eq_true h))]
        exact ih'
    · have hgf : evalBExpr g c = false := Bool.eq_false_iff.mpr hg
      simp only [evalBExpr, hgf, Bool.false_and]
      exact ih'

theorem filterGuarded_symReachableProds (L : LiftedLanguage) (c : Config) :
    (filterGuarded (symReachableProds L) c).map
      (applySiteRefinements (filterGuarded L.siteTermRefinements c)) =
    prodReachableProds (specializeLifted L c) :=
  filterGuarded_symReachableProds_aux L c L.productions (fun _ h => h)

theorem filterGuarded_symReachableClassReps (L : LiftedLanguage) (c : Config) :
    filterGuarded (symReachableClassReps L) c = prodReachableClassReps (specializeLifted L c) := by
  simp only [symReachableClassReps, prodReachableClassReps, filterGuarded_guardAppend,
    filterGuarded_guardMap, specializeLifted]
  have hprods : (filterGuarded (symReachableProds L) c).map (·.semanticType) =
      (prodReachableProds (specializeLifted L c)).map (·.semanticType) := by
    rw [← filterGuarded_symReachableProds L c, List.map_map]
    rfl
  simp only [specializeLifted] at hprods
  exact congrArg (_ ++ ·) hprods

private theorem filterGuarded_const_true_map {α : Type} (xs : List α) (c : Config) :
    filterGuarded (xs.map (fun x => (BExpr.const true, x))) c = xs := by
  induction xs with
  | nil => rfl
  | cons x rest ih => simp [filterGuarded_cons, evalBExpr, ih]

theorem filterGuarded_symReachableAttrReps (L : LiftedLanguage) (c : Config) :
    filterGuarded (symReachableAttrReps L) c = prodReachableAttrReps (specializeLifted L c) := by
  simp only [symReachableAttrReps, prodReachableAttrReps, filterGuarded_guardAppend,
    filterGuarded_guardFlatMap, filterGuarded_const_true_map, specializeLifted]
  have hfn3 : (fun p : Production => filterGuarded (p.assigns.map (fun aa => (BExpr.const true, aa.attr))) c) =
      (fun p => p.assigns.map (·.attr)) := by
    funext p
    have : p.assigns.map (fun aa => (BExpr.const true, aa.attr)) =
        (p.assigns.map (·.attr)).map (fun a => (BExpr.const true, a)) := by
      simp [List.map_map]
    rw [this, filterGuarded_const_true_map]
  rw [hfn3]
  have hprods : (filterGuarded (symReachableProds L) c).flatMap (fun p => p.assigns.map (·.attr)) =
      (prodReachableProds (specializeLifted L c)).flatMap (fun p => p.assigns.map (·.attr)) := by
    rw [← filterGuarded_symReachableProds L c, List.flatMap_map]
    rfl
  simp only [specializeLifted] at hprods
  exact congrArg (_ ++ ·) hprods

theorem filterGuarded_symReachableConstructors (L : LiftedLanguage) (c : Config) :
    filterGuarded (symReachableConstructors L) c =
      prodReachableConstructors (specializeLifted L c) := by
  simp only [symReachableConstructors, prodReachableConstructors, filterGuarded_guardAppend,
    filterGuarded_guardMap, specializeLifted]
  have hprods : (filterGuarded (symReachableProds L) c).map prodCapOf =
      (prodReachableProds (specializeLifted L c)).map prodCapOf := by
    rw [← filterGuarded_symReachableProds L c, List.map_map]
    congr 1; funext p; exact (prodCapOf_applySiteRefinements _ p).symm
  simp only [specializeLifted] at hprods
  rw [List.map_map]
  have htools : toolCapOf ∘ applyToolRefinements (filterGuarded L.attrDomainRefinements c) = toolCapOf :=
    funext fun t => toolCapOf_applyToolRefinements _ t
  rw [htools]
  exact congrArg (_ ++ ·) hprods

theorem filterGuarded_symMandAttrs (L : LiftedLanguage) (cls : ClassId) (c : Config) :
    filterGuarded (symMandAttrs L cls) c = mandAttrsOf (specializeLifted L c).abs cls := by
  simp only [symMandAttrs, filterGuarded_guardMap, filterGuarded_guardRefine,
    filterGuarded_guardFilter, eval_symConforms, List.filter_filter]
  simp only [mandAttrsOf, specializeLifted, List.filter_map, List.map_map]
  congr 1
  · funext a; simp
  · exact List.filter_congr (fun a _ => by
      simp [applyAttrRefinements_owner, Bool.and_comm, Bool.and_left_comm, Bool.and_assoc])

theorem filterGuarded_symMandRefs (L : LiftedLanguage) (cls : ClassId) (c : Config) :
    filterGuarded (symMandRefs L cls) c = mandRefsOf (specializeLifted L c).abs cls := by
  simp only [symMandRefs, filterGuarded_guardMap, filterGuarded_guardRefine,
    filterGuarded_guardFilter, eval_symConforms, List.filter_filter]
  simp only [mandRefsOf, specializeLifted]
  congr 1
  exact List.filter_congr (fun r _ => by simp [Bool.and_comm, Bool.and_assoc])

theorem filterGuarded_symActiveSitesForRef (L : LiftedLanguage) (rid : RefId) (c : Config) :
    (filterGuarded (symActiveSitesForRef L rid) c).map
      (applySiteRefinementsToSite (filterGuarded L.siteTermRefinements c)) =
    prodActiveSitesForRef (specializeLifted L c) rid := by
  simp only [symActiveSitesForRef, prodActiveSitesForRef, filterGuarded_guardFlatMap,
    filterGuarded_const_true_map, List.map_flatMap]
  rw [← filterGuarded_symReachableProds L c, List.flatMap_map]
  congr 1; funext p
  simp only [applySiteRefinements_sites, List.filter_map]
  exact congrArg (List.map _) (List.filter_congr (fun s _ => by simp [applySiteRefinementsToSite_ref]))

end HybridPLCore
