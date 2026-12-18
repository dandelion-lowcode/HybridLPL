// The session store built from a generated product's Ecore package (as the server builds it):
// objects are placed in their containments, references are resolved, and XMI is produced.
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { EcoreSessionStore } from "../ecore_store.js";

import type { EcoreListLike, EcoreObjectLike } from "../types.js";

type ListOf = EcoreListLike<EcoreObjectLike> & { size(): number; at(i: number): EcoreObjectLike };

const productDir = resolve(import.meta.dir, "../../../analyzer/generated-products/guarded_workflows_modular/overlapping_guards");
const descriptor = JSON.parse(readFileSync(resolve(productDir, "product_descriptor.json"), "utf-8")) as { session_class: string };

describe("EcoreSessionStore on a generated product", () => {
  const store = EcoreSessionStore.fromProductEcoreXmi(
    readFileSync(resolve(productDir, "product.ecore"), "utf-8"), descriptor.session_class);
  store.syncFromObjects([
    { id: "act_1", className: "Activity", origin: "graphical", attrs: { name: "Check" }, refs: {} },
    { id: "var_1", className: "Variable", origin: "textual", attrs: { name: "retries" }, refs: {} },
    { id: "g_1", className: "Guard", origin: "textual", attrs: { threshold: 5 }, refs: { activity: "act_1", varRef: "var_1" } },
  ]);

  test("objects are contained by the root", () => {
    expect((store.root.get("activities") as ListOf).size()).toBe(1);
    expect((store.root.get("variables") as ListOf).size()).toBe(1);
    expect((store.root.get("guards") as ListOf).size()).toBe(1);
    expect((store.root.get("activities") as ListOf).at(0).get("name")).toBe("Check");
  });
  test("references resolve to the stored objects", () => {
    const g = (store.root.get("guards") as ListOf).at(0);
    expect(g.get("threshold")).toBe(5);
    expect(g.get("varRef")).toBe(store.eobjectsById.get("var_1"));
    expect(g.get("activity")).toBe(store.eobjectsById.get("act_1"));
  });
  test("XMI contains the stored values", () => {
    const xmi = store.toXmi();
    expect(xmi).toContain("Check");
    expect(xmi).toContain("retries");
  });
});
