/-
  HybridPLCore.SymbolicAnalysis: Compositional product and symbolic family
  compatibility analyzers built on `GuardedCollections` and `SymbolicCapabilities`,
  compiling `RealizableSchema` and constructive negative addressability
  conditions into `BExpr` formulas without configuration enumeration,
  together with the outcome part of the paper's Theorem 2 (Family-Based Correspondence,
  `eval_analyzeFamilySym_eq_analyzeProduct`).
-/
import HybridPLCore.SymbolicCapabilities
import HybridPLCore.Coverage
import HybridPLCore.CounterexampleBounds
import HybridPLCore.Outcomes

namespace HybridPLCore

/-! ## 1. Unconditional List Formula Combinators and Symbolic Refinements -/

def bAnyMap {α : Type} (xs : List α) (f : α → BExpr) : BExpr :=
  match xs with
  | [] => .const false
  | x :: rest => BExpr.or (f x) (bAnyMap rest f)

def bAllMap {α : Type} (xs : List α) (f : α → BExpr) : BExpr :=
  match xs with
  | [] => .const true
  | x :: rest => BExpr.and (f x) (bAllMap rest f)

@[simp] theorem eval_bAnyMap {α : Type} (xs : List α) (f : α → BExpr) (c : Config) :
    evalBExpr (bAnyMap xs f) c = xs.any (fun x => evalBExpr (f x) c) := by
  induction xs with
  | nil => rfl
  | cons x rest ih => simp [bAnyMap, evalBExpr, ih]

@[simp] theorem eval_bAllMap {α : Type} (xs : List α) (f : α → BExpr) (c : Config) :
    evalBExpr (bAllMap xs f) c = xs.all (fun x => evalBExpr (f x) c) := by
  induction xs with
  | nil => rfl
  | cons x rest ih => simp [bAllMap, evalBExpr, ih]

def symSiteTerminals (L : LiftedLanguage) (s : RefSite) (k : List TerminalKind → BExpr) : BExpr :=
  symFindOrDefault L.siteTermRefinements (fun r => r.1 == s.id) (fun r => k r.2) (k s.terminals)

theorem eval_symSiteTerminals (L : LiftedLanguage) (s : RefSite)
    (k : List TerminalKind → BExpr) (c : Config) :
    evalBExpr (symSiteTerminals L s k) c =
      evalBExpr (k (applySiteRefinementsToSite (filterGuarded L.siteTermRefinements c) s).terminals) c := by
  rw [symSiteTerminals, eval_symFindOrDefault, applySiteRefinementsToSite]
  cases (filterGuarded L.siteTermRefinements c).find? (fun r => r.1 == s.id) <;> rfl

def symAttrDomain (L : LiftedLanguage) (a : AttrDecl) (k : LexDomain → BExpr) : BExpr :=
  symFindOrDefault L.attrDomainRefinements (fun r => r.1 == a.id) (fun r => k r.2) (k a.domain)

theorem eval_symAttrDomain (L : LiftedLanguage) (a : AttrDecl)
    (k : LexDomain → BExpr) (c : Config) :
    evalBExpr (symAttrDomain L a k) c =
      evalBExpr (k (applyAttrRefinements (filterGuarded L.attrDomainRefinements c) a).domain) c := by
  rw [symAttrDomain, eval_symFindOrDefault, applyAttrRefinements]
  cases (filterGuarded L.attrDomainRefinements c).find? (fun r => r.1 == a.id) <;> rfl

/-- Symbolic domain of a tool input after refinement (the same lookup as `symAttrDomain`). -/
def symInitDomain (L : LiftedLanguage) (i : AttrId × LexDomain) (k : LexDomain → BExpr) : BExpr :=
  symFindOrDefault L.attrDomainRefinements (fun r => r.1 == i.1) (fun r => k r.2) (k i.2)

theorem eval_symInitDomain (L : LiftedLanguage) (i : AttrId × LexDomain)
    (k : LexDomain → BExpr) (c : Config) :
    evalBExpr (symInitDomain L i k) c =
      evalBExpr (k (applyInitRefinements (filterGuarded L.attrDomainRefinements c) i).2) c := by
  rw [symInitDomain, eval_symFindOrDefault, applyInitRefinements]
  cases (filterGuarded L.attrDomainRefinements c).find? (fun r => r.1 == i.1) <;> rfl

private theorem find_map_applyAttrRefinements (refs : List (AttrId × LexDomain))
    (xs : List AttrDecl) (aid : AttrId) :
    (xs.map (applyAttrRefinements refs)).find? (fun a => a.id == aid) =
      (xs.find? (fun a => a.id == aid)).map (applyAttrRefinements refs) := by
  induction xs with
  | nil => rfl
  | cons a rest ih =>
    by_cases h : (a.id == aid) = true
    · simp [List.find?_cons_of_pos, h]
    · have hf : (a.id == aid) = false := Bool.eq_false_iff.mpr h
      simp [List.find?_cons_of_neg, hf, ih]

/-! ## 2. Named Product-Level Boolean Compatibility Predicates -/

/-- Binding `sc` belongs to an active site of a reference with an addressability intention:
    only such bindings can affect an obligation. -/
def scopeOnIntendedSite (L : HybridLanguage) (sc : ScopeBinding) : Bool :=
  L.intents.addrReqs.any (fun areq =>
    (prodActiveSitesForRef L areq.refId).any (fun s => s.id == sc.siteId))

theorem scopeOnIntendedSite_of_site {L : HybridLanguage} {req : AddrReq} {s : RefSite}
    {sc : ScopeBinding} (hreq : req ∈ L.intents.addrReqs)
    (hs : s ∈ prodActiveSitesForRef L req.refId) (hsid : sc.siteId = s.id) :
    scopeOnIntendedSite L sc = true := by
  simp only [scopeOnIntendedSite, List.any_eq_true, beq_iff_eq]
  exact ⟨req, hreq, s, hs, hsid.symm⟩

/-- The naming attribute of binding `sc` has a supported naming domain (identifier or string).
    An undeclared naming attribute is not a domain limitation: it fails the binding instead. -/
def namingDomainSupported (L : HybridLanguage) (sc : ScopeBinding) : Bool :=
  match L.abs.attrs.find? (fun a => a.id == sc.namingAttr) with
  | none => true
  | some na => na.domain.isSupportedNaming

/-- Unsupported: a binding on an intended site that is non-global or names by an unsupported
    domain (integers, opaque datatypes), or a reachable site using an undeclared terminal.
    Bindings of other sites affect no obligation and are ignored. -/
def productUnsupported (L : HybridLanguage) : Bool :=
  L.integ.scopes.any (fun sc =>
    (sc.scope != .global || !namingDomainSupported L sc) && scopeOnIntendedSite L sc) ||
  (prodReachableProds L).any (fun p =>
    p.sites.any (fun s =>
      !s.terminals.all (fun t => L.text.predefinedTerminals.any (fun pt => pt == t))))

def productRepFail (L : HybridLanguage) (req : RepReq) : Bool :=
  match req.attrOpt with
  | none => !(prodReachableClassReps L).any (· == req.classId)
  | some aid => !(prodReachableAttrReps L).any (· == aid)

/-- Executable `RefDrawn`. -/
def refDrawn (L : HybridLanguage) (rid : RefId) : Bool :=
  L.abs.refs.any (fun r => r.id == rid &&
    L.graph.nodeMappings.any (fun n => n.isEndpoint && L.abs.conforms n.domainClass r.target))

theorem refDrawn_iff (L : HybridLanguage) (rid : RefId) : refDrawn L rid = true ↔ RefDrawn L rid := by
  simp [refDrawn, RefDrawn, List.any_eq_true]

def productConstructorAdequate (L : HybridLanguage) (cls : ClassId) (o : ToolCapSummary) : Bool :=
  (mandAttrsOf L.abs cls).all (fun a => o.initAttrs.any (· == a)) &&
  (mandRefsOf L.abs cls).all (fun r => o.initRefs.any (· == r) && (!o.graphical || refDrawn L r))

def productConstrReqFail (L : HybridLanguage) (creq : ConstrReq) : Bool :=
  let ops := (prodReachableConstructors L).filter (fun o => o.domainClass == creq.classId)
  match creq.mode with
  | .atLeastOne => !(ops.any (productConstructorAdequate L creq.classId))
  | .everyEnabled =>
    !(ops.any (fun _ => true)) || !(ops.all (productConstructorAdequate L creq.classId))

/-- Attribute/uniqueness/lexical body of `BindingDesignOk` for binding `sc` at site `s`. -/
def productBindingBodyOk (L : HybridLanguage) (s : RefSite) (sc : ScopeBinding) : Bool :=
  match L.abs.attrs.find? (fun a => a.id == sc.namingAttr) with
  | none => false
  | some na =>
    L.abs.inherits s.targetClass na.owner &&
    isAttrForcedPresent L.abs na &&
    na.isUnique &&
    s.terminals.any (fun t => domainLeq na.domain t)

/-- Sufficient design contract (`SiteDesignOk`) for unique global addressability at site `s`. -/
def productSiteDesignOk (L : HybridLanguage) (s : RefSite) : Bool :=
  L.integ.scopes.any fun sc =>
    (sc.siteId == s.id && sc.scope == .global) && productBindingBodyOk L s sc

/-- Definite single-site addressability incompatibility:
    either `s` has no scope binding at all, or `L.abs` belongs to `RealizableSchema`
    and every scope binding for `s` is global yet fails `productBindingBodyOk`
    (guaranteeing a constructive admissible counterexample of size `≤ modelBound L.abs`). -/
def productSiteIncompat (L : HybridLanguage) (s : RefSite) : Bool :=
  !(L.integ.scopes.any (fun sc => sc.siteId == s.id)) ||
  (checkRealizable L.abs &&
   L.integ.scopes.all (fun sc =>
     !(sc.siteId == s.id) ||
       (sc.scope == .global && namingDomainSupported L sc && !productBindingBodyOk L s sc)))

/-- Executable `TwEligible`, restricted to bindings naming by a supported domain: attribute `na`
    is named by a global binding of an active site of `areq.refId`, is inherited by the site's
    target class, is a key, and some terminal of the site covers its domain. -/
def productTwEligible (L : HybridLanguage) (areq : AddrReq) (na : AttrDecl) : Bool :=
  (prodActiveSitesForRef L areq.refId).any fun s =>
    L.integ.scopes.any fun sc =>
      (sc.siteId == s.id && sc.scope == .global && sc.namingAttr == na.id) &&
      (namingDomainSupported L sc &&
       (L.abs.inherits s.targetClass na.owner &&
        (na.isUnique &&
         s.terminals.any (fun t => domainLeq na.domain t))))

/-- Executable `TwGuaranteed`: an eligible attribute is mandatory without default, or a presence
    invariant of a class inherited by the target class of an active site lists only eligible
    attributes. -/
def productTwGuaranteed (L : HybridLanguage) (areq : AddrReq) : Bool :=
  L.abs.attrs.any (fun na => (na.required && !na.hasDefault) && productTwEligible L areq na) ||
  L.abs.disjAttrInvs.any (fun inv =>
    (prodActiveSitesForRef L areq.refId).any (fun s => L.abs.inherits s.targetClass inv.cls) &&
    inv.attrs.all (fun k => L.abs.attrs.any (fun na => na.id == k && productTwEligible L areq na)))

/-- Every binding of every active site of `areq.refId` is global and names by a supported domain. -/
def productTwBindingsOk (L : HybridLanguage) (areq : AddrReq) : Bool :=
  (prodActiveSitesForRef L areq.refId).all fun s =>
    L.integ.scopes.all fun sc =>
      !(sc.siteId == s.id) || (sc.scope == .global && namingDomainSupported L sc)

/-- Definite target-wise incompatibility: some site is active, `L.abs` belongs to
    `RealizableSchema`, the bindings of the active sites are global with supported naming
    domains, and `productTwGuaranteed` fails (guaranteeing a constructive admissible
    counterexample of size `≤ modelBound L.abs`). -/
def productTwIncompat (L : HybridLanguage) (areq : AddrReq) : Bool :=
  (prodActiveSitesForRef L areq.refId).any (fun _ => true) && checkRealizable L.abs &&
  productTwBindingsOk L areq && !productTwGuaranteed L areq

/-- Definite addressability incompatibility (distinguishing `everyActiveSite`,
    `someActiveSiteAllTargets`, and `everyTargetSomeSite`). -/
def productAddrReqIncompat (L : HybridLanguage) (areq : AddrReq) : Bool :=
  let sites := prodActiveSitesForRef L areq.refId
  let noSite := !(sites.any (fun _ => true))
  (areq.requireSite && noSite) ||
  match areq.mode with
  | .everyActiveSite => sites.any (productSiteIncompat L)
  | .someActiveSiteAllTargets => !noSite && sites.all (productSiteIncompat L)
  | .everyTargetSomeSite => productTwIncompat L areq

/-- Conservative undeterminedness when the sufficient uniqueness/totality conditions are not
    statically established. -/
def productAddrReqUndeterm (L : HybridLanguage) (areq : AddrReq) : Bool :=
  let sites := prodActiveSitesForRef L areq.refId
  match areq.mode with
  | .everyActiveSite => !(sites.all (productSiteDesignOk L))
  | .someActiveSiteAllTargets =>
    sites.any (fun _ => true) && !(sites.any (productSiteDesignOk L))
  | .everyTargetSomeSite =>
    sites.any (fun _ => true) && !productTwGuaranteed L areq

/-- Executable 4-way product compatibility analyzer. -/
def analyzeProduct (L : HybridLanguage) : Outcome :=
  let unsup := productUnsupported L
  let incompat :=
    L.intents.repReqs.any (productRepFail L) ||
    L.intents.constrReqs.any (productConstrReqFail L) ||
    L.intents.addrReqs.any (productAddrReqIncompat L)
  let undeterm := L.intents.addrReqs.any (productAddrReqUndeterm L)
  combineOutcomes unsup incompat undeterm

/-! ## 3. Symbolic Family Formulas and Primitive Correspondence Theorems -/

def symScopeOnIntendedSite (L : LiftedLanguage) (sc : ScopeBinding) : BExpr :=
  symAny L.addrReqs (fun areq =>
    symAny (symActiveSitesForRef L areq.refId) (fun s => .const (s.id == sc.siteId)))

theorem eval_symScopeOnIntendedSite (L : LiftedLanguage) (sc : ScopeBinding) (c : Config) :
    evalBExpr (symScopeOnIntendedSite L sc) c = scopeOnIntendedSite (specializeLifted L c) sc := by
  have hadd : (specializeLifted L c).intents.addrReqs = filterGuarded L.addrReqs c := rfl
  simp only [symScopeOnIntendedSite, scopeOnIntendedSite, eval_symAny, hadd]
  congr 1; funext areq
  rw [← filterGuarded_symActiveSitesForRef L areq.refId c, List.any_map]
  simp [Function.comp_def, applySiteRefinementsToSite_id, evalBExpr]

def symNamingDomainSupported (L : LiftedLanguage) (sc : ScopeBinding) : BExpr :=
  symFindOrDefault L.attrs (fun a => a.id == sc.namingAttr)
    (fun na => symAttrDomain L na (fun d => .const d.isSupportedNaming)) (.const true)

theorem eval_symNamingDomainSupported (L : LiftedLanguage) (sc : ScopeBinding) (c : Config) :
    evalBExpr (symNamingDomainSupported L sc) c = namingDomainSupported (specializeLifted L c) sc := by
  simp only [symNamingDomainSupported, namingDomainSupported, eval_symFindOrDefault]
  have hat : (specializeLifted L c).abs.attrs =
      (filterGuarded L.attrs c).map (applyAttrRefinements (filterGuarded L.attrDomainRefinements c)) := rfl
  rw [hat, find_map_applyAttrRefinements]
  cases (filterGuarded L.attrs c).find? (fun a => a.id == sc.namingAttr) with
  | none => rfl
  | some na => simp [eval_symAttrDomain, evalBExpr]

def symUnsup (L : LiftedLanguage) : BExpr :=
  BExpr.or
    (symAny L.scopes (fun sc => BExpr.and
      (BExpr.or (.const (sc.scope != .global)) (BExpr.not (symNamingDomainSupported L sc)))
      (symScopeOnIntendedSite L sc)))
    (symAny (symReachableProds L) fun p =>
      bAnyMap p.sites fun s =>
        symSiteTerminals L s fun ts =>
          BExpr.not (bAllMap ts fun t =>
            symAny L.predefinedTerminals (fun pt => .const (pt == t))))

theorem eval_symUnsup (L : LiftedLanguage) (c : Config) :
    evalBExpr (symUnsup L) c = productUnsupported (specializeLifted L c) := by
  simp only [symUnsup, productUnsupported, evalBExpr, eval_symAny, eval_bAnyMap,
    eval_symSiteTerminals, eval_bAllMap, eval_symScopeOnIntendedSite, eval_symNamingDomainSupported]
  have h1 : (specializeLifted L c).integ.scopes = filterGuarded L.scopes c := rfl
  have h2 : (specializeLifted L c).text.predefinedTerminals = filterGuarded L.predefinedTerminals c := rfl
  rw [h1, h2, ← filterGuarded_symReachableProds L c, List.any_map]
  congr 1
  congr 1; funext p
  simp only [Function.comp_apply, applySiteRefinements_sites, List.any_map]
  rfl

def symRepFail (L : LiftedLanguage) (req : RepReq) : BExpr :=
  match req.attrOpt with
  | none => BExpr.not (symAny (symReachableClassReps L) (fun cid => .const (cid == req.classId)))
  | some aid => BExpr.not (symAny (symReachableAttrReps L) (fun a => .const (a == aid)))

theorem eval_symRepFail (L : LiftedLanguage) (req : RepReq) (c : Config) :
    evalBExpr (symRepFail L req) c = productRepFail (specializeLifted L c) req := by
  unfold symRepFail productRepFail
  cases req.attrOpt <;>
    simp [evalBExpr, eval_symAny,
      filterGuarded_symReachableClassReps, filterGuarded_symReachableAttrReps]

theorem eval_symRepFail_iff (L : LiftedLanguage) (c : Config) (req : RepReq) :
    evalBExpr (symRepFail L req) c = true ↔
      productRepFail (specializeLifted L c) req = true := by
  rw [eval_symRepFail]

/-- Symbolic `refDrawn`: the guards of the endpoint node mappings of a class conforming to the
    reference target. -/
def symRefDrawn (L : LiftedLanguage) (rid : RefId) : BExpr :=
  symAny L.refs fun r => .and (.const (r.id == rid))
    (symAny L.nodeMappings fun n => .and (.const n.isEndpoint) (symConforms L n.domainClass r.target))

theorem eval_symRefDrawn (L : LiftedLanguage) (rid : RefId) (c : Config) :
    evalBExpr (symRefDrawn L rid) c = refDrawn (specializeLifted L c) rid := by
  simp only [symRefDrawn, refDrawn, evalBExpr, eval_symAny, eval_symConforms]
  rfl

def symToolAdequate (L : LiftedLanguage) (cls : ClassId) (o : ToolCapSummary) : BExpr :=
  BExpr.and
    (symAll (symMandAttrs L cls) (fun a => .const (o.initAttrs.any (· == a))))
    (symAll (symMandRefs L cls) (fun r =>
      .and (.const (o.initRefs.any (· == r))) (.or (.const !o.graphical) (symRefDrawn L r))))

theorem eval_symToolAdequate (L : LiftedLanguage) (cls : ClassId) (o : ToolCapSummary) (c : Config) :
    evalBExpr (symToolAdequate L cls o) c =
      productConstructorAdequate (specializeLifted L c) cls o := by
  simp [symToolAdequate, productConstructorAdequate, evalBExpr, eval_symAll,
    filterGuarded_symMandAttrs, filterGuarded_symMandRefs, eval_symRefDrawn]

def symConstrReqFail (L : LiftedLanguage) (creq : ConstrReq) : BExpr :=
  let ops := guardFilter (fun o => o.domainClass == creq.classId) (symReachableConstructors L)
  match creq.mode with
  | .atLeastOne => BExpr.not (symAny ops (symToolAdequate L creq.classId))
  | .everyEnabled =>
    BExpr.or
      (BExpr.not (symAny ops (fun _ => .const true)))
      (BExpr.not (symAll ops (symToolAdequate L creq.classId)))

theorem eval_symConstrReqFail (L : LiftedLanguage) (creq : ConstrReq) (c : Config) :
    evalBExpr (symConstrReqFail L creq) c =
      productConstrReqFail (specializeLifted L c) creq := by
  unfold symConstrReqFail productConstrReqFail
  cases creq.mode <;>
    simp [evalBExpr, eval_symAny, eval_symAll,
      filterGuarded_guardFilter, filterGuarded_symReachableConstructors, eval_symToolAdequate]

/-- Exactly `n` of the guarded elements are active. -/
def symCountEq {α : Type} : List (Guarded α) → Nat → BExpr
  | [], n => .const (n == 0)
  | (g, _) :: rest, 0 => .and (.not g) (symCountEq rest 0)
  | (g, _) :: rest, n + 1 =>
    .or (.and g (symCountEq rest n)) (.and (.not g) (symCountEq rest (n + 1)))

@[simp] theorem eval_symCountEq {α : Type} (xs : List (Guarded α)) (n : Nat) (c : Config) :
    evalBExpr (symCountEq xs n) c = ((filterGuarded xs c).length == n) := by
  induction xs generalizing n with
  | nil => cases n <;> simp [symCountEq, filterGuarded, evalBExpr]
  | cons gx rest ih =>
    rcases gx with ⟨g, x⟩
    cases n <;> cases hg : evalBExpr g c <;>
      simp [symCountEq, filterGuarded_cons, evalBExpr, hg, ih]

theorem filterGuarded_length_le {α : Type} (xs : List (Guarded α)) (c : Config) :
    (filterGuarded xs c).length ≤ xs.length := by
  simp only [filterGuarded, List.length_map]
  exact List.length_filter_le _ _

/-- Instantiates a length-indexed formula family at the number of active elements of `xs`
    (a case split over the possible counts): fuel-bounded product checks whose fuel is a
    product size are mirrored without enumerating configurations. -/
def symWithLength {α : Type} (xs : List (Guarded α)) (f : Nat → BExpr) : BExpr :=
  bAnyMap (List.range (xs.length + 1)) fun n => .and (symCountEq xs n) (f n)

theorem eval_symWithLength {α : Type} (xs : List (Guarded α)) (f : Nat → BExpr) (c : Config) :
    evalBExpr (symWithLength xs f) c = evalBExpr (f (filterGuarded xs c).length) c := by
  simp only [symWithLength, eval_bAnyMap, evalBExpr, eval_symCountEq]
  cases h : evalBExpr (f (filterGuarded xs c).length) c
  · apply List.any_eq_false.mpr
    intro n _ hn
    simp only [Bool.and_eq_true, beq_iff_eq] at hn
    obtain ⟨rfl, hn⟩ := hn
    rw [h] at hn; cases hn
  · apply List.any_eq_true.mpr
    exact ⟨_, List.mem_range.mpr (Nat.lt_succ_of_le (filterGuarded_length_le xs c)), by simp [h]⟩

/-- Symbolic `mandWalk`. -/
def symMandWalk (L : LiftedLanguage) : Nat → ClassId → BExpr
  | 0, _ => .const true
  | k + 1, c => symAny L.refs fun r =>
      .and (.const (r.isContainment && r.required && r.owner == c)) (symMandWalk L k r.target)

theorem eval_symMandWalk (L : LiftedLanguage) (cfg : Config) :
    ∀ (k : Nat) (c : ClassId), evalBExpr (symMandWalk L k c) cfg = mandWalk (specializeLifted L cfg).abs k c := by
  intro k
  induction k with
  | zero => intro c; rfl
  | succ k ih =>
    intro c
    simp only [symMandWalk, mandWalk, evalBExpr, eval_symAny, ih]
    rfl

/-- Symbolic compilation of `checkRealizable` into a `BExpr` without enumerating products. -/
def symRealizable (L : LiftedLanguage) : BExpr :=
  .and (.and (.and (.and (.and (.and (.and (.and (.and
    (symDistinctIds (guardMap ClassDecl.id L.classes))
    (symDistinctIds (guardMap AttrDecl.id L.attrs)))
    (symDistinctIds (guardMap RefDecl.id L.refs)))
    (symAll L.classes (fun cl => .const (!cl.isAbstract))))
    (symWithLength L.classes fun n => symAll L.classes (fun cl => .not (symMandWalk L n cl.id))))
    (symAll L.attrs (fun a => symAny L.classes (fun cl => .const (cl.id == a.owner)))))
    (symAll L.refs (fun r =>
      .and (symAny L.classes (fun cl => .const (cl.id == r.owner)))
           (symAny L.classes (fun cl => .const (cl.id == r.target))))))
    (symAll L.disjAttrInvs (fun inv =>
      .and (.const (inv.attrs != []))
        (bAllMap inv.attrs fun k => symAny L.attrs (fun a => .const (a.id == k && a.owner == inv.cls))))))
    (symAll L.classes (fun cl => .const cl.supers.isEmpty)))
    (symAll L.attrs (fun a => symAttrDomain L a (fun d => .const (!d.isOpaque || !a.isUnique))))

@[simp] theorem eval_symRealizable (L : LiftedLanguage) (c : Config) :
    evalBExpr (symRealizable L) c = checkRealizable (specializeLifted L c).abs := by
  have hcl : (specializeLifted L c).abs.classes = filterGuarded L.classes c := rfl
  simp only [symRealizable, evalBExpr, eval_symWithLength, eval_symAll,
    eval_symMandWalk, ← hcl]
  simp [checkRealizable, evalBExpr, eval_symDistinctIds,
    filterGuarded_guardMap, eval_symAny, specializeLifted,
    List.map_map, List.all_map, List.any_map, Function.comp_def,
    applyAttrRefinements_id, applyAttrRefinements_owner, eval_symAttrDomain,
    applyAttrRefinements_isUnique, eval_bAllMap]

def symAttrForcedPresent (L : LiftedLanguage) (na : AttrDecl) : BExpr :=
  .or
    (.const (na.required && !na.hasDefault))
    (symAny L.disjAttrInvs fun inv =>
      .const (inv.cls == na.owner && inv.attrs.all (· == na.id)))

@[simp] theorem eval_symAttrForcedPresent (L : LiftedLanguage) (na : AttrDecl) (c : Config) :
    evalBExpr (symAttrForcedPresent L na) c =
      isAttrForcedPresent (specializeLifted L c).abs
        (applyAttrRefinements (filterGuarded L.attrDomainRefinements c) na) := by
  simp [symAttrForcedPresent, isAttrForcedPresent, evalBExpr, eval_symAny, specializeLifted,
    applyAttrRefinements_required, applyAttrRefinements_hasDefault,
    applyAttrRefinements_owner, applyAttrRefinements_id]

def symBindingBodyOk (L : LiftedLanguage) (s : RefSite) (sc : ScopeBinding) : BExpr :=
  symFindOrDefault L.attrs (fun a => a.id == sc.namingAttr)
    (fun na =>
      BExpr.and (symInherits L s.targetClass na.owner)
        (BExpr.and
          (symAttrForcedPresent L na)
          (BExpr.and
            (.const na.isUnique)
            (symSiteTerminals L s fun ts =>
              symAttrDomain L na fun d =>
                .const (ts.any (fun t => domainLeq d t))))))
    (.const false)

theorem eval_symBindingBodyOk (L : LiftedLanguage) (s : RefSite) (sc : ScopeBinding) (c : Config) :
    evalBExpr (symBindingBodyOk L s sc) c =
      productBindingBodyOk (specializeLifted L c)
        (applySiteRefinementsToSite (filterGuarded L.siteTermRefinements c) s) sc := by
  simp only [symBindingBodyOk, productBindingBodyOk, eval_symFindOrDefault,
    applySiteRefinementsToSite_targetClass]
  have hat : (specializeLifted L c).abs.attrs =
      (filterGuarded L.attrs c).map (applyAttrRefinements (filterGuarded L.attrDomainRefinements c)) := rfl
  rw [hat, find_map_applyAttrRefinements]
  cases (filterGuarded L.attrs c).find? (fun a => a.id == sc.namingAttr) with
  | none => rfl
  | some na =>
    simp only [Option.map_some, applyAttrRefinements_owner, applyAttrRefinements_isUnique]
    simp only [evalBExpr, eval_symInherits, eval_symAttrForcedPresent,
      eval_symSiteTerminals, eval_symAttrDomain, Bool.and_assoc]

def symCheckSiteDesign (L : LiftedLanguage) (s : RefSite) : BExpr :=
  symAny L.scopes fun sc =>
    BExpr.and (.const (sc.siteId == s.id && sc.scope == .global)) (symBindingBodyOk L s sc)

theorem eval_symCheckSiteDesign (L : LiftedLanguage) (s : RefSite) (c : Config) :
    evalBExpr (symCheckSiteDesign L s) c =
      productSiteDesignOk (specializeLifted L c)
        (applySiteRefinementsToSite (filterGuarded L.siteTermRefinements c) s) := by
  simp only [symCheckSiteDesign, productSiteDesignOk, eval_symAny, evalBExpr,
    eval_symBindingBodyOk, applySiteRefinementsToSite_id]
  rfl

def symSiteIncompat (L : LiftedLanguage) (s : RefSite) : BExpr :=
  BExpr.or
    (BExpr.not (symAny L.scopes fun sc => .const (sc.siteId == s.id)))
    (BExpr.and
      (symRealizable L)
      (symAll L.scopes fun sc =>
        BExpr.or
          (.const (!(sc.siteId == s.id)))
          (BExpr.and (BExpr.and (.const (sc.scope == .global)) (symNamingDomainSupported L sc))
            (BExpr.not (symBindingBodyOk L s sc)))))

theorem eval_symSiteIncompat (L : LiftedLanguage) (s : RefSite) (c : Config) :
    evalBExpr (symSiteIncompat L s) c =
      productSiteIncompat (specializeLifted L c)
        (applySiteRefinementsToSite (filterGuarded L.siteTermRefinements c) s) := by
  simp only [symSiteIncompat, productSiteIncompat, evalBExpr, eval_symAny, eval_symAll,
    eval_symRealizable, eval_symBindingBodyOk, applySiteRefinementsToSite_id,
    eval_symNamingDomainSupported, Bool.and_assoc]
  rfl

def symTwEligible (L : LiftedLanguage) (areq : AddrReq) (na : AttrDecl) : BExpr :=
  symAny (symActiveSitesForRef L areq.refId) fun s =>
    symAny L.scopes fun sc =>
      BExpr.and (.const (sc.siteId == s.id && sc.scope == .global && sc.namingAttr == na.id))
        (BExpr.and (symNamingDomainSupported L sc)
          (BExpr.and (symInherits L s.targetClass na.owner)
            (BExpr.and (.const na.isUnique)
              (symSiteTerminals L s fun ts =>
                symAttrDomain L na fun d => .const (ts.any (fun t => domainLeq d t))))))

theorem eval_symTwEligible (L : LiftedLanguage) (areq : AddrReq) (na : AttrDecl) (c : Config) :
    evalBExpr (symTwEligible L areq na) c =
      productTwEligible (specializeLifted L c) areq
        (applyAttrRefinements (filterGuarded L.attrDomainRefinements c) na) := by
  simp only [symTwEligible, productTwEligible, eval_symAny,
    ← filterGuarded_symActiveSitesForRef L areq.refId c, List.any_map]
  congr 1; funext s
  simp only [Function.comp_apply]
  congr 1; funext sc
  simp only [evalBExpr, eval_symNamingDomainSupported, eval_symInherits, eval_symSiteTerminals,
    eval_symAttrDomain, applySiteRefinementsToSite_id, applySiteRefinementsToSite_targetClass,
    applyAttrRefinements_id, applyAttrRefinements_owner, applyAttrRefinements_isUnique]

def symTwGuaranteed (L : LiftedLanguage) (areq : AddrReq) : BExpr :=
  BExpr.or
    (symAny L.attrs fun na =>
      BExpr.and (.const (na.required && !na.hasDefault)) (symTwEligible L areq na))
    (symAny L.disjAttrInvs fun inv =>
      BExpr.and
        (symAny (symActiveSitesForRef L areq.refId) fun s => symInherits L s.targetClass inv.cls)
        (bAllMap inv.attrs fun k =>
          symAny L.attrs fun na => BExpr.and (.const (na.id == k)) (symTwEligible L areq na)))

theorem eval_symTwGuaranteed (L : LiftedLanguage) (areq : AddrReq) (c : Config) :
    evalBExpr (symTwGuaranteed L areq) c = productTwGuaranteed (specializeLifted L c) areq := by
  have hat : (specializeLifted L c).abs.attrs =
      (filterGuarded L.attrs c).map (applyAttrRefinements (filterGuarded L.attrDomainRefinements c)) := rfl
  have hinv : (specializeLifted L c).abs.disjAttrInvs = filterGuarded L.disjAttrInvs c := rfl
  simp only [symTwGuaranteed, productTwGuaranteed, evalBExpr, eval_symAny, eval_bAllMap,
    eval_symTwEligible, eval_symInherits, ← filterGuarded_symActiveSitesForRef L areq.refId c,
    List.any_map, hat, hinv, Function.comp_def, applyAttrRefinements_required,
    applyAttrRefinements_hasDefault, applyAttrRefinements_id, applySiteRefinementsToSite_targetClass]

def symTwBindingsOk (L : LiftedLanguage) (areq : AddrReq) : BExpr :=
  symAll (symActiveSitesForRef L areq.refId) fun s =>
    symAll L.scopes fun sc =>
      BExpr.or (.const (!(sc.siteId == s.id)))
        (BExpr.and (.const (sc.scope == .global)) (symNamingDomainSupported L sc))

theorem eval_symTwBindingsOk (L : LiftedLanguage) (areq : AddrReq) (c : Config) :
    evalBExpr (symTwBindingsOk L areq) c = productTwBindingsOk (specializeLifted L c) areq := by
  simp only [symTwBindingsOk, productTwBindingsOk, eval_symAll, evalBExpr,
    ← filterGuarded_symActiveSitesForRef L areq.refId c, List.all_map, Function.comp_def,
    eval_symNamingDomainSupported, applySiteRefinementsToSite_id]
  rfl

def symTwIncompat (L : LiftedLanguage) (areq : AddrReq) : BExpr :=
  BExpr.and
    (BExpr.and
      (BExpr.and (symAny (symActiveSitesForRef L areq.refId) (fun _ => .const true))
        (symRealizable L))
      (symTwBindingsOk L areq))
    (BExpr.not (symTwGuaranteed L areq))

theorem eval_symTwIncompat (L : LiftedLanguage) (areq : AddrReq) (c : Config) :
    evalBExpr (symTwIncompat L areq) c = productTwIncompat (specializeLifted L c) areq := by
  simp only [symTwIncompat, productTwIncompat, evalBExpr, eval_symAny, eval_symRealizable,
    eval_symTwBindingsOk, eval_symTwGuaranteed, ← filterGuarded_symActiveSitesForRef L areq.refId c,
    List.any_map, Function.comp_def]

def symAddrReqIncompat (L : LiftedLanguage) (areq : AddrReq) : BExpr :=
  let sites := symActiveSitesForRef L areq.refId
  let noSite := BExpr.not (symAny sites (fun _ => .const true))
  BExpr.or
    (BExpr.and (.const areq.requireSite) noSite)
    (match areq.mode with
     | .everyActiveSite => symAny sites (symSiteIncompat L)
     | .someActiveSiteAllTargets => BExpr.and (BExpr.not noSite) (symAll sites (symSiteIncompat L))
     | .everyTargetSomeSite => symTwIncompat L areq)

theorem eval_symAddrReqIncompat (L : LiftedLanguage) (areq : AddrReq) (c : Config) :
    evalBExpr (symAddrReqIncompat L areq) c =
      productAddrReqIncompat (specializeLifted L c) areq := by
  unfold symAddrReqIncompat productAddrReqIncompat
  cases areq.mode <;>
    simp [evalBExpr, eval_symAny, eval_symAll,
      ← filterGuarded_symActiveSitesForRef L areq.refId c, List.any_map, List.all_map,
      Function.comp_def, eval_symSiteIncompat, eval_symTwIncompat]

def symAddrReqUndeterm (L : LiftedLanguage) (areq : AddrReq) : BExpr :=
  let sites := symActiveSitesForRef L areq.refId
  let anySite := symAny sites (fun _ => .const true)
  match areq.mode with
  | .everyActiveSite => BExpr.not (symAll sites (symCheckSiteDesign L))
  | .someActiveSiteAllTargets =>
    BExpr.and anySite (BExpr.not (symAny sites (symCheckSiteDesign L)))
  | .everyTargetSomeSite =>
    BExpr.and anySite (BExpr.not (symTwGuaranteed L areq))

theorem eval_symAddrReqUndeterm (L : LiftedLanguage) (areq : AddrReq) (c : Config) :
    evalBExpr (symAddrReqUndeterm L areq) c =
      productAddrReqUndeterm (specializeLifted L c) areq := by
  unfold symAddrReqUndeterm productAddrReqUndeterm
  cases areq.mode <;>
    simp [evalBExpr, eval_symAny, eval_symAll,
      ← filterGuarded_symActiveSitesForRef L areq.refId c, List.any_map, List.all_map,
      Function.comp_def, eval_symCheckSiteDesign, eval_symTwGuaranteed]

/-! ## 4. Family-Level Symbolic Analyzer and Main Correspondence Theorem -/

/-- Symbolic family analyzer producing inspectable `BExpr` formulas for all 4 outcomes. -/
def analyzeFamilySym (L : LiftedLanguage) : SymOutcomes :=
  { uCond := symUnsup L
    iCond := BExpr.or
      (BExpr.or (symAny L.repReqs (symRepFail L)) (symAny L.constrReqs (symConstrReqFail L)))
      (symAny L.addrReqs (symAddrReqIncompat L))
    dCond := symAny L.addrReqs (symAddrReqUndeterm L) }

theorem eval_analyzeFamilySym_eq_specializeLifted (L : LiftedLanguage) (c : Config) :
    evalSymOutcomes (analyzeFamilySym L) c = analyzeProduct (specializeLifted L c) := by
  have hrep : (specializeLifted L c).intents.repReqs = filterGuarded L.repReqs c := rfl
  have hcon : (specializeLifted L c).intents.constrReqs = filterGuarded L.constrReqs c := rfl
  have hadd : (specializeLifted L c).intents.addrReqs = filterGuarded L.addrReqs c := rfl
  simp only [evalSymOutcomes, analyzeFamilySym, analyzeProduct, hrep, hcon, hadd, evalBExpr,
    eval_symUnsup, eval_symAny, eval_symRepFail, eval_symConstrReqFail,
    eval_symAddrReqIncompat, eval_symAddrReqUndeterm]

/--
  Theorem 2 (Family-Based Correspondence), outcome part (the composition-failure part is
  `symbolic_conflict_iff_failure`):
  Evaluating the symbolic `BExpr` outcomes produced by `analyzeFamilySym` on `liftFamily fam`
  at any configuration `c` yields the exact same `Outcome` as running `analyzeProduct` on
  the directly derived product `deriveProductDirect fam c`.
-/
theorem eval_analyzeFamilySym_eq_analyzeProduct (fam : LanguageFamily) (c : Config) :
    evalSymOutcomes (analyzeFamilySym (liftFamily fam)) c =
      analyzeProduct (deriveProductDirect fam c) := by
  rw [← specialize_lift_eq_deriveDirect fam c]
  exact eval_analyzeFamilySym_eq_specializeLifted (liftFamily fam) c

/-! ## 5. Executable-to-Relational Design Equivalence Lemmas -/

theorem productBindingBodyOk_implies_bindingDesignOk (L : HybridLanguage) (s : RefSite)
    (sc : ScopeBinding) (hsid : sc.siteId = s.id) (hglob : sc.scope = .global)
    (hok : productBindingBodyOk L s sc = true) :
    BindingDesignOk L s sc := by
  unfold productBindingBodyOk at hok
  cases hna : L.abs.attrs.find? (fun a => a.id == sc.namingAttr) with
  | none => simp [hna] at hok
  | some na =>
    simp only [hna, Bool.and_eq_true, List.any_eq_true] at hok
    rcases hok with ⟨⟨⟨hown, hforced⟩, huniq⟩, t, ht, hdleq⟩
    have hna_mem := List.mem_of_find?_eq_some hna
    have hna_id : na.id = sc.namingAttr :=
      beq_iff_eq.mp (List.find?_some (p := fun a : AttrDecl => a.id == sc.namingAttr) hna)
    exact ⟨hsid, hglob, na, hna_mem, hna_id, hown, hforced, huniq, t, ht, hdleq⟩

theorem bindingDesignOk_implies_productBindingBodyOk (L : HybridLanguage) (s : RefSite)
    (sc : ScopeBinding) (hids : (L.abs.attrs.map (·.id)).Nodup)
    (hok : BindingDesignOk L s sc) :
    sc.siteId = s.id ∧ sc.scope = .global ∧ productBindingBodyOk L s sc = true := by
  rcases hok with ⟨hsid, hglob, na, hna, hnaid, hown, hforced, huniq, t, ht, hdleq⟩
  refine ⟨hsid, hglob, ?_⟩
  unfold productBindingBodyOk
  rw [← hnaid, find_attr_id_eq_some_list L.abs.attrs hids hna]
  simp only [Bool.and_eq_true, List.any_eq_true]
  exact ⟨⟨⟨hown, hforced⟩, huniq⟩, t, ht, hdleq⟩

/-- Soundness of executable `productSiteDesignOk` wrt independent `SiteDesignOk`. -/
theorem productSiteDesignOk_implies_siteDesignOk (L : HybridLanguage) (s : RefSite)
    (hok : productSiteDesignOk L s = true) : SiteDesignOk L s := by
  simp only [productSiteDesignOk, List.any_eq_true, Bool.and_eq_true, beq_iff_eq] at hok
  obtain ⟨sc, hsc_mem, ⟨hsc_id, hglob⟩, hbody⟩ := hok
  exact ⟨sc, hsc_mem, productBindingBodyOk_implies_bindingDesignOk L s sc hsc_id hglob hbody⟩

theorem siteDesignOk_implies_productSiteDesignOk (L : HybridLanguage) (s : RefSite)
    (hids : (L.abs.attrs.map (·.id)).Nodup) (hok : SiteDesignOk L s) :
    productSiteDesignOk L s = true := by
  rcases hok with ⟨sc, hsc, hbok⟩
  obtain ⟨hsid, hglob, hbody⟩ := bindingDesignOk_implies_productBindingBodyOk L s sc hids hbok
  simp only [productSiteDesignOk, List.any_eq_true, Bool.and_eq_true, beq_iff_eq]
  exact ⟨sc, hsc, ⟨hsid, hglob⟩, hbody⟩

/-- Constructive negative soundness of `productSiteIncompat`: whenever `productSiteIncompat L s = true`
    for an active site `s` in a well-formed language, `SiteAddressed L s` is genuinely false. -/
theorem productSiteIncompat_refutes_siteAddressed (L : HybridLanguage)
    (wf : WellFormed L) {rid : RefId} {s : RefSite} (hs : s ∈ prodActiveSitesForRef L rid)
    (hinc : productSiteIncompat L s = true) :
    ¬ SiteAddressed L s := by
  rintro ⟨sc, hsc, hsid, hfor⟩
  simp only [productSiteIncompat, Bool.or_eq_true, Bool.and_eq_true, Bool.not_eq_true',
    List.any_eq_false, List.all_eq_true, beq_iff_eq] at hinc
  rcases hinc with hnone | ⟨hrealB, hall⟩
  · exact hnone sc hsc hsid
  · have hreal : RealizableSchema L.abs := (checkRealizable_iff L.abs).mp hrealB
    rcases hall sc hsc with hne | ⟨⟨hglob, _⟩, hbodyFalse⟩
    · simp [hsid] at hne
    · have hnotBok : ¬ BindingDesignOk L s sc := by
        intro hbok
        have ⟨_, _, hbodyTrue⟩ := bindingDesignOk_implies_productBindingBodyOk L s sc hreal.attrs_ids_nodup hbok
        rw [hbodyTrue] at hbodyFalse; cases hbodyFalse
      obtain ⟨p, hp, _, hsp, _⟩ := (mem_activeSite_iff L rid s).mp hs
      have hts : TypedSite L p s := (wf.2.2.2.2.2.1.1 p hp).2.2.2 s hsp
      obtain ⟨r, hr, hrid⟩ := hts.1
      obtain ⟨_, hrtgt, hnon⟩ := hts.2 r hr hrid
      obtain ⟨X, hadm, _, u, hctx, x, hx, hxcls, hnotRes⟩ :=
        not_bindingDesignOk_counterexample L s sc hreal hr hrid hrtgt hnon hsid hglob hnotBok
      exact hnotRes (hfor X hadm u hctx x hx (L.abs.conforms_of_eq hxcls))

/-- On `RealizableSchema L.abs` with global scopes naming by supported domains,
    `!productSiteDesignOk L s` implies `productSiteIncompat L s = true`. -/
theorem not_productSiteDesignOk_implies_incompat (L : HybridLanguage) (s : RefSite)
    (hreal : RealizableSchema L.abs)
    (hglob : ∀ sc ∈ L.integ.scopes, sc.siteId = s.id →
      sc.scope = .global ∧ namingDomainSupported L sc = true)
    (hnotOk : productSiteDesignOk L s = false) :
    productSiteIncompat L s = true := by
  simp only [productSiteDesignOk, List.any_eq_false, Bool.and_eq_true, beq_iff_eq] at hnotOk
  simp only [productSiteIncompat, Bool.or_eq_true, Bool.and_eq_true, List.all_eq_true]
  right
  refine ⟨(checkRealizable_iff L.abs).mpr hreal, ?_⟩
  intro sc hsc
  cases hsid : (sc.siteId == s.id) with
  | false => simp
  | true =>
    obtain ⟨hg, hn⟩ := hglob sc hsc (beq_iff_eq.mp hsid)
    cases hb : productBindingBodyOk L s sc with
    | false => simp [hg, hn]
    | true =>
      exfalso
      exact hnotOk sc hsc ⟨⟨beq_iff_eq.mp hsid, hg⟩, hb⟩

/-! ## 6. Executable-to-Relational Target-Wise Lemmas -/

theorem productTwEligible_sound (L : HybridLanguage) (areq : AddrReq) (na : AttrDecl)
    (h : productTwEligible L areq na = true) : TwEligible L areq na := by
  simp only [productTwEligible, List.any_eq_true, Bool.and_eq_true, beq_iff_eq] at h
  obtain ⟨s, hs, sc, hsc, ⟨⟨hsid, hglob⟩, hna⟩, _, hinh, huniq, t, ht, hdl⟩ := h
  exact ⟨s, hs, sc, hsc, hsid, hglob, hna, hinh, huniq, t, ht, hdl⟩

theorem productTwEligible_complete (L : HybridLanguage) (areq : AddrReq) (na : AttrDecl)
    (hsupp : ∀ s ∈ prodActiveSitesForRef L areq.refId, ∀ sc ∈ L.integ.scopes,
      sc.siteId = s.id → namingDomainSupported L sc = true)
    (h : TwEligible L areq na) : productTwEligible L areq na = true := by
  obtain ⟨s, hs, sc, hsc, hsid, hglob, hna, hinh, huniq, t, ht, hdl⟩ := h
  simp only [productTwEligible, List.any_eq_true, Bool.and_eq_true, beq_iff_eq]
  exact ⟨s, hs, sc, hsc, ⟨⟨hsid, hglob⟩, hna⟩, hsupp s hs sc hsc hsid, hinh, huniq, t, ht, hdl⟩

/-- Soundness of executable `productTwGuaranteed` wrt relational `TwGuaranteed`. -/
theorem productTwGuaranteed_sound (L : HybridLanguage) (areq : AddrReq)
    (h : productTwGuaranteed L areq = true) : TwGuaranteed L areq := by
  simp only [productTwGuaranteed, Bool.or_eq_true, Bool.and_eq_true, List.any_eq_true,
    List.all_eq_true, Bool.not_eq_true', beq_iff_eq] at h
  rcases h with ⟨na, hna, ⟨hreq, hndef⟩, helig⟩ | ⟨inv, hinv, ⟨s, hs, hinh⟩, hall⟩
  · exact Or.inl ⟨na, hna, hreq, hndef, productTwEligible_sound L areq na helig⟩
  · refine Or.inr ⟨inv, hinv, ⟨s, hs, hinh⟩, fun k hk => ?_⟩
    obtain ⟨na, hna, hid, helig⟩ := hall k hk
    exact ⟨na, hna, hid, productTwEligible_sound L areq na helig⟩

/-- Completeness of `productTwGuaranteed` when the bindings of the active sites name by
    supported domains. -/
theorem productTwGuaranteed_complete (L : HybridLanguage) (areq : AddrReq)
    (hsupp : ∀ s ∈ prodActiveSitesForRef L areq.refId, ∀ sc ∈ L.integ.scopes,
      sc.siteId = s.id → namingDomainSupported L sc = true)
    (h : TwGuaranteed L areq) : productTwGuaranteed L areq = true := by
  simp only [productTwGuaranteed, Bool.or_eq_true, Bool.and_eq_true, List.any_eq_true,
    List.all_eq_true, Bool.not_eq_true', beq_iff_eq]
  rcases h with ⟨na, hna, hreq, hndef, helig⟩ | ⟨inv, hinv, ⟨s, hs, hinh⟩, hall⟩
  · exact Or.inl ⟨na, hna, ⟨hreq, hndef⟩, productTwEligible_complete L areq na hsupp helig⟩
  · refine Or.inr ⟨inv, hinv, ⟨s, hs, hinh⟩, fun k hk => ?_⟩
    obtain ⟨na, hna, hid, helig⟩ := hall k hk
    exact ⟨na, hna, hid, productTwEligible_complete L areq na hsupp helig⟩

theorem productTwBindingsOk_iff (L : HybridLanguage) (areq : AddrReq) :
    productTwBindingsOk L areq = true ↔
      ∀ s ∈ prodActiveSitesForRef L areq.refId, ∀ sc ∈ L.integ.scopes, sc.siteId = s.id →
        sc.scope = .global ∧ namingDomainSupported L sc = true := by
  simp only [productTwBindingsOk, List.all_eq_true, Bool.or_eq_true, Bool.not_eq_true',
    Bool.and_eq_true, beq_iff_eq, beq_eq_false_iff_ne]
  constructor
  · intro h s hs sc hsc hsid
    rcases h s hs sc hsc with hne | hok
    · exact absurd hsid hne
    · exact hok
  · intro h s hs sc hsc
    by_cases hsid : sc.siteId = s.id
    · exact Or.inr (h s hs sc hsc hsid)
    · exact Or.inl hsid

/-- Constructive negative soundness of `productTwIncompat`: in a well-formed language, it yields
    a single admissible model of size `≤ modelBound L.abs` with an intended target that resolves uniquely
    at no active site through any binding. -/
theorem productTwIncompat_counterexample (L : HybridLanguage) (areq : AddrReq) (wf : WellFormed L)
    (h : productTwIncompat L areq = true) :
    prodActiveSitesForRef L areq.refId ≠ [] ∧
    ∃ X : DomainModel, Admissible L.abs X ∧
      X.objs.length ≤ modelBound L.abs ∧
      ∃ u, IsRefContextFor L.abs X areq.refId u ∧
        ∃ tgt ∈ L.abs.refs, tgt.id = areq.refId ∧
          ∃ x ∈ X.objs, x.cls = tgt.target ∧
            ∀ s ∈ prodActiveSitesForRef L areq.refId, ∀ sc ∈ L.integ.scopes, sc.siteId = s.id →
              ¬ ResolvesUniquelyAtSite L.abs s sc.scope sc.namingAttr X u x := by
  simp only [productTwIncompat, Bool.and_eq_true, Bool.not_eq_true'] at h
  obtain ⟨⟨⟨hany, hrealB⟩, hbind⟩, hnotG⟩ := h
  have hne : prodActiveSitesForRef L areq.refId ≠ [] := by
    intro he; rw [he] at hany; cases hany
  have hb := (productTwBindingsOk_iff L areq).mp hbind
  have hnot : ¬ TwGuaranteed L areq := fun hg => by
    rw [productTwGuaranteed_complete L areq
      (fun s hs sc hsc hsid => (hb s hs sc hsc hsid).2) hg] at hnotG
    cases hnotG
  exact ⟨hne, targetWise_counterexample L areq wf ((checkRealizable_iff L.abs).mp hrealB)
    (fun s hs sc hsc hsid => (hb s hs sc hsc hsid).1) hne hnot⟩

end HybridPLCore
