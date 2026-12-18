/-
  HybridPLCore.Formula: Inspectable propositional feature expressions (BExpr),
  validated feature universes, and semantic evaluation lemmas.
-/

namespace HybridPLCore

abbrev FeatureId := String

inductive BExpr where
  | const (b : Bool)
  | var (f : FeatureId)
  | not (e : BExpr)
  | and (e1 e2 : BExpr)
  | or (e1 e2 : BExpr)
  deriving DecidableEq, Repr

def BExpr.implies (e1 e2 : BExpr) : BExpr :=
  BExpr.or (BExpr.not e1) e2

abbrev Config := FeatureId → Bool

def evalBExpr (e : BExpr) (c : Config) : Bool :=
  match e with
  | .const b => b
  | .var f => c f
  | .not e1 => !evalBExpr e1 c
  | .and e1 e2 => evalBExpr e1 c && evalBExpr e2 c
  | .or e1 e2 => evalBExpr e1 c || evalBExpr e2 c

def bAndList (es : List BExpr) : BExpr :=
  es.foldr BExpr.and (.const true)

def bOrList (es : List BExpr) : BExpr :=
  es.foldr BExpr.or (.const false)

structure FeatureModel where
  featureSet : List FeatureId
  constraint : BExpr
  deriving DecidableEq, Repr

def BExpr.vars (e : BExpr) : List FeatureId :=
  match e with
  | .const _ => []
  | .var f => [f]
  | .not e1 => e1.vars
  | .and e1 e2 => e1.vars ++ e2.vars
  | .or e1 e2 => e1.vars ++ e2.vars

def WellScopedBExpr (fm : FeatureModel) (e : BExpr) : Prop :=
  ∀ f ∈ e.vars, f ∈ fm.featureSet

def ValidConfig (fm : FeatureModel) (c : Config) : Prop :=
  WellScopedBExpr fm fm.constraint ∧
  (∀ f, f ∉ fm.featureSet → c f = false) ∧
  evalBExpr fm.constraint c = true

theorem evalBExpr_implies (e1 e2 : BExpr) (c : Config) :
    evalBExpr (BExpr.implies e1 e2) c = true ↔
      (evalBExpr e1 c = true → evalBExpr e2 c = true) := by
  simp only [BExpr.implies, evalBExpr, Bool.or_eq_true, Bool.not_eq_true']
  cases evalBExpr e1 c <;> cases evalBExpr e2 c <;> simp

theorem evalBExpr_bAndList (es : List BExpr) (c : Config) :
    evalBExpr (bAndList es) c = true ↔ ∀ e ∈ es, evalBExpr e c = true := by
  induction es with
  | nil => simp [bAndList, evalBExpr]
  | cons x xs ih =>
    simp only [bAndList, List.foldr_cons, evalBExpr, Bool.and_eq_true, List.mem_cons]
    constructor
    · rintro ⟨hx, hxs⟩ e (rfl | he)
      · exact hx
      · exact ih.mp hxs e he
    · intro h
      exact ⟨h x (Or.inl rfl), ih.mpr (fun e he => h e (Or.inr he))⟩

theorem evalBExpr_bOrList (es : List BExpr) (c : Config) :
    evalBExpr (bOrList es) c = true ↔ ∃ e ∈ es, evalBExpr e c = true := by
  induction es with
  | nil => simp [bOrList, evalBExpr]
  | cons x xs ih =>
    simp only [bOrList, List.foldr_cons, evalBExpr, Bool.or_eq_true, List.mem_cons]
    constructor
    · rintro (hx | hxs)
      · exact ⟨x, Or.inl rfl, hx⟩
      · rcases ih.mp hxs with ⟨e, he, h⟩
        exact ⟨e, Or.inr he, h⟩
    · rintro ⟨e, rfl | he, h⟩
      · exact Or.inl h
      · exact Or.inr (ih.mpr ⟨e, he, h⟩)

theorem evalBExpr_eq_of_agree {e : BExpr} {c1 c2 : Config}
    (h : ∀ f ∈ e.vars, c1 f = c2 f) :
    evalBExpr e c1 = evalBExpr e c2 := by
  induction e with
  | const _ => rfl
  | var f => exact h f (by simp [BExpr.vars])
  | not e1 ih =>
    simp only [evalBExpr]
    rw [ih (fun f hf => h f (by simpa [BExpr.vars] using hf))]
  | and e1 e2 ih1 ih2 =>
    simp only [evalBExpr]
    rw [ih1 (fun f hf => h f (by simp [BExpr.vars, hf])),
        ih2 (fun f hf => h f (by simp [BExpr.vars, hf]))]
  | or e1 e2 ih1 ih2 =>
    simp only [evalBExpr]
    rw [ih1 (fun f hf => h f (by simp [BExpr.vars, hf])),
        ih2 (fun f hf => h f (by simp [BExpr.vars, hf]))]

def BEquiv (fm : FeatureModel) (e1 e2 : BExpr) : Prop :=
  ∀ c, ValidConfig fm c → evalBExpr e1 c = evalBExpr e2 c

def BImplies (fm : FeatureModel) (e1 e2 : BExpr) : Prop :=
  ∀ c, ValidConfig fm c → evalBExpr e1 c = true → evalBExpr e2 c = true

theorem evalBExpr_congr_of_wellScoped {fm : FeatureModel} {e : BExpr} {c1 c2 : Config}
    (hws : WellScopedBExpr fm e) (hagree : ∀ f ∈ fm.featureSet, c1 f = c2 f) :
    evalBExpr e c1 = evalBExpr e c2 :=
  evalBExpr_eq_of_agree (fun f hf => hagree f (hws f hf))

end HybridPLCore
