/-
  HybridPLCore.Composition: direct (unchecked) composition of modules (concatenation of their
  contributions, then attribute-domain, tool-input, and site-terminal refinements), basic
  membership and refinement lemmas, and language-level union (`composeLang`).
-/
import HybridPLCore.Modules

namespace HybridPLCore

def applySiteRefinements (refs : List (SiteId × List TerminalKind)) (p : Production) : Production :=
  { p with
    sites := p.sites.map fun s =>
      match refs.find? (fun r => r.1 == s.id) with
      | some (_, ts) => { s with terminals := ts }
      | none => s }

def applyAttrRefinements (refs : List (AttrId × LexDomain)) (a : AttrDecl) : AttrDecl :=
  match refs.find? (fun r => r.1 == a.id) with
  | some (_, d) => { a with domain := d }
  | none => a

/-- An attribute lexical-domain refinement also narrows every tool input that sets the attribute:
    an init `(aid, d)` takes the domain of the first effective refinement of `aid`, the same lookup
    as `applyAttrRefinements`, and is unchanged when `aid` is not refined. -/
def applyInitRefinements (refs : List (AttrId × LexDomain)) (i : AttrId × LexDomain) :
    AttrId × LexDomain :=
  match refs.find? (fun r => r.1 == i.1) with
  | some (_, d) => (i.1, d)
  | none => i

def applyToolRefinements (refs : List (AttrId × LexDomain)) (t : CreateTool) : CreateTool :=
  { t with inits := t.inits.map (applyInitRefinements refs) }

def composeModules (ms : List LanguageModule) : HybridLanguage :=
  let siteRefs := effectiveSites ms
  let attrRefs := effectiveAttrs ms
  { abs :=
      { classes := ms.flatMap (·.absClasses)
        attrs := (ms.flatMap (·.absAttrs)).map (applyAttrRefinements attrRefs)
        disjAttrInvs := ms.flatMap (·.disjAttrInvs)
        refs := ms.flatMap (·.absRefs) }
    graph :=
      { nodeMappings := ms.flatMap (·.nodeMappings)
        edgeMappings := ms.flatMap (·.edgeMappings)
        tools := (ms.flatMap (·.tools)).map (applyToolRefinements attrRefs)
        refEdgeMappings := ms.flatMap (·.refEdgeMappings) }
    text :=
      { predefinedTerminals := ms.flatMap (·.predefinedTerminals)
        productions := (ms.flatMap (·.productions)).map (applySiteRefinements siteRefs) }
    integ :=
      { attachments := ms.flatMap (·.attachments)
        scopes := ms.flatMap (·.scopes) }
    intents :=
      { repReqs := ms.flatMap (·.repReqs)
        constrReqs := ms.flatMap (·.constrReqs)
        addrReqs := ms.flatMap (·.addrReqs)
        internalAttrs := ms.flatMap (·.internalAttrs) } }

def deriveProductDirect (fam : LanguageFamily) (c : Config) : HybridLanguage :=
  composeModules (fam.modules.filter (fun m => moduleActive m c))

/-- Direct composition of two already-composed hybrid languages (for compositional interface theorems). -/
def composeLang (L1 L2 : HybridLanguage) : HybridLanguage :=
  { abs :=
      { classes := L1.abs.classes ++ L2.abs.classes
        attrs := L1.abs.attrs ++ L2.abs.attrs
        disjAttrInvs := L1.abs.disjAttrInvs ++ L2.abs.disjAttrInvs
        refs := L1.abs.refs ++ L2.abs.refs }
    graph :=
      { nodeMappings := L1.graph.nodeMappings ++ L2.graph.nodeMappings
        edgeMappings := L1.graph.edgeMappings ++ L2.graph.edgeMappings
        tools := L1.graph.tools ++ L2.graph.tools
        refEdgeMappings := L1.graph.refEdgeMappings ++ L2.graph.refEdgeMappings }
    text :=
      { predefinedTerminals := L1.text.predefinedTerminals ++ L2.text.predefinedTerminals
        productions := L1.text.productions ++ L2.text.productions }
    integ :=
      { attachments := L1.integ.attachments ++ L2.integ.attachments
        scopes := L1.integ.scopes ++ L2.integ.scopes }
    intents :=
      { repReqs := L1.intents.repReqs ++ L2.intents.repReqs
        constrReqs := L1.intents.constrReqs ++ L2.intents.constrReqs
        addrReqs := L1.intents.addrReqs ++ L2.intents.addrReqs
        internalAttrs := L1.intents.internalAttrs ++ L2.intents.internalAttrs } }

/-- Class membership of the composition depends only on module membership, not on module order. -/
theorem composeModules_classes_perm_mem (ms1 ms2 : List LanguageModule)
    (hperm : ∀ m, m ∈ ms1 ↔ m ∈ ms2) (c : ClassDecl) :
    c ∈ (composeModules ms1).abs.classes ↔ c ∈ (composeModules ms2).abs.classes := by
  simp only [composeModules, List.mem_flatMap]
  constructor
  · rintro ⟨m, hm, hc⟩
    exact ⟨m, (hperm m).mp hm, hc⟩
  · rintro ⟨m, hm, hc⟩
    exact ⟨m, (hperm m).mpr hm, hc⟩

/-- Language-level union preserves existing declarations. -/
theorem composeLang_preserves_left_classes (L1 L2 : HybridLanguage) (c : ClassDecl)
    (hc : c ∈ L1.abs.classes) : c ∈ (composeLang L1 L2).abs.classes :=
  List.mem_append.mpr (Or.inl hc)

theorem composeLang_preserves_right_classes (L1 L2 : HybridLanguage) (c : ClassDecl)
    (hc : c ∈ L2.abs.classes) : c ∈ (composeLang L1 L2).abs.classes :=
  List.mem_append.mpr (Or.inr hc)

/-- Site refinement preserves production identifiers. -/
theorem applySiteRefinements_preserves_id (refs : List (SiteId × List TerminalKind)) (p : Production) :
    (applySiteRefinements refs p).id = p.id := rfl

/-- Site refinement replaces the terminals of the matching site. -/
theorem applySiteRefinements_updates_target (s : RefSite) (ts : List TerminalKind)
    (p : Production) (hs : s ∈ p.sites) :
    { s with terminals := ts } ∈ (applySiteRefinements [(s.id, ts)] p).sites := by
  simp only [applySiteRefinements, List.mem_map]
  refine ⟨s, hs, ?_⟩
  simp

end HybridPLCore
