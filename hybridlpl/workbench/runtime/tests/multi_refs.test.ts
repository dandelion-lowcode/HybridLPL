// Multi-valued non-containment references: value helpers and the Ecore session store (lists of target
// ids in DTOs, EList-backed storage, connect/disconnect, reconciliation, deletion, XMI).
import { describe, expect, test } from "bun:test";

import { EcoreSessionStore } from "../ecore_store.js";
import { connectTarget, disconnectTarget, isManyUpper, refTargets, toRefValue } from "../refs.js";
import { petriDescriptor } from "./petri_fixture.js";

import type { AbstractModel, EcoreListLike, EcoreObjectLike } from "../types.js";

describe("reference value helpers", () => {
  test.each([
    [undefined, []],
    ["", []],
    ["p1", ["p1"]],
    [["p1", "p2"], ["p1", "p2"]],
    [[], []],
  ] as const)("refTargets(%p) = %p", (value, expected) => {
    expect(refTargets(value as never)).toEqual([...expected]);
  });
  test.each([
    ["*", true],
    [-1, true],
    [2, true],
    [1, false],
    [0, false],
    [undefined, false],
  ] as const)("isManyUpper(%p) = %p", (upper, expected) => {
    expect(isManyUpper(upper)).toBe(expected);
  });
  test("connect appends on multi-valued, replaces on single-valued; disconnect removes", () => {
    expect(connectTarget(["a"], "b", true)).toEqual(["a", "b"]);
    expect(connectTarget(["a"], "a", true)).toEqual(["a"]);
    expect(connectTarget("a", "b", true)).toEqual(["a", "b"]); // legacy single id on a list reference
    expect(connectTarget("a", "b", false)).toBe("b");
    expect(disconnectTarget(["a", "b"], "a", true)).toEqual(["b"]);
    expect(disconnectTarget(["a"], "a", true)).toBeUndefined();
    expect(disconnectTarget("a", "a", false)).toBeUndefined();
    expect(toRefValue(["a"], true)).toEqual(["a"]);
    expect(toRefValue(["a"], false)).toBe("a");
  });
});

function newStore() {
  const d = petriDescriptor();
  const store = new EcoreSessionStore({ name: "petri", session_class: d.session_class, classes: d.classes } as AbstractModel);
  store.createObject("Place", { name: "p1", tokens: 1 }, {}, { id: "p1" });
  store.createObject("Place", { name: "p2", tokens: 0 }, {}, { id: "p2" });
  store.createObject("Sink", { name: "s1", capacity: 3 }, {}, { id: "s1" });
  return store;
}
const dto = (store: EcoreSessionStore, id: string) => store.toDtos().find((o) => o.id === id)!;

describe("EcoreSessionStore with multi-valued references", () => {
  test("created lists are stored in an EList and read back as id lists", () => {
    const store = newStore();
    store.createObject("Transition", { name: "t1" }, { inPlaces: ["p1", "s1"], main: "p2" }, { id: "t1" });
    const t = store.eobjectsById.get("t1")!;
    const lst = t.get("inPlaces") as EcoreListLike<EcoreObjectLike>;
    expect(lst.array()).toEqual([store.eobjectsById.get("p1")!, store.eobjectsById.get("s1")!]);
    expect(dto(store, "t1").refs).toEqual({ inPlaces: ["p1", "s1"], main: "p2" });
    expect(store.isManyReference("Transition", "inPlaces")).toBe(true);
    expect(store.isManyReference("Transition", "main")).toBe(false);
    expect(store.isManyReference("Transition", "nope")).toBeUndefined();
  });
  test("a single id given for a multi-valued reference is stored as a one-element list", () => {
    const store = newStore();
    store.createObject("Transition", { name: "t1" }, { inPlaces: "p1" }, { id: "t1" });
    expect(dto(store, "t1").refs.inPlaces).toEqual(["p1"]);
  });
  test("add appends without duplicates, remove drops, single-valued add replaces", () => {
    const store = newStore();
    store.createObject("Transition", { name: "t1" }, { inPlaces: ["p1"] }, { id: "t1" });
    store.addReferenceTarget("t1", "inPlaces", "p2");
    store.addReferenceTarget("t1", "inPlaces", "p2");
    expect(store.getReferenceTargets("t1", "inPlaces")).toEqual(["p1", "p2"]);
    store.removeReferenceTarget("t1", "inPlaces", "p1");
    expect(dto(store, "t1").refs.inPlaces).toEqual(["p2"]);
    store.addReferenceTarget("t1", "main", "p1");
    store.addReferenceTarget("t1", "main", "s1");
    expect(dto(store, "t1").refs.main).toBe("s1");
    store.removeReferenceTarget("t1", "main", "s1");
    expect(dto(store, "t1").refs.main).toBeUndefined();
    store.removeReferenceTarget("t1", "inPlaces", "p2");
    expect(dto(store, "t1").refs.inPlaces).toBeUndefined(); // an empty list is absent, like an unset single reference
    expect(() => store.addReferenceTarget("t1", "inPlaces", "missing")).toThrow();
  });
  test("setReference and setReferenceTargets keep the list representation", () => {
    const store = newStore();
    store.createObject("Transition", { name: "t1" }, {}, { id: "t1" });
    store.setReferenceTargets("t1", "inPlaces", ["s1", "p1"]);
    expect(dto(store, "t1").refs.inPlaces).toEqual(["s1", "p1"]);
    store.setReference("t1", "inPlaces", "p2");
    expect(dto(store, "t1").refs.inPlaces).toEqual(["p2"]);
    store.setReference("t1", "inPlaces", null);
    expect(dto(store, "t1").refs.inPlaces).toBeUndefined();
    expect((store.eobjectsById.get("t1")!.get("inPlaces") as EcoreListLike).array()).toEqual([]);
  });
  test("applyCandidateDiff reconciles lists (reorder, add, remove)", () => {
    const store = newStore();
    store.createObject("Transition", { name: "t1" }, { inPlaces: ["p1", "p2"] }, { id: "t1" });
    const next = store.toDtos().map((o) => (o.id === "t1" ? { ...o, refs: { inPlaces: ["s1", "p1"], outPlaces: ["p2"] } } : o));
    store.applyCandidateDiff(next);
    expect(dto(store, "t1").refs).toEqual({ inPlaces: ["s1", "p1"], outPlaces: ["p2"] });
  });
  test("syncFromObjects restores lists; deleting a target removes it from every list", () => {
    const store = newStore();
    store.syncFromObjects([
      ...store.toDtos(),
      { id: "t1", className: "Transition", origin: "textual", attrs: { name: "t1" }, refs: { inPlaces: ["p1", "p2"], outPlaces: ["p2"] } },
    ]);
    expect(dto(store, "t1").refs).toEqual({ inPlaces: ["p1", "p2"], outPlaces: ["p2"] });
    store.deleteObject("p2");
    expect(dto(store, "t1").refs).toEqual({ inPlaces: ["p1"] });
    // containment is untouched by list edits of non-containment references
    expect(store.eobjectsById.get("p1")!.eContainer).toBe(store.root);
  });
  test("XMI serializes every target of a multi-valued reference", () => {
    const store = newStore();
    store.createObject("Transition", { name: "t1" }, { inPlaces: ["p1", "p2", "s1"] }, { id: "t1" });
    const xmi = store.toXmi();
    const line = xmi.split("\n").find((l) => l.includes("inPlaces")) ?? "";
    expect(line).toMatch(/inPlaces="[^"]*\s[^"]*\s[^"]*"/); // three space-separated references
  });
});
