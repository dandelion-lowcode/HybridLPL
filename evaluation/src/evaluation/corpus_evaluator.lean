import HybridPLCore.FeatureConstraints
import HybridPLCore.NestedModels
import Lean

open HybridPLCore Lean

/-- Realizability is decided by `checkRealizable` (`checkRealizable_iff`), so that `ExactFragment` of a product
    is decided directly: evaluating `symExactFragment` of the lifted product instead builds a formula that
    exhausts memory on large products. -/
instance (A : AbstractSyntax) : Decidable (RealizableSchema A) :=
  decidable_of_iff _ (checkRealizable_iff A)

private def outcomeName : Outcome → String
  | .compatible => "compatible"
  | .incompatible => "incompatible"
  | .undetermined => "undetermined"
  | .unsupported => "unsupported"

private def spellings : SemVal → List Spelling
  | .idVal n => [.identTok n, .quotedIdTok n]
  | .freeStr n => [.quotedFreeTok n]
  | .intVal n => [.intTok n]
  | .opaqueVal _ _ => []  -- opaque values have no spelling (`opaque_not_decodable`)

private def resolves (s : RefSite) (sc : ScopeBinding) (X : DomainModel)
    (u x : SemObj) : Bool :=
  match x.attrs sc.namingAttr with
  | none => false
  | some v => s.terminals.any fun t => (spellings v).any fun sp =>
      let resolvesObject := fun y : SemObj => acceptsSpelling t sp &&
        (decodeSpelling t sp == y.attrs sc.namingAttr) && inScopeRel sc.scope u y
      resolvesObject x && X.objs.all (fun y => !(y.cls == s.targetClass && resolvesObject y) || y.oid == x.oid)

private def modelJson (A : AbstractSyntax) (X : DomainModel) : Json :=
  toJson (X.objs.map fun o => Json.mkObj [
    ("oid", toJson o.oid), ("class", toJson o.cls), ("parent", toJson o.parent),
    ("attributes", Json.mkObj ((A.attrs.filter (·.owner == o.cls)).map fun a =>
      (a.id, toJson (reprStr (o.attrs a.id))))),
    ("references", Json.mkObj ((A.refs.filter (fun r => r.owner == o.cls && !r.isContainment)).map fun r =>
      (r.id, toJson (o.refs r.id))))])

/-! Computable canonical forests (the constructions of `NestedModels`, which the exactness theorems
    state existentially): `canonPos A (seeds A E)` has one top-level object per class, a second
    top-level object of every class of `E`, and their mandatory completions; `repOid P c` is the first
    object of class `c`. Models are forests (no root class). -/

private def witnesses (L : HybridLanguage) : List Json := Id.run do
  if !checkRealizable L.abs then return []
  let A := L.abs
  let mut result := []
  for req in L.intents.addrReqs do
    if !productAddrReqIncompat L req then continue
    for s in prodActiveSitesForRef L req.refId do
      for sc in L.integ.scopes.filter (fun sc => sc.siteId == s.id) do
        if productBindingBodyOk L s sc || sc.scope != .global then continue
        let some na := A.attrs.find? (fun a => a.id == sc.namingAttr) | continue
        let some r := A.refs.find? (fun r => r.id == s.ref) | continue
        let P := canonPos A (seeds A [])
        let target := repOid P s.targetClass
        let candidate : Option (String × List Pos × Nat × FlatPatch) :=
          if !s.terminals.any (domainLeq na.domain) then
            some ("lexical", P, target, .setVal target na.id (hardWitnessVal na.domain))
          else if !isAttrForcedPresent A na then
            some ("omission", P, target, .pattern target (fun k => k != na.id))
          else if !na.isUnique then
            -- two top-level objects of the target class with the same name (`nonUnique_collision_model`)
            let P2 := canonPos A (seeds A [s.targetClass])
            let α : Pos := ⟨s.targetClass, false, []⟩
            let β : Pos := ⟨s.targetClass, true, []⟩
            some ("collision", P2, P2.idxOf α,
              .setVal (P2.idxOf β) na.id (sampleValForDomain na.domain (P2.idxOf α + 1)))
          else none
        let some (kind, Q, tgt, patch) := candidate | continue
        let X := treeModel A patch Q
        let context := repOid Q r.owner
        let some u := X.objs.find? (fun o => o.oid == context) | continue
        let some x := X.objs.find? (fun o => o.oid == tgt) | continue
        if resolves s sc X u x then panic! "Constructed witness resolves"
        result := result ++ [Json.mkObj [
          ("kind", toJson kind), ("site", toJson s.id), ("binding", toJson sc.id),
          ("size", toJson X.objs.length), ("bound", toJson (modelBound A)),
          ("context", toJson context), ("target", toJson tgt), ("objects", modelJson A X)]]
  return result

private def report (index : Nat) (L : HybridLanguage) : IO Unit := do
  IO.println (Json.mkObj [
    ("index", toJson index),
    ("realizable", toJson (checkRealizable L.abs)),
    ("wellFormed", toJson (decide (WellFormed L))),
    ("exact", toJson (decide (ExactFragment L))),
    ("outcome", toJson (outcomeName (analyzeProduct L))),
    ("witnesses", toJson (witnesses L))]).compress

