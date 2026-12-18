/-
  HybridPLCore.GuardedCollections: Generic algebra over variability-aware
  collections `List (Guarded α)` and exact Boolean specialization/evaluation
  correspondence theorems.
-/
import HybridPLCore.Specialization

namespace HybridPLCore

def guardMap {α β : Type} (f : α → β) (xs : List (Guarded α)) : List (Guarded β) :=
  xs.map fun (g, x) => (g, f x)

def guardFilter {α : Type} (p : α → Bool) (xs : List (Guarded α)) : List (Guarded α) :=
  xs.filter fun (_, x) => p x

def guardAppend {α : Type} (xs ys : List (Guarded α)) : List (Guarded α) :=
  xs ++ ys

def guardStrengthen {α : Type} (g0 : BExpr) (xs : List (Guarded α)) : List (Guarded α) :=
  xs.map fun (g, x) => (BExpr.and g0 g, x)

def guardFlatMap {α β : Type} (f : α → List (Guarded β)) (xs : List (Guarded α)) : List (Guarded β) :=
  xs.flatMap fun (g, x) => guardStrengthen g (f x)

def symAny {α : Type} (xs : List (Guarded α)) (p : α → BExpr) : BExpr :=
  match xs with
  | [] => .const false
  | (g, x) :: rest => BExpr.or (BExpr.and g (p x)) (symAny rest p)

def symAll {α : Type} (xs : List (Guarded α)) (p : α → BExpr) : BExpr :=
  match xs with
  | [] => .const true
  | (g, x) :: rest => BExpr.and (BExpr.implies g (p x)) (symAll rest p)

def symFindOrDefault {α : Type} (xs : List (Guarded α)) (pred : α → Bool)
    (k : α → BExpr) (d : BExpr) : BExpr :=
  match xs with
  | [] => d
  | (g, x) :: rest =>
    if pred x then
      BExpr.or (BExpr.and g (k x)) (BExpr.and (BExpr.not g) (symFindOrDefault rest pred k d))
    else
      symFindOrDefault rest pred k d

theorem filterGuarded_nil {α : Type} (c : Config) :
    filterGuarded ([] : List (Guarded α)) c = [] := rfl

theorem filterGuarded_cons {α : Type} (g : BExpr) (x : α) (rest : List (Guarded α)) (c : Config) :
    filterGuarded ((g, x) :: rest) c =
      if evalBExpr g c then x :: filterGuarded rest c else filterGuarded rest c := by
  cases hg : evalBExpr g c <;> simp [filterGuarded, hg]

theorem filterGuarded_guardMap {α β : Type} (f : α → β) (xs : List (Guarded α)) (c : Config) :
    filterGuarded (guardMap f xs) c = (filterGuarded xs c).map f := by
  induction xs with
  | nil => rfl
  | cons gx rest ih =>
    rcases gx with ⟨g, x⟩
    change filterGuarded ((g, f x) :: guardMap f rest) c = (filterGuarded ((g, x) :: rest) c).map f
    cases hg : evalBExpr g c <;> simp [filterGuarded_cons, hg, ih]

theorem filterGuarded_guardFilter {α : Type} (p : α → Bool) (xs : List (Guarded α)) (c : Config) :
    filterGuarded (guardFilter p xs) c = (filterGuarded xs c).filter p := by
  induction xs with
  | nil => rfl
  | cons gx rest ih =>
    rcases gx with ⟨g, x⟩
    by_cases hp : p x = true
    · have h1 : guardFilter p ((g, x) :: rest) = (g, x) :: guardFilter p rest := by
        simp [guardFilter, hp]
      rw [h1, filterGuarded_cons, filterGuarded_cons]
      cases hg : evalBExpr g c <;> simp [hp, ih]
    · have hpf : p x = false := Bool.eq_false_iff.mpr hp
      have h1 : guardFilter p ((g, x) :: rest) = guardFilter p rest := by
        simp [guardFilter, hpf]
      rw [h1, filterGuarded_cons]
      cases hg : evalBExpr g c <;> simp [hpf, ih]

theorem filterGuarded_guardAppend {α : Type} (xs ys : List (Guarded α)) (c : Config) :
    filterGuarded (guardAppend xs ys) c = filterGuarded xs c ++ filterGuarded ys c := by
  simp [guardAppend, filterGuarded, List.filter_append, List.map_append]

theorem filterGuarded_guardStrengthen {α : Type} (g0 : BExpr) (xs : List (Guarded α)) (c : Config) :
    filterGuarded (guardStrengthen g0 xs) c =
      if evalBExpr g0 c then filterGuarded xs c else [] := by
  induction xs with
  | nil => simp [guardStrengthen, filterGuarded]
  | cons gx rest ih =>
    rcases gx with ⟨g, x⟩
    change filterGuarded ((BExpr.and g0 g, x) :: guardStrengthen g0 rest) c = _
    rw [filterGuarded_cons, filterGuarded_cons]
    cases hg0 : evalBExpr g0 c <;> cases hg : evalBExpr g c <;>
      simp [evalBExpr, hg0, hg, ih]

theorem filterGuarded_guardFlatMap {α β : Type} (f : α → List (Guarded β))
    (xs : List (Guarded α)) (c : Config) :
    filterGuarded (guardFlatMap f xs) c =
      (filterGuarded xs c).flatMap (fun x => filterGuarded (f x) c) := by
  induction xs with
  | nil => rfl
  | cons gx rest ih =>
    rcases gx with ⟨g, x⟩
    simp only [guardFlatMap, List.flatMap_cons]
    rw [show guardStrengthen g (f x) ++ List.flatMap (fun p => guardStrengthen p.1 (f p.2)) rest =
        guardAppend (guardStrengthen g (f x)) (guardFlatMap f rest) from rfl]
    rw [filterGuarded_guardAppend, filterGuarded_guardStrengthen, filterGuarded_cons]
    cases hg : evalBExpr g c <;> simp [ih]

theorem eval_symAny {α : Type} (xs : List (Guarded α)) (p : α → BExpr) (c : Config) :
    evalBExpr (symAny xs p) c = (filterGuarded xs c).any (fun x => evalBExpr (p x) c) := by
  induction xs with
  | nil => simp [symAny, filterGuarded, evalBExpr]
  | cons gx rest ih =>
    rcases gx with ⟨g, x⟩
    cases hg : evalBExpr g c <;> simp [symAny, filterGuarded_cons, evalBExpr, hg, ih]

theorem eval_symAll {α : Type} (xs : List (Guarded α)) (p : α → BExpr) (c : Config) :
    evalBExpr (symAll xs p) c = (filterGuarded xs c).all (fun x => evalBExpr (p x) c) := by
  induction xs with
  | nil => simp [symAll, filterGuarded, evalBExpr]
  | cons gx rest ih =>
    rcases gx with ⟨g, x⟩
    cases hg : evalBExpr g c <;>
      simp [symAll, filterGuarded_cons, evalBExpr, BExpr.implies, hg, ih]

theorem eval_symFindOrDefault {α : Type} (xs : List (Guarded α)) (pred : α → Bool)
    (k : α → BExpr) (d : BExpr) (c : Config) :
    evalBExpr (symFindOrDefault xs pred k d) c =
      match (filterGuarded xs c).find? pred with
      | some x => evalBExpr (k x) c
      | none => evalBExpr d c := by
  induction xs with
  | nil => simp [symFindOrDefault, filterGuarded]
  | cons gx rest ih =>
    rcases gx with ⟨g, x⟩
    cases hg : evalBExpr g c <;> cases hp : pred x <;>
      simp [symFindOrDefault, filterGuarded_cons, evalBExpr, hg, hp, ih]

/-- Guard-aware symbolic identifier distinctness combinator. -/
def symDistinctIds : List (Guarded String) → BExpr
  | [] => .const true
  | (g, k) :: xs => .and (.implies g (.not (symAny xs fun j => .const (j == k)))) (symDistinctIds xs)

theorem eval_symDistinctIds (xs : List (Guarded String)) (c : Config) :
    evalBExpr (symDistinctIds xs) c = listIdsNodup (filterGuarded xs c) := by
  induction xs with
  | nil => rfl
  | cons gx rest ih =>
    rcases gx with ⟨g, k⟩
    cases hg : evalBExpr g c <;>
      simp [symDistinctIds, BExpr.implies, evalBExpr, eval_symAny, filterGuarded_cons,
        listIdsNodup, hg, ih]

end HybridPLCore
