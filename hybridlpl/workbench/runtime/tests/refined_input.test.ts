// A lexical restriction of an attribute also narrows the graphical inputs that set it (Lean
// `applyToolRefinements`): a value entered through a graphical tool is validated against the
// attribute's refined domain (ID under `IdentifierNames`), not against the tool's authored STRING input.
import { describe, expect, test } from "bun:test";

import { validateSemanticStore } from "../validator.js";

import type { AbstractModel, TextualModel } from "../types.js";

const model = (restricted: boolean) =>
  ({
    classes: [{ name: "State", attributes: [{ name: "name", type: "String", lexical_domain: "STRING", required: true }], references: [] }],
    invariants: restricted ? [{ id: "lex_State_name", kind: "lexical_domain", target_class: "State", attribute: "name", domain: "ID" }] : [],
  }) as unknown as AbstractModel;
const txt = { rules: [] } as unknown as TextualModel;
const state = (name: string) => [{ id: "s1", className: "State", origin: "graphical", attrs: { name }, refs: {} }];

describe("graphical input under a lexical refinement", () => {
  test("an identifier is accepted with and without the refinement", () => {
    expect(validateSemanticStore(model(true), txt, state("Idle")).valid).toBe(true);
    expect(validateSemanticStore(model(false), txt, state("Idle")).valid).toBe(true);
  });
  test("a non-identifier string is rejected only under the refinement", () => {
    const refined = validateSemanticStore(model(true), txt, state("waiting room"));
    expect(refined.valid).toBe(false);
    expect(refined.errors.some((e) => e.includes("violates ID lexical domain"))).toBe(true);
    expect(validateSemanticStore(model(false), txt, state("waiting room")).valid).toBe(true);
  });
});
