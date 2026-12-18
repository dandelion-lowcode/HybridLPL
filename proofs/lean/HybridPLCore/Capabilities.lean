/-
  HybridPLCore.Capabilities: Capability summary extracted from a HybridLanguage
  and compositional interface algebra (composeCap).
-/
import HybridPLCore.LanguageSyntax
import HybridPLCore.Composition

namespace HybridPLCore

structure ToolCapSummary where
  toolId : ToolId
  domainClass : ClassId
  initAttrs : List AttrId
  initRefs : List RefId
  /-- Graphical operation: it initializes a reference by drawing an edge to a displayed node. -/
  graphical : Bool := false
  deriving DecidableEq, Repr

structure SiteCapSummary where
  siteId : SiteId
  refId : RefId
  targetClass : ClassId
  terminals : List TerminalKind
  deriving DecidableEq, Repr

structure CapInterface where
  classReps : List ClassId
  attrReps : List AttrId
  refReps : List RefId
  constructors : List ToolCapSummary
  sites : List SiteCapSummary
  scopes : List ScopeBinding
  deriving DecidableEq, Repr

def CapInterface.empty : CapInterface :=
  { classReps := []
    attrReps := []
    refReps := []
    constructors := []
    sites := []
    scopes := [] }

def composeCap (c1 c2 : CapInterface) : CapInterface :=
  { classReps := c1.classReps ++ c2.classReps
    attrReps := c1.attrReps ++ c2.attrReps
    refReps := c1.refReps ++ c2.refReps
    constructors := c1.constructors ++ c2.constructors
    sites := c1.sites ++ c2.sites
    scopes := c1.scopes ++ c2.scopes }

def extractGraphCap (G : GraphicalSyntax) : CapInterface :=
  { classReps := G.nodeMappings.map (·.domainClass) ++ G.edgeMappings.map (·.domainClass)
    attrReps := G.nodeMappings.flatMap (·.labels) ++ G.edgeMappings.flatMap (·.labels)
    refReps := G.edgeMappings.flatMap fun e => [e.sourceRef, e.targetRef]
    constructors := G.tools.map fun t =>
      { toolId := t.id
        domainClass := t.domainClass
        initAttrs := t.inits.map Prod.fst
        initRefs := t.refInits
        graphical := true }
    sites := []
    scopes := [] }

def extractTextCap (T : TextualSyntax) : CapInterface :=
  { classReps := T.productions.map (·.semanticType)
    attrReps := T.productions.flatMap fun p => p.assigns.map (·.attr)
    refReps := T.productions.flatMap fun p => p.sites.map (·.ref)
    constructors := T.productions.map fun p =>
      { toolId := p.id
        domainClass := p.semanticType
        initAttrs := p.assigns.map (·.attr)
        initRefs := p.sites.map (·.ref) }
    sites := T.productions.flatMap fun p => p.sites.map fun s =>
      { siteId := s.id
        refId := s.ref
        targetClass := s.targetClass
        terminals := s.terminals }
    scopes := [] }

def extractCap (L : HybridLanguage) : CapInterface :=
  let gCap := extractGraphCap L.graph
  let tCap := extractTextCap L.text
  { classReps := gCap.classReps ++ tCap.classReps
    attrReps := gCap.attrReps ++ tCap.attrReps
    refReps := gCap.refReps ++ tCap.refReps
    constructors := gCap.constructors ++ tCap.constructors
    sites := gCap.sites ++ tCap.sites
    scopes := L.integ.scopes }

/-- Reference edges contribute no capability fact: graphical capability extraction ignores them. -/
theorem extractGraphCap_refEdges (G : GraphicalSyntax) (rs : List RefEdgeMapping) :
    extractGraphCap {G with refEdgeMappings := rs} = extractGraphCap G := rfl

theorem extractCap_withRefEdges (L : HybridLanguage) (rs : List RefEdgeMapping) :
    extractCap (L.withRefEdges rs) = extractCap L := rfl

theorem composeCap_assoc (a b c : CapInterface) :
    composeCap (composeCap a b) c = composeCap a (composeCap b c) := by
  simp [composeCap, List.append_assoc]

theorem composeCap_empty_left (a : CapInterface) :
    composeCap CapInterface.empty a = a := by
  cases a; simp [composeCap, CapInterface.empty]

theorem composeCap_empty_right (a : CapInterface) :
    composeCap a CapInterface.empty = a := by
  cases a; simp [composeCap, CapInterface.empty]

end HybridPLCore
