// Runtime class conformance: candidate targets include instances of subclasses.
import { describe, expect, test } from "bun:test";

import { conformsTo } from "../conformance.js";

const classes = new Map<string, { supertypes?: string[] }>([
  ["Vertex", {}],
  ["State", { supertypes: ["Vertex"] }],
  ["FinalState", { supertypes: ["State"] }],
  ["Transition", {}],
  ["LoopA", { supertypes: ["LoopB"] }],
  ["LoopB", { supertypes: ["LoopA"] }],
]);

describe("conformsTo", () => {
  test.each([
    ["State", "State", true],
    ["State", "Vertex", true],
    ["FinalState", "Vertex", true],
    ["Vertex", "State", false],
    ["Transition", "Vertex", false],
    ["Unknown", "Vertex", false],
    ["LoopA", "Vertex", false], // cyclic hierarchy terminates
  ] as const)("%s conforms to %s: %p", (sub, sup, expected) => {
    expect(conformsTo(classes, sub, sup)).toBe(expected);
  });
});
