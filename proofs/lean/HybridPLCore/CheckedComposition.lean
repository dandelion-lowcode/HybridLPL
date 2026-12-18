import HybridPLCore.GuardedCollections
import HybridPLCore.WellFormed

namespace HybridPLCore

abbrev Consistent {α : Type} (rs : List (String × α)) :=
  ∀ r ∈ rs, ∀ q ∈ rs, r.1 = q.1 → r.2 = q.2

abbrev TargetsPresent {α : Type} (rs : List (String × α)) (ids : List String) :=
  ∀ r ∈ rs, r.1 ∈ ids

inductive CompositionConflict where
  | conflictingReplacements | missingTarget | malformedLanguage
  deriving DecidableEq, Repr

inductive CompositionResult where
  | success (language : HybridLanguage)
  | failure (reason : CompositionConflict)
  deriving DecidableEq, Repr

def closeProduct (L : HybridLanguage) (ar : List (AttrId × LexDomain))
    (sr : List (SiteId × List TerminalKind)) : CompositionResult :=
  if ¬ (Consistent ar ∧ Consistent sr) then .failure .conflictingReplacements
  else if ¬ (TargetsPresent ar (L.abs.attrs.map (·.id)) ∧ TargetsPresent sr ((allSites L).map (·.id)))
    then .failure .missingTarget
  else if WellFormed L then .success L else .failure .malformedLanguage

def composeChecked (ms : List LanguageModule) :=
  closeProduct (composeModules ms) (effectiveAttrs ms)
    (effectiveSites ms)

def specializeChecked (l : LiftedLanguage) (c : Config) :=
  closeProduct (specializeLifted l c) (filterGuarded l.attrDomainRefinements c)
    (filterGuarded l.siteTermRefinements c)

/-- Theorem 1 (Composition Equivalence and Order Independence), specialization part: checked
    specialization of the lifted family under `c` gives the same result (success with the same
    product, or failure) as checked direct composition of the active modules. -/
theorem specialize_checked_eq_direct (f : LanguageFamily) (c : Config) :
    specializeChecked (liftFamily f) c =
      composeChecked (f.modules.filter (fun m => moduleActive m c)) := by
  unfold specializeChecked composeChecked
  rw [specialize_lift_eq_deriveDirect]
  simp only [deriveProductDirect,
    liftFamily, liftModules, liftRefs_spec, effectiveSites, effectiveAttrs]

/-- Each simultaneous replacement constrains the result, and an untouched field keeps its value. -/
def Replacement {α : Type} (rs : List (String × α)) (key : String) (old new : α) : Prop :=
  (∀ r ∈ rs, r.1 = key → r.2 = new) ∧ ((∀ r ∈ rs, r.1 ≠ key) → old = new)

private def lookupValue {α : Type} (rs : List (String × α)) (key : String) (old : α) :=
  ((rs.find? (fun r => r.1 == key)).map Prod.snd).getD old

private theorem lookup_spec {α : Type} (rs : List (String × α)) (hc : Consistent rs)
    (key : String) (old new : α) : Replacement rs key old new ↔ lookupValue rs key old = new := by
  unfold Replacement lookupValue
  cases h : rs.find? (fun r => r.1 == key) with
  | none =>
    have hn : ∀ r ∈ rs, r.1 ≠ key := by simpa [List.find?_eq_none] using h
    exact ⟨fun h => h.2 hn, fun he => ⟨fun r hr hk => (hn r hr hk).elim, fun _ => he⟩⟩
  | some q =>
    have hq := List.mem_of_find?_eq_some h
    have hk : q.1 = key := beq_iff_eq.mp (List.find?_some (p := fun r : String × α => r.1 == key) h)
    simp only [Option.map_some, Option.getD_some]
    constructor
    · exact fun hr => hr.1 q hq hk
    · rintro rfl
      exact ⟨fun r hr he => hc r hr q hq (he.trans hk.symm), fun hn => False.elim (hn q hq hk)⟩

/-- Assemble the unchanged declaration fields using independently supplied final property values;
    the attribute values also set the domains of the tool inputs of each attribute. -/
def assembleWith (ms : List LanguageModule)
    (av : String → LexDomain → LexDomain)
    (sv : String → List TerminalKind → List TerminalKind) : HybridLanguage :=
  { abs := ⟨ms.flatMap (·.absClasses),
      (ms.flatMap (·.absAttrs)).map (fun a => {a with domain := av a.id a.domain}),
      ms.flatMap (·.absRefs), ms.flatMap (·.disjAttrInvs)⟩
    graph := ⟨ms.flatMap (·.nodeMappings), ms.flatMap (·.edgeMappings),
      (ms.flatMap (·.tools)).map (fun t => {t with inits := t.inits.map fun i => (i.1, av i.1 i.2)}),
      ms.flatMap (·.refEdgeMappings)⟩
    text := ⟨ms.flatMap (·.predefinedTerminals), (ms.flatMap (·.productions)).map fun p =>
      {p with sites := p.sites.map fun s => {s with terminals := sv s.id s.terminals}}⟩
    integ := ⟨ms.flatMap (·.attachments), ms.flatMap (·.scopes)⟩
    intents := ⟨ms.flatMap (·.repReqs), ms.flatMap (·.constrReqs), ms.flatMap (·.addrReqs),
      ms.flatMap (·.internalAttrs)⟩ }

private theorem assemble_lookup (ms : List LanguageModule) :
    assembleWith ms (lookupValue (effectiveAttrs ms))
      (lookupValue (effectiveSites ms)) = composeModules ms := by
  have ha (a : AttrDecl) : {a with domain := lookupValue (effectiveAttrs ms) a.id a.domain} =
      applyAttrRefinements (effectiveAttrs ms) a := by
    unfold lookupValue applyAttrRefinements
    split <;> rename_i h <;> simp [h]
  have ht (t : CreateTool) :
      {t with inits := t.inits.map fun i => (i.1, lookupValue (effectiveAttrs ms) i.1 i.2)} =
      applyToolRefinements (effectiveAttrs ms) t := by
    unfold applyToolRefinements
    congr 1
    apply List.map_congr_left
    intro i _
    unfold lookupValue applyInitRefinements
    split <;> rename_i h <;> simp [h]
  have hp (p : Production) :
      {p with sites := p.sites.map fun s => {s with terminals := lookupValue (effectiveSites ms) s.id s.terminals}} =
      applySiteRefinements (effectiveSites ms) p := by
    unfold applySiteRefinements
    congr 1
    apply List.map_congr_left
    intro s _
    unfold lookupValue
    split <;> rename_i h <;> simp [h]
  simp only [assembleWith, composeModules, ha, ht, hp]

def ValidComposition (ms : List LanguageModule) (L : HybridLanguage) : Prop :=
  let ar := effectiveAttrs ms
  let sr := effectiveSites ms
  WellFormed L ∧ TargetsPresent ar (L.abs.attrs.map (·.id)) ∧
  TargetsPresent sr ((allSites L).map (·.id)) ∧
  ∃ av sv, (∀ k d, Replacement ar k d (av k d)) ∧
    (∀ k ts, Replacement sr k ts (sv k ts)) ∧ assembleWith ms av sv = L

private theorem consistent_of_solution {α : Type} [Inhabited α] (rs : List (String × α))
    (f : String → α → α) (h : ∀ k d, Replacement rs k d (f k d)) : Consistent rs := by
  intro r hr q hq he
  exact ((h q.1 default).1 r hr he).trans ((h q.1 default).1 q hq rfl).symm

theorem compose_success_iff (ms : List LanguageModule) (L : HybridLanguage) :
    composeChecked ms = .success L ↔ ValidComposition ms L := by
  let ar := effectiveAttrs ms
  let sr := effectiveSites ms
  let raw := composeModules ms
  change closeProduct raw ar sr = _ ↔ _
  constructor
  · intro hs
    unfold closeProduct at hs
    split at hs <;> try contradiction
    rename_i hc
    split at hs <;> try contradiction
    rename_i ht
    split at hs <;> try contradiction
    rename_i wf
    rw [← CompositionResult.success.inj hs]
    have hcons := Classical.not_not.mp hc
    have htgt := Classical.not_not.mp ht
    exact ⟨wf, htgt.1, htgt.2, lookupValue ar, lookupValue sr,
      fun k d => (lookup_spec ar hcons.1 k d _).mpr rfl,
      fun k ts => (lookup_spec sr hcons.2 k ts _).mpr rfl, assemble_lookup ms⟩
  · rintro ⟨wf, hta, hts, av, sv, ha, hs, hout⟩
    letI : Inhabited LexDomain := ⟨.id⟩
    have hca := consistent_of_solution ar av ha
    have hcs := consistent_of_solution sr sv hs
    have ea : lookupValue ar = av := funext fun k => funext fun d => (lookup_spec _ hca ..).mp (ha k d)
    have es : lookupValue sr = sv := funext fun k => funext fun d => (lookup_spec _ hcs ..).mp (hs k d)
    have eqRaw : raw = L := (assemble_lookup ms).symm.trans (by simpa only [← ea, ← es] using hout)
    rw [eqRaw]
    have ht : TargetsPresent ar (L.abs.attrs.map (·.id)) ∧ TargetsPresent sr ((allSites L).map (·.id)) := ⟨hta, hts⟩
    unfold closeProduct
    split
    · rename_i h; exact (h ⟨hca, hcs⟩).elim
    · rfl

theorem success_language {ms L} (h : composeChecked ms = .success L) :
    composeModules ms = L := by
  unfold composeChecked closeProduct at h
  split at h <;> try contradiction
  split at h <;> try contradiction
  split at h <;> try contradiction
  exact CompositionResult.success.inj h

/-- A module list has at most one valid composition. -/
theorem validComposition_unique {ms L K}
    (h : ValidComposition ms L) (k : ValidComposition ms K) : L = K :=
  CompositionResult.success.inj (((compose_success_iff ..).mpr h).symm.trans ((compose_success_iff ..).mpr k))

end HybridPLCore
