/-
  HybridPLCore.Reachability: Bounded grammar reachability on products vs.
  symbolic BExpr path-disjunction reachability on LiftedLanguage.
-/
import HybridPLCore.Specialization

namespace HybridPLCore

def prodStep (L : HybridLanguage) (reach : List ProdId) : List ProdId :=
  let allProds := L.text.productions
  let called := allProds.flatMap fun p =>
    if p.id ∈ reach then p.calls else []
  reach ++ called

def prodReachN : Nat → HybridLanguage → List ProdId → List ProdId
  | 0, _, reach => reach
  | n + 1, L, reach => prodReachN n L (prodStep L reach)

def prodReachableBound (bound : Nat) (L : HybridLanguage) : List ProdId :=
  let seeds := L.integ.attachments.map (·.entryProd)
  prodReachN bound L seeds

def prodReachable (L : HybridLanguage) : List ProdId :=
  prodReachableBound L.text.productions.length L

def symStep (L : LiftedLanguage) (reach : ProdId → BExpr) (p : ProdId) : BExpr :=
  let callEdges := L.productions.flatMap fun (g, pr) =>
    if p ∈ pr.calls then [BExpr.and g (reach pr.id)] else []
  BExpr.or (reach p) (bOrList callEdges)

def symReachN : Nat → LiftedLanguage → (ProdId → BExpr) → (ProdId → BExpr)
  | 0, _, reach => reach
  | n + 1, L, reach => symReachN n L (symStep L reach)

def symSeed (L : LiftedLanguage) (p : ProdId) : BExpr :=
  bOrList (L.attachments.flatMap fun (g, att) => if att.entryProd == p then [g] else [])

def symReachable (L : LiftedLanguage) (p : ProdId) : BExpr :=
  symReachN L.productions.length L (symSeed L) p

theorem eval_symSeed_iff_mem_attachments (L : LiftedLanguage) (c : Config) (p : ProdId) :
    evalBExpr (symSeed L p) c = true ↔
      p ∈ (specializeLifted L c).integ.attachments.map (·.entryProd) := by
  simp only [symSeed, evalBExpr_bOrList, specializeLifted, filterGuarded]
  simp only [List.mem_map, List.mem_flatMap, List.mem_filter]
  constructor
  · rintro ⟨e, ⟨⟨g, att⟩, hmem, he⟩, hev⟩
    by_cases heq : att.entryProd = p
    · subst heq
      simp only [beq_self_eq_true, ↓reduceIte, List.mem_singleton] at he
      subst he
      exact ⟨att, ⟨(e, att), ⟨hmem, hev⟩, rfl⟩, rfl⟩
    · have hne : (att.entryProd == p) = false := beq_false_of_ne heq
      simp [hne] at he
  · rintro ⟨att, ⟨⟨g, att'⟩, ⟨hmem, hev⟩, rfl⟩, rfl⟩
    refine ⟨g, ⟨(g, att'), hmem, ?_⟩, hev⟩
    simp

private theorem eval_symReachN_iff_prodReachN (n : Nat) (L : LiftedLanguage) (c : Config)
    (rSym : ProdId → BExpr) (rProd : List ProdId)
    (hBase : ∀ p, evalBExpr (rSym p) c = true ↔ p ∈ rProd) :
    ∀ p, evalBExpr (symReachN n L rSym p) c = true ↔ p ∈ prodReachN n (specializeLifted L c) rProd := by
  induction n generalizing rSym rProd with
  | zero => exact hBase
  | succ k ih =>
    intro p
    apply ih
    intro q
    simp only [symStep, prodStep, evalBExpr, Bool.or_eq_true, evalBExpr_bOrList, List.mem_append]
    rw [hBase q]
    simp only [specializeLifted, filterGuarded, List.mem_flatMap, List.mem_map, List.mem_filter]
    constructor
    · rintro (hq | ⟨e, ⟨⟨g, pr⟩, hpr, he⟩, hev⟩)
      · exact Or.inl hq
      · by_cases hqcall : q ∈ pr.calls
        · simp only [hqcall, ↓reduceIte, List.mem_singleton] at he
          subst he
          simp only [evalBExpr, Bool.and_eq_true] at hev
          right
          refine ⟨applySiteRefinements (filterGuarded L.siteTermRefinements c) pr, ?_, ?_⟩
          · refine ⟨pr, ⟨(g, pr), ⟨hpr, hev.1⟩, rfl⟩, rfl⟩
          · have hpr_in : pr.id ∈ rProd := (hBase pr.id).mp hev.2
            simp [applySiteRefinements, hpr_in, hqcall]
        · simp [hqcall] at he
    · rintro (hq | ⟨pr', ⟨pr, ⟨⟨g, pr0⟩, hpr, hev⟩, rfl⟩, hcall⟩)
      · exact Or.inl hq
      · right
        have hpr_eq : pr = pr0 := hev.symm
        subst hpr_eq
        by_cases hpid : pr.id ∈ rProd
        · have hq : q ∈ pr.calls := by simpa [applySiteRefinements, hpid] using hcall
          refine ⟨BExpr.and g (rSym pr.id), ⟨(g, pr), hpr.1, ?_⟩, ?_⟩
          · simp [hq]
          · simp [evalBExpr, hpr.2, (hBase pr.id).mpr hpid]
        · simp [applySiteRefinements, hpid] at hcall

/--
  Grammar reachability equivalence:
  Evaluating the symbolic path-disjunction reachability formula on a LiftedLanguage
  under c agrees iff with bounded BFS reachability at bound `L.productions.length`.
-/
theorem eval_symReachable_iff_prodReachableBound (L : LiftedLanguage) (c : Config) (p : ProdId) :
    evalBExpr (symReachable L p) c = true ↔
      p ∈ prodReachableBound L.productions.length (specializeLifted L c) := by
  unfold symReachable prodReachableBound
  exact eval_symReachN_iff_prodReachN L.productions.length L c (symSeed L)
    ((specializeLifted L c).integ.attachments.map (·.entryProd))
    (eval_symSeed_iff_mem_attachments L c) p

private theorem mem_prodStep_mono (L : HybridLanguage) (reach : List ProdId) {x : ProdId}
    (hx : x ∈ reach) : x ∈ prodStep L reach := by
  simp only [prodStep, List.mem_append]
  exact Or.inl hx

private theorem mem_prodStep_congr (L : HybridLanguage) {r1 r2 : List ProdId}
    (h : ∀ x, x ∈ r1 ↔ x ∈ r2) (x : ProdId) :
    x ∈ prodStep L r1 ↔ x ∈ prodStep L r2 := by
  simp only [prodStep, List.mem_append, List.mem_flatMap]
  apply or_congr (h x)
  constructor <;> rintro ⟨p, hp, hxp⟩ <;> refine ⟨p, hp, ?_⟩
  · by_cases hp1 : p.id ∈ r1
    · have hp2 : p.id ∈ r2 := (h p.id).mp hp1
      simp [hp1, hp2] at hxp ⊢; exact hxp
    · simp [hp1] at hxp
  · by_cases hp2 : p.id ∈ r2
    · have hp1 : p.id ∈ r1 := (h p.id).mpr hp2
      simp [hp1, hp2] at hxp ⊢; exact hxp
    · simp [hp2] at hxp

private theorem mem_prodReachN_congr (n : Nat) (L : HybridLanguage) {r1 r2 : List ProdId}
    (h : ∀ x, x ∈ r1 ↔ x ∈ r2) (x : ProdId) :
    x ∈ prodReachN n L r1 ↔ x ∈ prodReachN n L r2 := by
  induction n generalizing r1 r2 with
  | zero => exact h x
  | succ k ih => exact ih (mem_prodStep_congr L h)

private theorem filter_length_le_of_subset {α : Type} (xs : List α) (p q : α → Bool)
    (hsub : ∀ x ∈ xs, q x = true → p x = true) :
    (xs.filter q).length ≤ (xs.filter p).length := by
  induction xs with
  | nil => simp
  | cons b bs ihb =>
    have hsub' : ∀ x ∈ bs, q x = true → p x = true := fun x hx => hsub x (List.mem_cons_of_mem b hx)
    by_cases hqb : q b = true
    · have hpb : p b = true := hsub b List.mem_cons_self hqb
      simp only [List.filter_cons_of_pos hqb, List.filter_cons_of_pos hpb, List.length_cons]
      exact Nat.succ_le_succ (ihb hsub')
    · simp only [List.filter_cons_of_neg hqb]
      by_cases hpb : p b = true
      · simp only [List.filter_cons_of_pos hpb, List.length_cons]
        exact Nat.le_succ_of_le (ihb hsub')
      · simp only [List.filter_cons_of_neg hpb]
        exact ihb hsub'

private theorem filter_length_lt_of_subset {α : Type} (xs : List α) (p q : α → Bool)
    (hsub : ∀ x ∈ xs, q x = true → p x = true)
    (hwit : ∃ x ∈ xs, p x = true ∧ q x = false) :
    (xs.filter q).length < (xs.filter p).length := by
  induction xs with
  | nil => rcases hwit with ⟨_, h, _⟩; simp at h
  | cons a rest ih =>
    rcases hwit with ⟨w, hw, hpw, hqw⟩
    simp only [List.mem_cons] at hw
    by_cases hqa : q a = true
    · have hpa : p a = true := hsub a List.mem_cons_self hqa
      simp only [List.filter_cons_of_pos hqa, List.filter_cons_of_pos hpa, List.length_cons]
      rcases hw with rfl | hw
      · simp [hqa] at hqw
      · exact Nat.succ_lt_succ (ih (fun x hx => hsub x (List.mem_cons_of_mem a hx)) ⟨w, hw, hpw, hqw⟩)
    · simp only [List.filter_cons_of_neg hqa]
      by_cases hpa : p a = true
      · simp only [List.filter_cons_of_pos hpa, List.length_cons]
        exact Nat.lt_succ_of_le (filter_length_le_of_subset rest p q (fun x hx => hsub x (List.mem_cons_of_mem a hx)))
      · simp only [List.filter_cons_of_neg hpa]
        rcases hw with rfl | hw
        · simp [hpw] at hpa
        · exact ih (fun x hx => hsub x (List.mem_cons_of_mem a hx)) ⟨w, hw, hpw, hqw⟩

private theorem mem_prodStep_eq_of_no_new_prod (L : HybridLanguage) (reach : List ProdId)
    (hno : ∀ p ∈ L.text.productions, p.id ∈ prodStep L reach → p.id ∈ reach) (x : ProdId) :
    x ∈ prodStep L (prodStep L reach) ↔ x ∈ prodStep L reach := by
  constructor
  · intro hx
    rw [prodStep, List.mem_append, List.mem_flatMap] at hx
    rcases hx with hx | ⟨p, hp, hxp⟩
    · exact hx
    · by_cases hpin : p.id ∈ prodStep L reach
      · have hpin0 : p.id ∈ reach := hno p hp hpin
        simp only [hpin, ↓reduceIte] at hxp
        rw [prodStep, List.mem_append, List.mem_flatMap]
        exact Or.inr ⟨p, hp, by simp only [hpin0, ↓reduceIte]; exact hxp⟩
      · simp only [hpin, ↓reduceIte, List.not_mem_nil] at hxp
  · exact mem_prodStep_mono L (prodStep L reach)

private theorem prodReachN_prod_step_eq_of_ge (n : Nat) (L : HybridLanguage) (reach : List ProdId)
    (hlen : (L.text.productions.filter (fun p => !(p.id ∈ reach))).length ≤ n)
    (q : Production) (hq : q ∈ L.text.productions) :
    q.id ∈ prodReachN (n + 1) L reach ↔ q.id ∈ prodReachN n L reach := by
  induction n generalizing reach with
  | zero =>
    simp only [Nat.le_zero, List.length_eq_zero_iff, List.filter_eq_nil_iff,
      Bool.not_eq_true'] at hlen
    constructor
    · intro _
      by_cases hin : q.id ∈ reach
      · exact hin
      · exfalso; have := hlen q hq; simp [hin] at this
    · exact mem_prodStep_mono L reach
  | succ k ih =>
    by_cases hno : ∀ p ∈ L.text.productions, p.id ∈ prodStep L reach → p.id ∈ reach
    · have hstep : ∀ x, x ∈ prodStep L (prodStep L reach) ↔ x ∈ prodStep L reach :=
        mem_prodStep_eq_of_no_new_prod L reach hno
      exact mem_prodReachN_congr k L hstep q.id
    · have hex : ∃ p ∈ L.text.productions,
          (!(p.id ∈ reach)) = true ∧ (!(p.id ∈ prodStep L reach)) = false := by
        let bad := L.text.productions.filter (fun p => !(p.id ∈ reach) && (p.id ∈ prodStep L reach))
        have hbad : bad ≠ [] := by
          intro hemp
          apply hno
          intro p hp hpin
          by_cases hin : p.id ∈ reach
          · exact hin
          · exfalso
            have hmem : p ∈ bad := by
              simp only [bad, List.mem_filter, Bool.and_eq_true, Bool.not_eq_true']
              exact ⟨hp, by simp [hin], by simp [hpin]⟩
            simp [hemp] at hmem
        cases hbc : bad with
        | nil => contradiction
        | cons b bs =>
          have hb : b ∈ bad := by simp [hbc]
          simp only [bad, List.mem_filter, Bool.and_eq_true] at hb
          refine ⟨b, hb.1, ?_, ?_⟩
          · exact hb.2.1
          · by_cases h2 : b.id ∈ prodStep L reach
            · simp [h2]
            · simp [h2] at hb
      have hlt : (L.text.productions.filter (fun p => !(p.id ∈ prodStep L reach))).length <
          (L.text.productions.filter (fun p => !(p.id ∈ reach))).length := by
        apply filter_length_lt_of_subset _ _ _
        · intro p _ hp
          by_cases hpin : p.id ∈ prodStep L reach
          · simp [hpin] at hp
          · by_cases hin : p.id ∈ reach
            · exfalso; exact hpin (mem_prodStep_mono L reach hin)
            · simp [hin]
        · exact hex
      have hle' : (L.text.productions.filter (fun p => !(p.id ∈ prodStep L reach))).length ≤ k :=
        Nat.lt_succ_iff.mp (Nat.lt_of_lt_of_le hlt hlen)
      exact ih (prodStep L reach) hle'

theorem mem_prodReachableBound_iff_prodReachable (k : Nat) (L : HybridLanguage)
    (hk : L.text.productions.length ≤ k) (q : Production) (hq : q ∈ L.text.productions) :
    q.id ∈ prodReachableBound k L ↔ q.id ∈ prodReachable L := by
  unfold prodReachable prodReachableBound
  obtain ⟨m, rfl⟩ := Nat.exists_eq_add_of_le hk
  induction m with
  | zero => simp
  | succ m ih =>
    rw [← Nat.add_assoc]
    have hlen : (L.text.productions.filter (fun p => !(p.id ∈ (L.integ.attachments.map (·.entryProd))))).length ≤
        L.text.productions.length + m :=
      Nat.le_trans (List.length_filter_le _ _) (Nat.le_add_right _ _)
    exact (prodReachN_prod_step_eq_of_ge (L.text.productions.length + m) L
      (L.integ.attachments.map (·.entryProd)) hlen q hq).trans (ih (Nat.le_add_right _ _))


/-- Unbounded paths in the grammar of a closed product. -/
inductive Reachable (L : HybridLanguage) : ProdId → Prop where
  | entry (a : DocAttachment) (ha : a ∈ L.integ.attachments) : Reachable L a.entryProd
  | call (p : Production) (hp : p ∈ L.text.productions) (hr : Reachable L p.id)
      {q : ProdId} (hq : q ∈ p.calls) : Reachable L q

private theorem reachN_sound (n : Nat) (L : HybridLanguage) (r : List ProdId)
    (h : ∀ i ∈ r, Reachable L i) : ∀ i ∈ prodReachN n L r, Reachable L i := by
  induction n generalizing r with
  | zero => exact h
  | succ n ih =>
    apply ih
    intro i hi
    simp only [prodStep, List.mem_append, List.mem_flatMap] at hi
    rcases hi with hi | ⟨p, hp, hi⟩
    · exact h i hi
    · split at hi
      next hr => exact .call p hp (h _ hr) hi
      next => contradiction

private theorem reachN_succ (n : Nat) (L : HybridLanguage) (r : List ProdId) :
    prodReachN (n+1) L r = prodStep L (prodReachN n L r) := by
  induction n generalizing r with
  | zero => rfl
  | succ n ih => exact ih (prodStep L r)

private theorem bounded_of_path {L : HybridLanguage} {i : ProdId} (h : Reachable L i) :
    ∃ n, i ∈ prodReachableBound n L := by
  induction h with
  | entry a ha => exact ⟨0, List.mem_map.mpr ⟨_, ha, rfl⟩⟩
  | call p hp _ hi ih =>
    obtain ⟨n, hn⟩ := ih
    refine ⟨n+1, ?_⟩
    unfold prodReachableBound at *
    rw [reachN_succ, prodStep, List.mem_append, List.mem_flatMap]
    exact Or.inr ⟨p, hp, by simpa [hn] using hi⟩

private theorem bound_mono {L : HybridLanguage} {i : ProdId} {n k : Nat}
    (hn : i ∈ prodReachableBound n L) (hle : n ≤ k) : i ∈ prodReachableBound k L := by
  induction hle with
  | refl => exact hn
  | step _ ih => unfold prodReachableBound; rw [reachN_succ]; exact mem_prodStep_mono _ _ ih

theorem mem_prodReachable_iff (L : HybridLanguage) (p : Production) (hp : p ∈ L.text.productions) :
    p.id ∈ prodReachable L ↔ Reachable L p.id := by
  constructor
  · apply reachN_sound
    intro i hi
    obtain ⟨a, ha, rfl⟩ := List.mem_map.mp hi
    exact .entry a ha
  · intro h
    obtain ⟨n, hn⟩ := bounded_of_path h
    exact (mem_prodReachableBound_iff_prodReachable (max n L.text.productions.length) L
      (Nat.le_max_right ..) p hp).mp (bound_mono hn (Nat.le_max_left ..))

private theorem path_seed {L : HybridLanguage} {i : ProdId} (h : Reachable L i) :
    i ∈ L.integ.attachments.map (·.entryProd) ∨
    ∃ p ∈ L.text.productions, p.id ∈ L.integ.attachments.map (·.entryProd) := by
  induction h with
  | entry a ha => exact Or.inl (List.mem_map.mpr ⟨_, ha, rfl⟩)
  | call p hp _ _ ih => exact Or.inr (ih.elim (fun h => ⟨p,hp,h⟩) id)

/-- Characterization even for dangling identifiers in structurally invalid input. -/
theorem reachable_iff_mem (L : HybridLanguage) (i : ProdId) :
    Reachable L i ↔ i ∈ prodReachable L := by
  constructor
  · intro h
    cases h with
    | entry a ha =>
      exact bound_mono (n := 0) (List.mem_map.mpr ⟨a, ha, rfl⟩) (Nat.zero_le _)
    | call p hp hr hcall =>
      let seeds := L.integ.attachments.map (·.entryProd)
      have seeded : ∃ q ∈ L.text.productions, q.id ∈ seeds :=
        (path_seed hr).elim (fun h => ⟨p,hp,h⟩) id
      have hlt : (L.text.productions.filter (fun q => !(q.id ∈ seeds))).length <
          L.text.productions.length := by simpa using seeded
      have hmem := (mem_prodReachable_iff L p hp).mpr hr
      unfold prodReachable prodReachableBound at hmem ⊢
      change _ ∈ prodReachN _ L seeds at hmem ⊢
      cases hlen : L.text.productions.length with
      | zero => omega
      | succ n =>
        rw [hlen] at hmem
        have hprev := (prodReachN_prod_step_eq_of_ge n L seeds (by omega) p hp).mp hmem
        rw [reachN_succ, prodStep, List.mem_append, List.mem_flatMap]
        exact Or.inr ⟨p, hp, by simpa [hprev] using hcall⟩
  · apply reachN_sound
    intro k hk
    obtain ⟨a, ha, rfl⟩ := List.mem_map.mp hk
    exact .entry a ha

end HybridPLCore
