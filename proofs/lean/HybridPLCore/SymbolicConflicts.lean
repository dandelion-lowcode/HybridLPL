import HybridPLCore.CheckedComposition
import HybridPLCore.SymbolicAnalysis

namespace HybridPLCore

/-- Guard-aware identifier uniqueness. Two occurrences conflict only if both are enabled. -/
def distinctIds : List (Guarded String) → BExpr
  | [] => .const true
  | (g,k) :: xs => .and (.implies g (.not (symAny xs fun j => .const (j == k)))) (distinctIds xs)

private theorem distinctIds_spec (xs : List (Guarded String)) (c : Config) :
    evalBExpr (distinctIds xs) c = true ↔ (filterGuarded xs c).Nodup := by
  induction xs with
  | nil => simp [distinctIds, filterGuarded, evalBExpr]
  | cons x xs ih =>
    obtain ⟨g,k⟩ := x
    cases h : evalBExpr g c <;>
      simp [distinctIds, BExpr.implies, evalBExpr, eval_symAny, filterGuarded_cons, h, ih] <;> grind

private def guardedSites (l : LiftedLanguage) : List (Guarded RefSite) :=
  l.productions.flatMap fun (g,p) => p.sites.map fun s => (g,s)

private theorem sites_spec (l : LiftedLanguage) (c : Config) :
    allSites (specializeLifted l c) =
      (filterGuarded (guardedSites l) c).map (applySiteRefinementsToSite (filterGuarded l.siteTermRefinements c)) := by
  have tagged (xs : List (Guarded Production)) :
      filterGuarded (xs.flatMap fun (g,p) => p.sites.map fun s => (g,s)) c =
        (filterGuarded xs c).flatMap (·.sites) := by
    induction xs with
    | nil => rfl
    | cons x xs ih =>
      obtain ⟨g,p⟩ := x
      cases h : evalBExpr g c <;>
        simp [List.flatMap_cons, filterGuarded, List.filter_append, List.filter_map,
          Function.comp_def, h, filterGuarded] at ih ⊢ <;> simp_all
  simp [allSites, specializeLifted, List.flatMap_map, List.map_flatMap, guardedSites,
    tagged, applySiteRefinements_sites]

private def symDeclaredClass (l : LiftedLanguage) (cls : ClassId) :=
  symAny l.classes fun c => .const (c.id == cls)
private def symOwnedAttr (l : LiftedLanguage) (cls : ClassId) (id : AttrId) :=
  symAny l.attrs fun a => .and (.const (a.id == id)) (symConforms l cls a.owner)
private def symOwnedRef (l : LiftedLanguage) (cls : ClassId) (id : RefId) :=
  symAny l.refs fun r => .and (.const (r.id == id)) (symConforms l cls r.owner)
private def symContainment (l : LiftedLanguage) (id : RefId) (cls : ClassId) :=
  symAny l.refs fun r => .and (.const (r.id == id && r.isContainment)) (symConforms l cls r.target)

/-- Symbolic `TypedRefEdge`. -/
def symRefEdgeTyped (l : LiftedLanguage) (re : RefEdgeMapping) : BExpr :=
  symAny l.refs fun r => .and (.const (r.id == re.ref && !r.isContainment))
    (.and (symAny l.nodeMappings fun n => .and (.const (n.id == re.sourceNode))
        (symConforms l n.domainClass r.owner))
      (.and (symAny l.nodeMappings fun n => .and (.const (n.id == re.targetNode))
          (symConforms l n.domainClass r.target))
        (bAllMap re.labels (symOwnedAttr l r.target))))

private def symGraphTyped (l : LiftedLanguage) : BExpr :=
  .and (symAll l.nodeMappings fun n => .and (symContainment l n.containment n.domainClass)
      (bAllMap n.labels (symOwnedAttr l n.domainClass)))
    (.and (symAll l.edgeMappings fun e => .and (symContainment l e.containment e.domainClass)
        (.and (symOwnedRef l e.domainClass e.sourceRef)
          (.and (symOwnedRef l e.domainClass e.targetRef) (bAllMap e.labels (symOwnedAttr l e.domainClass)))))
      (.and (symAll l.tools fun t => .and
        (.or (symAny l.nodeMappings fun n => .const (n.id == t.mappingId && n.domainClass == t.domainClass))
          (symAny l.edgeMappings fun e => .const (e.id == t.mappingId && e.domainClass == t.domainClass)))
        (.and (bAllMap t.inits fun i => symAny l.attrs fun a => .and
          (.and (.const (a.id == i.1)) (symConforms l t.domainClass a.owner))
          (symAttrDomain l a fun d => symInitDomain l i fun d' => .const (d == d')))
          (bAllMap t.refInits (symOwnedRef l t.domainClass))))
        (symAll l.refEdgeMappings (symRefEdgeTyped l))))

private def symGrammarTyped (l : LiftedLanguage) : BExpr :=
  .and (symAll l.productions fun p => .and (symDeclaredClass l p.semanticType)
    (.and (bAllMap p.calls fun id => symAny l.productions fun q => .const (q.id == id))
      (.and (bAllMap p.assigns fun aa => .and (symOwnedAttr l p.semanticType aa.attr)
          (bAllMap aa.terminals fun t => symAny l.predefinedTerminals fun v => .const (v == t)))
        (bAllMap p.sites fun s => .and (symAny l.refs fun r => .const (r.id == s.ref))
          (symAll l.refs fun r => .implies (.const (r.id == s.ref))
            (.and (symConforms l p.semanticType r.owner)
              (.const (r.target == s.targetClass && !r.isContainment))))))))
    (.and (symAll l.attachments fun d => .and (symDeclaredClass l d.ownerClass)
      (symAny l.productions fun p => .and (.const (p.id == d.entryProd))
        (.implies (.const (!d.isTopLevel)) (symAny l.refs fun r => .and (.const (r.id == d.containment))
            (.and (symConforms l d.ownerClass r.owner)
              (.and (symConforms l p.semanticType r.target) (.const r.isContainment)))))))
      (symAll l.scopes fun sc => .and (symAny (guardedSites l) fun s => .and (.const (s.id == sc.siteId))
        (symOwnedAttr l s.targetClass sc.namingAttr))
        (symAll l.scopes fun sc2 => .implies (.const (sc2.siteId == sc.siteId))
          (.const (sc2.scope == sc.scope && sc2.namingAttr == sc.namingAttr)))))

private def symIntentionsTyped (l : LiftedLanguage) : BExpr :=
  .and (symAll l.repReqs fun r => .and (symDeclaredClass l r.classId)
      (bAllMap r.attrOpt.toList (symOwnedAttr l r.classId)))
    (.and (symAll l.constrReqs fun r => symDeclaredClass l r.classId)
      (.and (symAll l.addrReqs fun req => symAny l.refs fun r => .const (r.id == req.refId && !r.isContainment))
        (symAll l.internalAttrs fun id => symAny l.attrs fun a => .const (a.id == id))))

private def guardedIds (l : LiftedLanguage) : List (List (Guarded String)) :=
  [guardMap ClassDecl.id l.classes, guardMap AttrDecl.id l.attrs, guardMap RefDecl.id l.refs,
   guardAppend (guardAppend (guardMap NodeMapping.id l.nodeMappings) (guardMap EdgeMapping.id l.edgeMappings))
     (guardMap RefEdgeMapping.id l.refEdgeMappings),
   guardMap CreateTool.id l.tools, guardMap Production.id l.productions,
   guardMap RefSite.id (guardedSites l), guardMap DocAttachment.id l.attachments, guardMap ScopeBinding.id l.scopes]

def symWellFormed (l : LiftedLanguage) : BExpr :=
  .and (bAllMap (guardedIds l) distinctIds)
    (.and (symAll l.attrs fun a => symDeclaredClass l a.owner)
      (.and (symAll l.refs fun r => .and (symDeclaredClass l r.owner) (symDeclaredClass l r.target))
        (.and (symAll l.disjAttrInvs fun d => bAllMap d.attrs fun k => symOwnedAttr l d.cls k)
          (.and (symGraphTyped l) (.and (symGrammarTyped l) (.and (symIntentionsTyped l)
            (symAll l.classes fun k => bAllMap k.supers fun s => symDeclaredClass l s)))))))

private theorem exists_map {α β : Type} (f : α → β) (xs : List α) (P : β → Prop) :
    (∃ x ∈ xs.map f, P x) ↔ ∃ x ∈ xs, P (f x) := by
  simp only [List.mem_map]; grind

private theorem id_groups (l : LiftedLanguage) (c : Config) :
    (guardedIds l).map (fun xs => filterGuarded xs c) = declarationGroups (specializeLifted l c) := by
  unfold declarationGroups
  rw [sites_spec]
  simp [guardedIds, specializeLifted, filterGuarded_guardMap,
    filterGuarded_guardAppend, List.map_map, Function.comp_def]

private theorem id_formula (l : LiftedLanguage) (c : Config) :
    evalBExpr (bAllMap (guardedIds l) distinctIds) c = true ↔
      ∀ ids ∈ declarationGroups (specializeLifted l c), ids.Nodup := by
  rw [← id_groups]
  simp only [eval_bAllMap, List.all_eq_true, List.forall_mem_map, distinctIds_spec]

/-- Normalize guarded finite queries and their relational counterparts in lockstep. -/
local macro "reflect_structure" : tactic => `(tactic|
  simp only [symDeclaredClass, symOwnedAttr, symOwnedRef, symContainment, symRefEdgeTyped, TypedRefEdge, evalBExpr,
    eval_symAll, eval_symAny, eval_bAllMap, List.all_eq_true, List.any_eq_true, Bool.and_eq_true,
    Bool.or_eq_true, Bool.not_eq_true', beq_iff_eq, and_assoc, eval_symAttrDomain, eval_symInitDomain,
    applyToolRefinements_inits, applyToolRefinements_domainClass, applyToolRefinements_mappingId,
    applyToolRefinements_refInits,
    TypedGraph, TypedGrammar, TypedProduction, TypedSite, TypedAttachment, TypedBinding, TypedIntentions,
    HasClass, HasAttr, HasRef, ContainsClass, sites_spec, specializeLifted, List.forall_mem_map,
    exists_map, applyAttrRefinements_owner, applyAttrRefinements_id, applySiteRefinements_sites,
    applySiteRefinements_id, applySiteRefinements_calls, applySiteRefinements_semanticType,
    applySiteRefinements_assigns, applySiteRefinementsToSite_id, applySiteRefinementsToSite_ref,
    applySiteRefinementsToSite_targetClass, evalBExpr_implies, eval_symConforms])

private theorem graph_spec (l : LiftedLanguage) (c : Config) :
    evalBExpr (symGraphTyped l) c = true ↔ TypedGraph (specializeLifted l c) := by
  unfold symGraphTyped
  reflect_structure
  try simp

/-- The symbolic reference-edge check evaluates to the product's `TypedRefEdge`. -/
theorem symRefEdgeTyped_spec (l : LiftedLanguage) (c : Config) (re : RefEdgeMapping) :
    evalBExpr (symRefEdgeTyped l re) c = true ↔ TypedRefEdge (specializeLifted l c) re := by
  unfold symRefEdgeTyped
  reflect_structure
  try simp

private theorem grammar_spec (l : LiftedLanguage) (c : Config) :
    evalBExpr (symGrammarTyped l) c = true ↔ TypedGrammar (specializeLifted l c) := by
  unfold TypedGrammar TypedBinding
  rw [sites_spec]
  unfold symGrammarTyped
  reflect_structure
  try simp

private theorem intentions_spec (l : LiftedLanguage) (c : Config) :
    evalBExpr (symIntentionsTyped l) c = true ↔ TypedIntentions (specializeLifted l c) := by
  unfold symIntentionsTyped
  reflect_structure
  try simp

theorem symWellFormed_spec (l : LiftedLanguage) (c : Config) :
    evalBExpr (symWellFormed l) c = true ↔ WellFormed (specializeLifted l c) := by
  simp only [symWellFormed, evalBExpr, Bool.and_eq_true, id_formula, graph_spec, grammar_spec,
    intentions_spec, WellFormed, DeclaredSupers]
  reflect_structure

private def symConsistent {α : Type} [DecidableEq α] (rs : List (Guarded (String × α))) :=
  symAll rs fun r => symAll rs fun q => .implies (.const (r.1 == q.1)) (.const (r.2 == q.2))

private theorem consistent_spec {α : Type} [DecidableEq α] (rs : List (Guarded (String × α))) (c : Config) :
    evalBExpr (symConsistent rs) c = true ↔ Consistent (filterGuarded rs c) := by
  simp only [symConsistent, Consistent, eval_symAll, List.all_eq_true, evalBExpr_implies, evalBExpr,
    beq_iff_eq]

def conflictingValues (l : LiftedLanguage) : BExpr :=
  .not (.and (symConsistent l.attrDomainRefinements) (symConsistent l.siteTermRefinements))

def missingTargets (l : LiftedLanguage) : BExpr :=
  .not (.and (symAll l.attrDomainRefinements fun r => symAny l.attrs fun a => .const (a.id == r.1))
    (symAll l.siteTermRefinements fun r => symAny (guardedSites l) fun s => .const (s.id == r.1)))

private theorem missing_spec (l : LiftedLanguage) (c : Config) :
    evalBExpr (missingTargets l) c = false ↔
      TargetsPresent (filterGuarded l.attrDomainRefinements c) ((specializeLifted l c).abs.attrs.map (·.id)) ∧
      TargetsPresent (filterGuarded l.siteTermRefinements c) ((allSites (specializeLifted l c)).map (·.id)) := by
  rw [sites_spec]
  simp only [missingTargets, evalBExpr, Bool.not_eq_false', Bool.and_eq_true, eval_symAll,
    eval_symAny, List.any_eq_true, List.all_eq_true, beq_iff_eq, TargetsPresent, specializeLifted,
    List.map_map, Function.comp_def, applyAttrRefinements_id, applySiteRefinementsToSite_id, List.mem_map]

def compositionConflict (l : LiftedLanguage) : BExpr :=
  .or (conflictingValues l) (.or (missingTargets l) (.not (symWellFormed l)))

theorem conflict_free_iff (l : LiftedLanguage) (c : Config) :
    evalBExpr (compositionConflict l) c = false ↔
      specializeChecked l c = .success (specializeLifted l c) := by
  simp only [compositionConflict, conflictingValues, evalBExpr, Bool.or_eq_false_iff,
    Bool.not_eq_false', Bool.and_eq_true, consistent_spec, missing_spec, symWellFormed_spec]
  have classify (P Q R : Prop) [Decidable P] [Decidable Q] [Decidable R] (x : HybridLanguage) :
      (P ∧ Q ∧ R) ↔
      (if ¬P then .failure .conflictingReplacements else if ¬Q then .failure .missingTarget
       else if R then .success x else .failure .malformedLanguage) = CompositionResult.success x := by
    by_cases p : P <;> by_cases q : Q <;> by_cases r : R <;> simp [p,q,r]
  exact classify _ _ _ _

/-- Theorem 2 (Family-Based Correspondence), composition part: the symbolic conflict formula `B`
    holds at `c` iff checked direct composition of the active modules fails. -/
theorem symbolic_conflict_iff_failure (f : LanguageFamily) (c : Config) :
    evalBExpr (compositionConflict (liftFamily f)) c = true ↔
      ∃ e, composeChecked (f.modules.filter (fun m => moduleActive m c)) = .failure e := by
  rw [← specialize_checked_eq_direct]
  have h := conflict_free_iff (liftFamily f) c
  have shape (L : HybridLanguage) ar sr :
      closeProduct L ar sr = .success L ∨ ∃ e, closeProduct L ar sr = .failure e := by
    unfold closeProduct
    split <;> (try split) <;> (try split) <;> simp
  rcases shape (specializeLifted (liftFamily f) c) (filterGuarded (liftFamily f).attrDomainRefinements c)
      (filterGuarded (liftFamily f).siteTermRefinements c) with hs | ⟨e, he⟩
  · change specializeChecked (liftFamily f) c = _ at hs
    rw [hs, h.mpr hs]; simp
  · change specializeChecked (liftFamily f) c = _ at he
    rw [he] at h ⊢
    cases hv : evalBExpr (compositionConflict (liftFamily f)) c <;> simp_all

/-- Composition errors and semantic failures have distinct observations. -/
def evalCheckedFamily (l : LiftedLanguage) (c : Config) : Option Outcome :=
  if evalBExpr (compositionConflict l) c then none else some (evalSymOutcomes (analyzeFamilySym l) c)

theorem evalCheckedFamily_direct (f : LanguageFamily) (c : Config) :
    evalCheckedFamily (liftFamily f) c =
      (match composeChecked (f.modules.filter (fun m => moduleActive m c)) with
       | .failure _ => none | .success L => some (analyzeProduct L)) := by
  unfold evalCheckedFamily
  split
  · rename_i h
    obtain ⟨e, he⟩ := (symbolic_conflict_iff_failure f c).mp h
    rw [he]
  · rename_i h
    have hs := (conflict_free_iff (liftFamily f) c).mp (Bool.eq_false_iff.mpr h)
    rw [specialize_checked_eq_direct] at hs
    rw [hs, eval_analyzeFamilySym_eq_specializeLifted]

end HybridPLCore
