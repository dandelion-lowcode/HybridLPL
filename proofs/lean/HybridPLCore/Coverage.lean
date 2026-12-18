/-
  HybridPLCore.Coverage: Independent semantics of structural representational
  coverage (`Represented`, `SemanticRepCoverageOk`) and its capability-level counterpart
  (`CapRepCoverageOk`).
-/
import HybridPLCore.Reachability
import HybridPLCore.Capabilities

namespace HybridPLCore

def Represented (L : HybridLanguage) (req : RepReq) : Prop :=
  match req.attrOpt with
  | none =>
    (∃ nm ∈ L.graph.nodeMappings, nm.domainClass = req.classId) ∨
    (∃ em ∈ L.graph.edgeMappings, em.domainClass = req.classId) ∨
    (∃ p ∈ L.text.productions, Reachable L p.id ∧ p.semanticType = req.classId)
  | some aid =>
    (∃ a ∈ L.abs.attrs, a.id = aid ∧ L.abs.conforms req.classId a.owner = true) ∧
    ((∃ nm ∈ L.graph.nodeMappings, aid ∈ nm.labels) ∨
     (∃ em ∈ L.graph.edgeMappings, aid ∈ em.labels) ∨
     (∃ p ∈ L.text.productions, Reachable L p.id ∧ ∃ aa ∈ p.assigns, aa.attr = aid))

def SemanticRepCoverageOk (L : HybridLanguage) : Prop :=
  ∀ req ∈ L.intents.repReqs, Represented L req

def CapRepCoverageOk (D : DesignIntentions) (cap : CapInterface) : Prop :=
  ∀ req ∈ D.repReqs,
    match req.attrOpt with
    | none => req.classId ∈ cap.classReps
    | some aid => aid ∈ cap.attrReps

end HybridPLCore
