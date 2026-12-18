// Validation of multi-valued references (typing by conformance, lower bound >= 1 means nonempty,
// single-valued means at most one, numeric upper bounds, duplicates, dangling targets) and of presence
// invariants (descriptor PresenceConstraint), on the hand-written Petri-net descriptor.
import { describe, expect, test } from "bun:test";

import { EcoreSessionStore, type SemanticObjectDTO as StoreObjectInput } from "../ecore_store.js";
import { validateEcoreStore, validateSemanticStore } from "../validator.js";
import { petriDescriptor } from "./petri_fixture.js";

import type { AbstractModel } from "../types.js";

const d = petriDescriptor();
const abs = { session_class: d.session_class, classes: d.classes, integration: d.integration } as AbstractModel;
const txt = { rules: [] };

const place = (id: string, attrs: Record<string, unknown> = { tokens: 1 }): StoreObjectInput =>
  ({ id, className: "Place", origin: "graphical", attrs: { name: id, ...attrs }, refs: {} });
const sink = (id: string): StoreObjectInput =>
  ({ id, className: "Sink", origin: "graphical", attrs: { name: id, capacity: 2 }, refs: {} });
const gate = (id: string): StoreObjectInput => ({ id, className: "Gate", origin: "graphical", attrs: { name: id }, refs: {} });
const trans = (refs: StoreObjectInput["refs"]): StoreObjectInput =>
  ({ id: "t1", className: "Transition", origin: "graphical", attrs: { name: "t1" }, refs });
const base = [place("p1"), place("p2"), place("p3"), sink("s1"), gate("g1")];
const run = (objs: StoreObjectInput[]) => validateSemanticStore(abs, txt, objs);
const hasError = (objs: StoreObjectInput[], fragment: string) => run(objs).errors.some((e) => e.includes(fragment));

describe("validateSemanticStore: multi-valued references", () => {
  test("a list of conforming targets (including a subclass) is valid", () => {
    expect(run([...base, trans({ inPlaces: ["p1", "s1"], outPlaces: ["p2", "p3"], main: "p1" })]).errors).toEqual([]);
  });
  test("a single id for a multi-valued reference is read as a one-element list", () => {
    expect(run([...base, trans({ inPlaces: "p1" })]).errors).toEqual([]);
  });
  test.each([
    ["absent", {}],
    ["empty list", { inPlaces: [] }],
  ])("lower bound 1: %s list is rejected", (_label, refs) => {
    expect(hasError([...base, trans(refs as never)], "Required reference 'Transition.inPlaces' is missing")).toBe(true);
  });
  test("a target of a non-conforming class in the list is rejected", () => {
    expect(hasError([...base, trans({ inPlaces: ["p1", "g1"] })], "targets 'Gate', expected 'Place'")).toBe(true);
  });
  test("a dangling target in the list is rejected", () => {
    expect(hasError([...base, trans({ inPlaces: ["p1", "nope"] })], "Dangling reference 'Transition.inPlaces' -> 'nope'")).toBe(true);
  });
  test("a numeric upper bound (2) is enforced", () => {
    expect(hasError([...base, trans({ inPlaces: ["p1"], outPlaces: ["p1", "p2", "p3"] })], "Reference upper-bound violation")).toBe(true);
  });
  test("a single-valued reference holds at most one target", () => {
    expect(hasError([...base, trans({ inPlaces: ["p1"], main: ["p1", "p2"] })], "Single-valued reference 'Transition.main' has 2 targets")).toBe(true);
    expect(run([...base, trans({ inPlaces: ["p1"], main: ["p2"] })]).errors).toEqual([]);
  });
  test("duplicate targets are rejected", () => {
    expect(hasError([...base, trans({ inPlaces: ["p1", "p1"] })], "Duplicate target")).toBe(true);
  });
});

describe("validateSemanticStore: presence invariants", () => {
  test("an owner storing one of the listed attributes is valid", () => {
    expect(run([place("p1", { tokens: 0 }), place("p2", { capacity: 4 })]).errors).toEqual([]);
  });
  test("an owner storing none of them is rejected", () => {
    const r = run([place("p1", {})]);
    expect(r.valid).toBe(false);
    expect(r.errors).toEqual(["Presence invariant violated on 'p1': 'Place' stores none of 'Place.tokens', 'Place.capacity'"]);
  });
  test("instances of a subclass are checked; unrelated classes are not", () => {
    expect(hasError([{ ...sink("s1"), attrs: { name: "s1" } }], "Presence invariant violated on 's1'")).toBe(true);
    expect(run([gate("g1")]).errors).toEqual([]);
  });
  test("invariants given as abstract-model invariants are read too", () => {
    const viaInv = { ...abs, integration: undefined, invariants: [{ kind: "presence", owner_class: "Place", attributes: ["tokens"] }] };
    expect(validateSemanticStore(viaInv as AbstractModel, txt, [place("p1", {})]).valid).toBe(false);
  });
});

describe("validateEcoreStore (Ecore-derived bounds, descriptor constraints)", () => {
  const store = new EcoreSessionStore({ name: "petri", session_class: d.session_class, classes: d.classes } as AbstractModel);
  const valDesc = { ...abs };
  test("multi-valued bounds come from the Ecore reference", () => {
    expect(validateEcoreStore(store, txt, [...base, trans({ inPlaces: ["p1", "s1"] })], valDesc).errors).toEqual([]);
    expect(validateEcoreStore(store, txt, [...base, trans({ inPlaces: [] })], valDesc).valid).toBe(false);
    expect(validateEcoreStore(store, txt, [...base, trans({ inPlaces: ["p1"], main: ["p1", "p2"] })], valDesc).valid).toBe(false);
  });
  test("presence constraints of integration.constraints are enforced, also for subclasses", () => {
    const r = validateEcoreStore(store, txt, [{ ...sink("s1"), attrs: { name: "s1" } }], valDesc);
    expect(r.errors.some((e) => e.includes("Presence invariant violated on 's1'"))).toBe(true);
  });
});
