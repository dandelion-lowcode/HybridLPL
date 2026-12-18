import HybridPLCore.CheckedComposition

namespace HybridPLCore

/-- Order is observable inside declarations. Only the order of top-level contributions varies. -/
structure StructuralEquiv (L K : HybridLanguage) : Prop where
  classes : (L.abs.classes).Perm K.abs.classes
  attrs : (L.abs.attrs).Perm K.abs.attrs
  refs : (L.abs.refs).Perm K.abs.refs
  disjAttrInvs : (L.abs.disjAttrInvs).Perm K.abs.disjAttrInvs
  nodeMappings : (L.graph.nodeMappings).Perm K.graph.nodeMappings
  edgeMappings : (L.graph.edgeMappings).Perm K.graph.edgeMappings
  tools : (L.graph.tools).Perm K.graph.tools
  refEdgeMappings : (L.graph.refEdgeMappings).Perm K.graph.refEdgeMappings
  predefinedTerminals : (L.text.predefinedTerminals).Perm K.text.predefinedTerminals
  productions : (L.text.productions).Perm K.text.productions
  attachments : (L.integ.attachments).Perm K.integ.attachments
  scopes : (L.integ.scopes).Perm K.integ.scopes
  repReqs : (L.intents.repReqs).Perm K.intents.repReqs
  constrReqs : (L.intents.constrReqs).Perm K.intents.constrReqs
  addrReqs : (L.intents.addrReqs).Perm K.intents.addrReqs
  internalAttrs : (L.intents.internalAttrs).Perm K.intents.internalAttrs

private theorem assembled_perm {ms ns : List LanguageModule} (hp : ms.Perm ns)
    (av : String → LexDomain → LexDomain) (sv : String → List TerminalKind → List TerminalKind) :
    StructuralEquiv (assembleWith ms av sv) (assembleWith ns av sv) := by
  constructor
  all_goals first | exact hp.flatMap_right _ | exact (hp.flatMap_right _).map _

theorem StructuralEquiv.wf {L K : HybridLanguage} (h : StructuralEquiv L K) :
    WellFormed L ↔ WellFormed K := by
  have sites : (allSites L).Perm (allSites K) := h.productions.flatMap_right _
  have unique : (∀ ids ∈ declarationGroups L, ids.Nodup) ↔
      (∀ ids ∈ declarationGroups K, ids.Nodup) := by
    simp only [declarationGroups, List.forall_mem_cons, List.not_mem_nil, false_implies,
      implies_true, and_true]
    simp only [(h.classes.map _).nodup_iff,
      (h.attrs.map _).nodup_iff,
      (h.refs.map _).nodup_iff,
      (((h.nodeMappings.map _).append (h.edgeMappings.map _)).append
        (h.refEdgeMappings.map _)).nodup_iff,
      (h.tools.map _).nodup_iff,
      (h.productions.map _).nodup_iff,
      (sites.map _).nodup_iff,
      (h.attachments.map _).nodup_iff,
      (h.scopes.map _).nodup_iff]
  have hconf : L.abs.conforms = K.abs.conforms := by
    funext c d
    unfold AbstractSyntax.conforms
    congr 1
    exact Bool.eq_iff_iff.mpr (by simp only [List.any_eq_true, h.classes.mem_iff])
  simp only [WellFormed, unique, hconf, TypedGraph, TypedGrammar, TypedIntentions, DeclaredSupers, TypedSite,
    TypedProduction, TypedAttachment, TypedBinding, TypedRefEdge, HasClass, HasAttr, HasRef, ContainsClass,
    sites.mem_iff, h.classes.mem_iff, h.attrs.mem_iff, h.refs.mem_iff, h.disjAttrInvs.mem_iff, h.nodeMappings.mem_iff, h.edgeMappings.mem_iff, h.tools.mem_iff, h.refEdgeMappings.mem_iff, h.predefinedTerminals.mem_iff, h.productions.mem_iff, h.attachments.mem_iff, h.scopes.mem_iff, h.repReqs.mem_iff, h.constrReqs.mem_iff, h.addrReqs.mem_iff, h.internalAttrs.mem_iff]

private theorem replacement_perm {α : Type} {rs ss : List (String × α)} (h : rs.Perm ss)
    (key : String) (v w : α) : Replacement rs key v w ↔ Replacement ss key v w := by
  simp only [Replacement, h.mem_iff]

theorem validComposition_perm {ms ns L} (hp : List.Perm ms ns)
    (h : ValidComposition ms L) :
    ∃ K, ValidComposition ns K ∧ StructuralEquiv L K := by
  obtain ⟨wf, ha, hs, av, sv, hda, hds, rfl⟩ := h
  have eqv := assembled_perm hp av sv
  have ep {α : Type} (ids : LanguageModule → List String) (req opt : LanguageModule → List (String × α)) :
      (effectiveRefs ms ids req opt).Perm (effectiveRefs ns ids req opt) := by
    have same : (fun r : String × α => decide (r.1 ∈ ms.flatMap ids)) =
        (fun r => decide (r.1 ∈ ns.flatMap ids)) := by
      funext r; simp only [(hp.flatMap_right ids).mem_iff]
    unfold effectiveRefs
    rw [same]
    exact (hp.flatMap_right req).append ((hp.flatMap_right opt).filter _)
  have pa := ep attrIdsOf LanguageModule.attrDomainRefinements LanguageModule.optionalAttrDomains
  have ps := ep siteIdsOf LanguageModule.siteTermRefinements LanguageModule.optionalSiteTerms
  have aids := eqv.attrs.map AttrDecl.id
  have sids := (eqv.productions.flatMap_right Production.sites).map RefSite.id
  refine ⟨_, ⟨eqv.wf.mp wf, ?_, ?_, av, sv, ?_, ?_, rfl⟩, eqv⟩
  · exact fun r hr => aids.mem_iff.mp (ha r (pa.mem_iff.mpr hr))
  · exact fun r hr => sids.mem_iff.mp (hs r (ps.mem_iff.mpr hr))
  · exact fun k d => (replacement_perm pa ..).mp (hda k d)
  · exact fun k ts => (replacement_perm ps ..).mp (hds k ts)

/-- Theorem 1, order independence: permuting the modules preserves success, and the results are
    structurally equivalent (equal up to contribution order). -/
theorem compose_order_independent {ms ns L} (hp : List.Perm ms ns)
    (hs : composeChecked ms = .success L) :
    ∃ K, composeChecked ns = .success K ∧ StructuralEquiv L K := by
  obtain ⟨K, h, e⟩ := validComposition_perm hp ((compose_success_iff ..).mp hs)
  exact ⟨K, (compose_success_iff ..).mpr h, e⟩

/-- Theorem 1, order independence: permuting the modules preserves failure. -/
theorem failure_perm {ms ns} (hp : List.Perm ms ns) :
    (∃ e, composeChecked ms = .failure e) ↔ (∃ e, composeChecked ns = .failure e) := by
  have go {xs ys} (p : List.Perm xs ys) (h : ∃ e, composeChecked xs = .failure e) :
      ∃ e, composeChecked ys = .failure e := by
    cases hh : composeChecked ys with
    | failure e => exact ⟨_, rfl⟩
    | success K =>
      obtain ⟨_, hs, _⟩ := compose_order_independent p.symm hh
      obtain ⟨e, he⟩ := h
      rw [he] at hs
      contradiction
  exact ⟨go hp, go hp.symm⟩

end HybridPLCore
