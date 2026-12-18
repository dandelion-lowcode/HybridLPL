/-
  HybridPLCore.Modules: Guarded language modules, contributions (additions,
  class extensions, property refinements, terminal replacements), and families.
-/
import HybridPLCore.Formula
import HybridPLCore.LanguageSyntax

namespace HybridPLCore

structure LanguageModule where
  id : DeclId
  activation : BExpr
  absClasses : List ClassDecl := []
  absAttrs : List AttrDecl := []
  disjAttrInvs : List DisjAttrInv := []
  absRefs : List RefDecl := []
  nodeMappings : List NodeMapping := []
  edgeMappings : List EdgeMapping := []
  refEdgeMappings : List RefEdgeMapping := []
  tools : List CreateTool := []
  predefinedTerminals : List TerminalKind := []
  productions : List Production := []
  attachments : List DocAttachment := []
  scopes : List ScopeBinding := []
  repReqs : List RepReq := []
  constrReqs : List ConstrReq := []
  addrReqs : List AddrReq := []
  internalAttrs : List AttrId := []
  /-- Concrete-syntax terminal refinements targeting a site: (siteId, newTerminals). -/
  siteTermRefinements : List (SiteId × List TerminalKind) := []
  /-- Attribute domain refinements: (attrId, newDomain). -/
  attrDomainRefinements : List (AttrId × LexDomain) := []
  /-- IF_PRESENT contributions stay open until the surrounding modules supply their targets. -/
  optionalSiteTerms : List (SiteId × List TerminalKind) := []
  optionalAttrDomains : List (AttrId × LexDomain) := []
  deriving DecidableEq, Repr

def siteIdsOf (m : LanguageModule) := m.productions.flatMap fun p => p.sites.map (·.id)
def attrIdsOf (m : LanguageModule) := m.absAttrs.map (·.id)

def effectiveRefs {α : Type} (ms : List LanguageModule)
    (ids : LanguageModule → List String) (required optional : LanguageModule → List (String × α)) :=
  ms.flatMap required ++ (ms.flatMap optional).filter (fun r => r.1 ∈ ms.flatMap ids)

abbrev effectiveAttrs (ms : List LanguageModule) :=
  effectiveRefs ms attrIdsOf LanguageModule.attrDomainRefinements LanguageModule.optionalAttrDomains
abbrev effectiveSites (ms : List LanguageModule) :=
  effectiveRefs ms siteIdsOf LanguageModule.siteTermRefinements LanguageModule.optionalSiteTerms

structure LanguageFamily where
  fm : FeatureModel
  modules : List LanguageModule
  deriving DecidableEq, Repr

def moduleActive (m : LanguageModule) (c : Config) : Bool :=
  evalBExpr m.activation c

end HybridPLCore
