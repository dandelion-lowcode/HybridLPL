// Supported textual structure of generated editors: several rules for one class, or several reference
// sites for one (class, reference), are rejected at session creation instead of resolved by first match.
import { describe, expect, test } from "bun:test";

import { unsupportedTextualStructure } from "../server.js";

const rule = (cls: string, feats: string[]) => ({
  name: cls,
  constructs_class: cls,
  elements: feats.map((f) => ({ kind: "cross_ref", feature: f, site_id: `${cls}.${f}` })),
});

describe("unsupportedTextualStructure", () => {
  test.each([
    ["supported", { rules: [rule("State", []), rule("Transition", ["source", "target"])] }, 0],
    ["two rules for one class", { rules: [rule("State", []), rule("State", [])] }, 1],
    ["two sites for one reference", { rules: [rule("Transition", ["source", "source"])] }, 1],
    ["no textual model", null, 0],
  ] as const)("%s", (_label, model, expected) => {
    expect(unsupportedTextualStructure(model as never)).toHaveLength(expected);
  });
});
