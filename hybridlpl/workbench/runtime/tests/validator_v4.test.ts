// Ownership and multiplicity validation on a hand-written guarded-workflow model with nested
// containment (Activity contains Guard). No generated product has nested containment, so the model
// is written here.
import { describe, expect, test } from "bun:test";

import { validateSemanticStore } from "../validator.js";

import type { AbstractModel, TextualModel } from "../types.js";

const absModel = {
  session_class: "Workflow",
  classes: [
    {
      name: "Workflow",
      attributes: [],
      references: [
        { name: "activities", target: "Activity", containment: true, lower: 0, upper: "*" },
        { name: "variables", target: "Variable", containment: true, lower: 0, upper: "*" },
      ],
    },
    {
      name: "Activity",
      attributes: [{ name: "name", type: "String", lexical_domain: "STRING", required: true }],
      references: [{ name: "guards", target: "Guard", containment: true, lower: 0, upper: "*" }],
    },
    {
      name: "Variable",
      attributes: [{ name: "name", type: "String", lexical_domain: "STRING", required: true }],
      references: [],
    },
    {
      name: "Guard",
      attributes: [{ name: "threshold", type: "Int", lexical_domain: "INT", required: true }],
      references: [{ name: "varRef", target: "Variable", containment: false, lower: 1, upper: 1 }],
    },
  ],
} as unknown as AbstractModel;
const txtModel = { rules: [] } as unknown as TextualModel;

const base = [
  { id: "act1", className: "Activity", origin: "graphical", attrs: { name: "Check" }, refs: {} },
  { id: "var1", className: "Variable", origin: "textual", attrs: { name: "retries" }, refs: {} },
];
const guard = (ownerId?: string) =>
  ({ id: "g1", className: "Guard", origin: "textual", ownerId, attrs: { threshold: 5 }, refs: { varRef: "var1" } });
const withRef = (cls: string, ref: string, lower: number, upper: number | string) => {
  const m = structuredClone(absModel);
  const r = m.classes.find((c) => c.name === cls)!.references!.find((x) => x.name === ref)!;
  r.lower = lower;
  r.upper = upper as never;
  return m;
};

describe("validateSemanticStore (nested ownership)", () => {
  test("guard owned by an activity is accepted", () => {
    const r = validateSemanticStore(absModel, txtModel, [...base, guard("act1")]);
    expect(r.errors).toEqual([]);
    expect(r.valid).toBe(true);
  });
  test("guard without an owner is a top-level object (forest models, no root)", () => {
    const r = validateSemanticStore(absModel, txtModel, [...base, guard(undefined)]);
    expect(r.errors).toEqual([]);
    expect(r.valid).toBe(true);
  });
  test.each([
    ["owned by a variable", "var1"],
    ["owning itself", "g1"],
  ])("guard %s is rejected", (_label, owner) => {
    expect(validateSemanticStore(absModel, txtModel, [...base, guard(owner)]).valid).toBe(false);
  });
  test("missing mandatory containment is rejected", () => {
    const r = validateSemanticStore(withRef("Workflow", "activities", 1, "*"), txtModel, [base[1]]);
    expect(r.valid).toBe(false);
  });
  test("reference populated despite upper bound 0 is rejected", () => {
    const r = validateSemanticStore(withRef("Guard", "varRef", 0, 0), txtModel, [...base, guard("act1")]);
    expect(r.valid).toBe(false);
  });
});
