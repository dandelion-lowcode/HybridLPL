/-
  HybridPLCore.Initialization: Independent semantics of initialization adequacy
  and the insufficiency of aggregate initialization across separate constructors.
-/
import HybridPLCore.Reachability
import HybridPLCore.Capabilities

namespace HybridPLCore

/-- Mandatory attributes of `cid`, declared or inherited. -/
def mandAttrsOf (A : AbstractSyntax) (cid : ClassId) : List AttrId :=
  (A.attrs.filter (fun a => A.conforms cid a.owner && a.required && !a.hasDefault)).map (·.id)

/-- Mandatory non-containment references of `cid`, declared or inherited. -/
def mandRefsOf (A : AbstractSyntax) (cid : ClassId) : List RefId :=
  (A.refs.filter (fun r => A.conforms cid r.owner && !r.isContainment && r.required)).map (·.id)

/-- Reference `rid` can be drawn: its target class is represented by an endpoint node mapping
    (of the target class or of a subclass), since an edge connects displayed endpoints only. -/
def RefDrawn (L : HybridLanguage) (rid : RefId) : Prop :=
  ∃ r ∈ L.abs.refs, r.id = rid ∧
    ∃ n ∈ L.graph.nodeMappings, n.isEndpoint = true ∧ L.abs.conforms n.domainClass r.target = true

/-- Constructor `o` initializes every mandatory feature of its class; a graphical operation
    initializes a reference only if the reference can be drawn (`drawn`). -/
def ConstructorAdequate (A : AbstractSyntax) (drawn : RefId → Prop) (o : ToolCapSummary) : Prop :=
  (∀ a ∈ mandAttrsOf A o.domainClass, a ∈ o.initAttrs) ∧
  (∀ r ∈ mandRefsOf A o.domainClass, r ∈ o.initRefs ∧ (o.graphical = true → drawn r))

/-- A constructor is one graphical tool or one reachable grammar production.
    The footprint records the writes of that individual operation. -/
def EnabledOperation (L : HybridLanguage) (o : ToolCapSummary) : Prop :=
  (∃ t ∈ L.graph.tools, o = ⟨t.id, t.domainClass, t.inits.map Prod.fst, t.refInits, true⟩) ∨
  (∃ p ∈ L.text.productions, Reachable L p.id ∧
    o = ⟨p.id, p.semanticType, p.assigns.map (·.attr), p.sites.map (·.ref), false⟩)

def InitSatisfied (L : HybridLanguage) (req : ConstrReq) : Prop :=
  let enabled := fun o => EnabledOperation L o ∧ o.domainClass = req.classId
  match req.mode with
  | .atLeastOne => ∃ o, enabled o ∧ ConstructorAdequate L.abs (RefDrawn L) o
  | .everyEnabled => (∃ o, enabled o) ∧ ∀ o, enabled o → ConstructorAdequate L.abs (RefDrawn L) o

def SemanticInitAdequacyOk (L : HybridLanguage) : Prop :=
  ∀ req ∈ L.intents.constrReqs, InitSatisfied L req

/-- If every constructor of a non-empty list is adequate, some constructor is adequate
    (`everyEnabled` implies `atLeastOne`). -/
theorem everyEnabled_implies_atLeastOne (A : AbstractSyntax) (drawn : RefId → Prop)
    (ops : List ToolCapSummary)
    (hne : ops ≠ []) (hall : ∀ o ∈ ops, ConstructorAdequate A drawn o) :
    ∃ o ∈ ops, ConstructorAdequate A drawn o := by
  cases ops with
  | nil => contradiction
  | cons o os => exact ⟨o, List.mem_cons_self, hall o List.mem_cons_self⟩

private def aggTestA : AbstractSyntax :=
  { classes := [{ id := "Person" }]
    attrs := [
      { id := "name", owner := "Person", domain := .id, required := true, hasDefault := false, isUnique := false },
      { id := "age", owner := "Person", domain := .eint, required := true, hasDefault := false, isUnique := false }
    ]
    refs := [] }

private def aggTestO1 : ToolCapSummary :=
  { toolId := "t_graph", domainClass := "Person", initAttrs := ["name"], initRefs := [] }

private def aggTestO2 : ToolCapSummary :=
  { toolId := "t_text", domainClass := "Person", initAttrs := ["age"], initRefs := [] }

/-- Insufficiency of aggregate initialization across separate constructors. -/
theorem aggregate_init_insufficient :
    (∀ a ∈ mandAttrsOf aggTestA "Person", a ∈ aggTestO1.initAttrs ∨ a ∈ aggTestO2.initAttrs) ∧
    ¬ ConstructorAdequate aggTestA (fun _ => True) aggTestO1 ∧
    ¬ ConstructorAdequate aggTestA (fun _ => True) aggTestO2 := by
  refine ⟨?_, ?_, ?_⟩
  · intro a ha
    simp [aggTestA, mandAttrsOf, AbstractSyntax.conforms] at ha
    rcases ha with rfl | rfl <;> simp [aggTestO1, aggTestO2]
  · intro ⟨h, _⟩
    have hage : "age" ∈ mandAttrsOf aggTestA "Person" := by decide
    have := h "age" hage
    simp [aggTestO1] at this
  · intro ⟨h, _⟩
    have hname : "name" ∈ mandAttrsOf aggTestA "Person" := by decide
    have := h "name" hname
    simp [aggTestO2] at this

end HybridPLCore
