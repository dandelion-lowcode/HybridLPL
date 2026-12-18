import HybridPLCore.LanguageSyntax

namespace HybridPLCore

abbrev HasClass (L : HybridLanguage) (id : ClassId) :=
  ∃ c ∈ L.abs.classes, c.id = id
/-- Attribute `id` is declared on `cls` or inherited from a superclass of `cls`. -/
abbrev HasAttr (L : HybridLanguage) (cls : ClassId) (id : AttrId) :=
  ∃ a ∈ L.abs.attrs, a.id = id ∧ L.abs.conforms cls a.owner = true
/-- Reference `id` is declared on `cls` or inherited from a superclass of `cls`. -/
abbrev HasRef (L : HybridLanguage) (cls : ClassId) (id : RefId) :=
  ∃ r ∈ L.abs.refs, r.id = id ∧ L.abs.conforms cls r.owner = true
/-- Containment `id` can hold instances of `target`. -/
abbrev ContainsClass (L : HybridLanguage) (id : RefId) (target : ClassId) :=
  ∃ r ∈ L.abs.refs, r.id = id ∧ r.isContainment = true ∧ L.abs.conforms target r.target = true

def allSites (L : HybridLanguage) := L.text.productions.flatMap (·.sites)

def declarationGroups (L : HybridLanguage) : List (List String) :=
  [L.abs.classes.map (·.id), L.abs.attrs.map (·.id), L.abs.refs.map (·.id),
   L.graph.nodeMappings.map (·.id) ++ L.graph.edgeMappings.map (·.id) ++
     L.graph.refEdgeMappings.map (·.id),
   L.graph.tools.map (·.id), L.text.productions.map (·.id), (allSites L).map (·.id),
   L.integ.attachments.map (·.id), L.integ.scopes.map (·.id)]

abbrev TypedSite (L : HybridLanguage) (p : Production) (s : RefSite) :=
  (∃ r ∈ L.abs.refs, r.id = s.ref) ∧
  ∀ r ∈ L.abs.refs, r.id = s.ref → L.abs.conforms p.semanticType r.owner = true ∧
    r.target = s.targetClass ∧ r.isContainment = false

/-- A reference edge draws a declared non-containment reference between two node mappings of the
    language: the source node shows instances of a class conforming to the reference owner, the
    target node instances of a class conforming to the reference target, and every label is an
    attribute of the reference target (declared or inherited). -/
abbrev TypedRefEdge (L : HybridLanguage) (re : RefEdgeMapping) :=
  ∃ r ∈ L.abs.refs, r.id = re.ref ∧ r.isContainment = false ∧
    (∃ n ∈ L.graph.nodeMappings, n.id = re.sourceNode ∧ L.abs.conforms n.domainClass r.owner = true) ∧
    (∃ n ∈ L.graph.nodeMappings, n.id = re.targetNode ∧ L.abs.conforms n.domainClass r.target = true) ∧
    ∀ a ∈ re.labels, HasAttr L r.target a

abbrev TypedGraph (L : HybridLanguage) :=
  (∀ n ∈ L.graph.nodeMappings, ContainsClass L n.containment n.domainClass ∧
    ∀ a ∈ n.labels, HasAttr L n.domainClass a) ∧
  (∀ e ∈ L.graph.edgeMappings, ContainsClass L e.containment e.domainClass ∧
    HasRef L e.domainClass e.sourceRef ∧ HasRef L e.domainClass e.targetRef ∧
    ∀ a ∈ e.labels, HasAttr L e.domainClass a) ∧
  (∀ t ∈ L.graph.tools,
    ((∃ n ∈ L.graph.nodeMappings, n.id = t.mappingId ∧ n.domainClass = t.domainClass) ∨
     (∃ e ∈ L.graph.edgeMappings, e.id = t.mappingId ∧ e.domainClass = t.domainClass)) ∧
    (∀ i ∈ t.inits, ∃ a ∈ L.abs.attrs, a.id = i.1 ∧ L.abs.conforms t.domainClass a.owner = true ∧
      a.domain = i.2) ∧
    ∀ r ∈ t.refInits, HasRef L t.domainClass r) ∧
  ∀ re ∈ L.graph.refEdgeMappings, TypedRefEdge L re

abbrev TypedProduction (L : HybridLanguage) (p : Production) :=
  HasClass L p.semanticType ∧
    (∀ id ∈ p.calls, ∃ q ∈ L.text.productions, q.id = id) ∧
    (∀ aa ∈ p.assigns, HasAttr L p.semanticType aa.attr ∧
      ∀ t ∈ aa.terminals, t ∈ L.text.predefinedTerminals) ∧
    ∀ s ∈ p.sites, TypedSite L p s

instance (L : HybridLanguage) (p : Production) : Decidable (TypedProduction L p) := by
  unfold TypedProduction
  infer_instance

abbrev TypedAttachment (L : HybridLanguage) (d : DocAttachment) :=
  HasClass L d.ownerClass ∧ ∃ p ∈ L.text.productions,
    p.id = d.entryProd ∧ (d.isTopLevel = false → ∃ r ∈ L.abs.refs, r.id = d.containment ∧
        L.abs.conforms d.ownerClass r.owner = true ∧
        L.abs.conforms p.semanticType r.target = true ∧ r.isContainment = true)

instance (L : HybridLanguage) (d : DocAttachment) : Decidable (TypedAttachment L d) := by
  unfold TypedAttachment
  infer_instance

/-- A binding names a declared site and an attribute of its target class, and every binding of
    the same site agrees with it on scope and naming attribute (so resolving through one binding,
    the first one, or all of them coincides). -/
abbrev TypedBinding (L : HybridLanguage) (sc : ScopeBinding) :=
  (∃ s ∈ allSites L, s.id = sc.siteId ∧ HasAttr L s.targetClass sc.namingAttr) ∧
  ∀ sc2 ∈ L.integ.scopes, sc2.siteId = sc.siteId →
    sc2.scope = sc.scope ∧ sc2.namingAttr = sc.namingAttr

instance (L : HybridLanguage) (sc : ScopeBinding) : Decidable (TypedBinding L sc) := by
  unfold TypedBinding
  infer_instance

abbrev TypedGrammar (L : HybridLanguage) :=
  (∀ p ∈ L.text.productions, TypedProduction L p) ∧
  (∀ d ∈ L.integ.attachments, TypedAttachment L d) ∧
  ∀ sc ∈ L.integ.scopes, TypedBinding L sc

abbrev TypedIntentions (L : HybridLanguage) :=
  (∀ req ∈ L.intents.repReqs, HasClass L req.classId ∧
    ∀ a ∈ req.attrOpt.toList, HasAttr L req.classId a) ∧
  (∀ req ∈ L.intents.constrReqs, HasClass L req.classId) ∧
  (∀ req ∈ L.intents.addrReqs, ∃ r ∈ L.abs.refs, r.id = req.refId ∧ r.isContainment = false) ∧
  (∀ id ∈ L.intents.internalAttrs, ∃ a ∈ L.abs.attrs, a.id = id)

/-- Every superclass a declared class lists is declared too (an extension whose supertype's module is
    inactive, e.g. MERLIN GPL `Edge` without `Neighbor`, is ill-formed). Last conjunct of `WellFormed`, so
    that the positional projections of the earlier conjuncts are unchanged. -/
abbrev DeclaredSupers (L : HybridLanguage) :=
  ∀ k ∈ L.abs.classes, ∀ s ∈ k.supers, HasClass L s

abbrev WellFormed (L : HybridLanguage) :=
  (∀ ids ∈ declarationGroups L, ids.Nodup) ∧
  (∀ a ∈ L.abs.attrs, HasClass L a.owner) ∧
  (∀ r ∈ L.abs.refs, HasClass L r.owner ∧ HasClass L r.target) ∧
  (∀ d ∈ L.abs.disjAttrInvs, ∀ k ∈ d.attrs, HasAttr L d.cls k) ∧
  TypedGraph L ∧ TypedGrammar L ∧ TypedIntentions L ∧ DeclaredSupers L

instance (L : HybridLanguage) : Decidable (TypedGraph L) := by unfold TypedGraph; infer_instance
instance (L : HybridLanguage) : Decidable (TypedGrammar L) := by unfold TypedGrammar; infer_instance
instance (L : HybridLanguage) : Decidable (TypedIntentions L) := by unfold TypedIntentions; infer_instance
instance (L : HybridLanguage) : Decidable (WellFormed L) := by unfold WellFormed; infer_instance

end HybridPLCore
