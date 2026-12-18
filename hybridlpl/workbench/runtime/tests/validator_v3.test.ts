// Semantic-store validation on a small hand-written model: escaped strings, stable identities,
// owners, container-local uniqueness, and containment upper bounds.
import { describe, expect, test } from "bun:test";

import { validateSemanticStore } from "../validator.js";

const abstractM = {
  session_class: "Root",
  classes: [
    {
      name: "Root",
      attributes: [],
      references: [
        { name: "boxes", target: "Box", containment: true, lower: 0, upper: 2 },
        { name: "items", target: "Item", containment: true, lower: 0, upper: "*" },
      ],
    },
    {
      name: "Box",
      attributes: [{ name: "name", type: "String", lexical_domain: "STRING", required: true }],
      references: [{ name: "items", target: "Item", containment: true, lower: 0, upper: "*" }],
    },
    {
      name: "Item",
      attributes: [{ name: "name", type: "String", lexical_domain: "STRING", required: true }],
      references: [],
    },
  ],
  invariants: [
    { id: "inv_local_item", kind: "unique_within", target_class: "Item", attribute: "name", container_class: "Box" },
  ],
};
const textualM = { rules: [] };
const box = (id: string, name: string) => ({ id, className: "Box", origin: "graphical", attrs: { name }, refs: {} });
const item = (id: string, ownerId: string, name: string) =>
  ({ id, className: "Item", origin: "textual", ownerId, attrs: { name }, refs: {} });

describe("validateSemanticStore (hand-written model)", () => {
  test("escaped quote and backslash in a STRING are valid", () => {
    const r = validateSemanticStore(abstractM, textualM, [box("b1", 'a"b\\c')]);
    expect(r.errors).toEqual([]);
    expect(r.valid).toBe(true);
  });
  test("duplicate stable identity is rejected", () => {
    const r = validateSemanticStore(abstractM, textualM, [box("b1", "B1"), box("b1", "B2")]);
    expect(r.valid).toBe(false);
    expect(r.errors.some((e) => e.includes("Duplicate stable object identity"))).toBe(true);
  });
  test("nonexistent owner is rejected", () => {
    const r = validateSemanticStore(abstractM, textualM, [item("i1", "missing_box", "x")]);
    expect(r.valid).toBe(false);
    expect(r.errors.some((e) => e.includes("nonexistent owner"))).toBe(true);
  });
  test("container-local uniqueness: same container rejected, different containers allowed", () => {
    const bad = validateSemanticStore(abstractM, textualM, [box("b1", "B1"), item("i1", "b1", "x"), item("i2", "b1", "x")]);
    expect(bad.valid).toBe(false);
    expect(bad.errors.some((e) => e.includes("Container-local uniqueness violation"))).toBe(true);
    const ok = validateSemanticStore(abstractM, textualM,
      [box("b1", "B1"), box("b2", "B2"), item("i1", "b1", "x"), item("i2", "b2", "x")]);
    expect(ok.errors).toEqual([]);
  });
  test("containment upper bound (2) is enforced", () => {
    const r = validateSemanticStore(abstractM, textualM, [box("b1", "B1"), box("b2", "B2"), box("b3", "B3")]);
    expect(r.valid).toBe(false);
    expect(r.errors.some((e) => e.includes("Containment upper-bound violation"))).toBe(true);
  });
});
