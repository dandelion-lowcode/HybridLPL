/-
  HybridPLCore.Outcomes: Four-way compatibility outcome algebra with strict precedence
  INCOMPATIBLE > UNSUPPORTED > UNDETERMINED > COMPATIBLE (an established incompatibility is
  reported even when unsupported constructs occur elsewhere), exhaustive partition,
  and full 6-pair mutual disjointness.
-/
import HybridPLCore.Formula

namespace HybridPLCore

inductive Outcome where
  | unsupported
  | incompatible
  | undetermined
  | compatible
  deriving DecidableEq, Repr

def combineOutcomes (u i d : Bool) : Outcome :=
  if i then .incompatible
  else if u then .unsupported
  else if d then .undetermined
  else .compatible

structure SymOutcomes where
  uCond : BExpr
  iCond : BExpr
  dCond : BExpr
  deriving DecidableEq, Repr

def evalSymOutcomes (so : SymOutcomes) (c : Config) : Outcome :=
  combineOutcomes (evalBExpr so.uCond c) (evalBExpr so.iCond c) (evalBExpr so.dCond c)

def phiI (so : SymOutcomes) : BExpr := so.iCond
def phiU (so : SymOutcomes) : BExpr := BExpr.and (BExpr.not so.iCond) so.uCond
def phiD (so : SymOutcomes) : BExpr := BExpr.and (BExpr.not so.uCond) (BExpr.and (BExpr.not so.iCond) so.dCond)
def phiC (so : SymOutcomes) : BExpr := BExpr.and (BExpr.not so.uCond) (BExpr.and (BExpr.not so.iCond) (BExpr.not so.dCond))

theorem outcomePartition_exhaustive (so : SymOutcomes) (c : Config) :
    evalBExpr (phiU so) c = true ∨
    evalBExpr (phiI so) c = true ∨
    evalBExpr (phiD so) c = true ∨
    evalBExpr (phiC so) c = true := by
  simp only [phiU, phiI, phiD, phiC, evalBExpr, Bool.and_eq_true, Bool.not_eq_true']
  cases evalBExpr so.uCond c <;> cases evalBExpr so.iCond c <;> cases evalBExpr so.dCond c <;> simp

theorem outcomePartition_disjoint_UI (so : SymOutcomes) (c : Config) :
    ¬ (evalBExpr (phiU so) c = true ∧ evalBExpr (phiI so) c = true) := by
  simp only [phiU, phiI, evalBExpr, Bool.and_eq_true, Bool.not_eq_true']
  rintro ⟨⟨h1, _⟩, h2⟩; simp [h1] at h2

theorem outcomePartition_pairwise_disjoint (so : SymOutcomes) (c : Config) :
    ¬ (evalBExpr (phiU so) c = true ∧ evalBExpr (phiI so) c = true) ∧
    ¬ (evalBExpr (phiU so) c = true ∧ evalBExpr (phiD so) c = true) ∧
    ¬ (evalBExpr (phiU so) c = true ∧ evalBExpr (phiC so) c = true) ∧
    ¬ (evalBExpr (phiI so) c = true ∧ evalBExpr (phiD so) c = true) ∧
    ¬ (evalBExpr (phiI so) c = true ∧ evalBExpr (phiC so) c = true) ∧
    ¬ (evalBExpr (phiD so) c = true ∧ evalBExpr (phiC so) c = true) := by
  simp only [phiU, phiI, phiD, phiC, evalBExpr, Bool.and_eq_true, Bool.not_eq_true']
  cases evalBExpr so.uCond c <;> cases evalBExpr so.iCond c <;> cases evalBExpr so.dCond c <;> simp

theorem evalSymOutcomes_iff_phiU (so : SymOutcomes) (c : Config) :
    evalSymOutcomes so c = .unsupported ↔ evalBExpr (phiU so) c = true := by
  simp only [evalSymOutcomes, combineOutcomes, phiU, evalBExpr, Bool.and_eq_true, Bool.not_eq_true']
  cases evalBExpr so.uCond c <;> cases evalBExpr so.iCond c <;> cases evalBExpr so.dCond c <;> simp

theorem evalSymOutcomes_iff_phiI (so : SymOutcomes) (c : Config) :
    evalSymOutcomes so c = .incompatible ↔ evalBExpr (phiI so) c = true := by
  simp only [evalSymOutcomes, combineOutcomes, phiI]
  cases evalBExpr so.uCond c <;> cases evalBExpr so.iCond c <;> cases evalBExpr so.dCond c <;> simp

theorem evalSymOutcomes_iff_phiD (so : SymOutcomes) (c : Config) :
    evalSymOutcomes so c = .undetermined ↔ evalBExpr (phiD so) c = true := by
  simp only [evalSymOutcomes, combineOutcomes, phiD, evalBExpr, Bool.and_eq_true, Bool.not_eq_true']
  cases evalBExpr so.uCond c <;> cases evalBExpr so.iCond c <;> cases evalBExpr so.dCond c <;> simp

theorem evalSymOutcomes_iff_phiC (so : SymOutcomes) (c : Config) :
    evalSymOutcomes so c = .compatible ↔ evalBExpr (phiC so) c = true := by
  simp only [evalSymOutcomes, combineOutcomes, phiC, evalBExpr, Bool.and_eq_true, Bool.not_eq_true']
  cases evalBExpr so.uCond c <;> cases evalBExpr so.iCond c <;> cases evalBExpr so.dCond c <;> simp

end HybridPLCore
