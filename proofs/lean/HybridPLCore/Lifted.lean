/-
  HybridPLCore.Lifted: 150% variability-aware language representation
  with explicit BExpr guards on every declaration and refinement.
-/
import HybridPLCore.Modules

namespace HybridPLCore

abbrev Guarded (α : Type) := BExpr × α

structure LiftedLanguage where
  classes : List (Guarded ClassDecl)
  attrs : List (Guarded AttrDecl)
  disjAttrInvs : List (Guarded DisjAttrInv)
  refs : List (Guarded RefDecl)
  nodeMappings : List (Guarded NodeMapping)
  edgeMappings : List (Guarded EdgeMapping)
  refEdgeMappings : List (Guarded RefEdgeMapping)
  tools : List (Guarded CreateTool)
  predefinedTerminals : List (Guarded TerminalKind)
  productions : List (Guarded Production)
  attachments : List (Guarded DocAttachment)
  scopes : List (Guarded ScopeBinding)
  repReqs : List (Guarded RepReq)
  constrReqs : List (Guarded ConstrReq)
  addrReqs : List (Guarded AddrReq)
  internalAttrs : List (Guarded AttrId)
  siteTermRefinements : List (Guarded (SiteId × List TerminalKind))
  attrDomainRefinements : List (Guarded (AttrId × LexDomain))
  deriving DecidableEq, Repr

def tagContributions {α : Type} (ms : List LanguageModule) (f : LanguageModule → List α) :=
  ms.flatMap fun m => (f m).map fun x => (m.activation,x)

def guardOptional {α : Type} (providers : List (Guarded String)) (rs : List (Guarded (String × α))) :=
  rs.map fun (g,r) => (BExpr.and g (bOrList (providers.filterMap fun (h,k) =>
    if k = r.1 then some h else none)), r)

def liftRefs {α : Type} (ms : List LanguageModule) (ids : LanguageModule → List String)
    (required optional : LanguageModule → List (String × α)) :=
  tagContributions ms required ++ guardOptional (tagContributions ms ids) (tagContributions ms optional)

def liftModules (ms : List LanguageModule) : LiftedLanguage :=
  let tag {α : Type} (f : LanguageModule → List α) : List (Guarded α) :=
    ms.flatMap fun m => (f m).map (fun x => (m.activation, x))
  { classes := tag (·.absClasses)
    attrs := tag (·.absAttrs)
    disjAttrInvs := tag (·.disjAttrInvs)
    refs := tag (·.absRefs)
    nodeMappings := tag (·.nodeMappings)
    edgeMappings := tag (·.edgeMappings)
    refEdgeMappings := tag (·.refEdgeMappings)
    tools := tag (·.tools)
    predefinedTerminals := tag (·.predefinedTerminals)
    productions := tag (·.productions)
    attachments := tag (·.attachments)
    scopes := tag (·.scopes)
    repReqs := tag (·.repReqs)
    constrReqs := tag (·.constrReqs)
    addrReqs := tag (·.addrReqs)
    internalAttrs := tag (·.internalAttrs)
    siteTermRefinements := liftRefs ms siteIdsOf (·.siteTermRefinements) (·.optionalSiteTerms)
    attrDomainRefinements := liftRefs ms attrIdsOf (·.attrDomainRefinements) (·.optionalAttrDomains) }

def liftFamily (fam : LanguageFamily) : LiftedLanguage :=
  liftModules fam.modules

end HybridPLCore
