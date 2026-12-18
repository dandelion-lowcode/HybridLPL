/**
 * Source of the definitions of a family, grouped by module and by definition kind, for the feature
 * definitions dialog of the workbench.
 *
 * Reads `<family>/family.hlpl` (under datasets/D6-constructed or the analyzer's tests/families) as text: the top-level statements form the base module
 * ("Base", always active) and every `module NAME { … }` block one module. Each statement is
 * classified by its leading keyword into the same six kinds the manifest's `feature_kinds` uses
 * (the fields of the core LanguageModule the parser fills, `MODULE_FIELD_KINDS` in
 * scripts/workbench_family_export.py):
 *   abstract_syntax    metamodel, import classifiers, extend, lexical
 *   graphical_syntax   node, edge, refedge, connect, disconnect, create, edit, delete
 *   textual_syntax     grammar (with the referenced .langium file)
 *   integration        attach, scope (and the bindings the parser infers from a grammar)
 *   design_intention   represent, initialize, address, internal
 *   refinement         restrict, replace terminal
 * The referenced files (.langium grammars; the .ecore XMI of a metamodel or imported classifiers) are attached
 * to the statement that names them.
 */
import fs from "node:fs";
import path from "node:path";

export type DefinitionKind =
  | "abstract_syntax"
  | "graphical_syntax"
  | "textual_syntax"
  | "integration"
  | "design_intention"
  | "refinement";

export interface DefinitionFile {
  name: string;
  language: "langium" | "emfatic" | "ecore";
  code: string;
}

export interface DefinitionStatement {
  kind: DefinitionKind;
  code: string;
  /** 1-based line of the statement in its .hlpl file */
  line: number;
  files: DefinitionFile[];
}

export interface ModuleDefinitions {
  name: string;
  /** .hlpl file the module is written in, relative to the family folder */
  source: string;
  statements: DefinitionStatement[];
}

export interface FamilyDefinitions {
  family: string;
  modules: Record<string, ModuleDefinitions>;
  /** `activate MODULE when CONDITION`, in source order */
  activations: { module: string; condition: string }[];
}

export interface FeatureKindEntry {
  kind: DefinitionKind;
  modules: { module: string; condition: string }[];
}

export const KIND_ORDER: DefinitionKind[] = [
  "abstract_syntax",
  "graphical_syntax",
  "textual_syntax",
  "integration",
  "design_intention",
  "refinement",
];

const KIND_OF_KEYWORD: Record<string, DefinitionKind | null> = {
  metamodel: "abstract_syntax",
  import: "abstract_syntax", // `import classifiers …` (top-level `import module` is handled apart)
  extend: "abstract_syntax",
  lexical: "abstract_syntax",
  node: "graphical_syntax",
  edge: "graphical_syntax",
  refedge: "graphical_syntax",
  connect: "graphical_syntax",
  disconnect: "graphical_syntax",
  create: "graphical_syntax",
  edit: "graphical_syntax",
  delete: "graphical_syntax",
  grammar: "textual_syntax",
  attach: "integration",
  scope: "integration",
  represent: "design_intention",
  initialize: "design_intention",
  address: "design_intention",
  internal: "design_intention",
  restrict: "refinement",
  replace: "refinement",
  // family-level declarations that define no language content
  family: null,
  features: null,
  activate: null,
};

/** Removes `//` comments, keeping string literals and line structure. */
function stripComments(line: string): string {
  let inStr = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (ch === '"' && line[i - 1] !== "\\") inStr = !inStr;
    else if (!inStr && ch === "/" && line[i + 1] === "/") return line.slice(0, i);
  }
  return line;
}

function braceDelta(code: string): number {
  let d = 0;
  let inStr = false;
  for (let i = 0; i < code.length; i++) {
    const ch = code[i];
    if (ch === '"' && code[i - 1] !== "\\") inStr = !inStr;
    else if (!inStr && ch === "{") d++;
    else if (!inStr && ch === "}") d--;
  }
  return d;
}

/** Re-indents a statement taken from inside a module block to column 0. */
function dedent(lines: string[]): string {
  const indents = lines.filter((l) => l.trim()).map((l) => l.match(/^\s*/)![0].length);
  const min = indents.length ? Math.min(...indents) : 0;
  return lines.map((l) => l.slice(min)).join("\n").trimEnd();
}

function readIfExists(file: string): string | null {
  try {
    // LF line ends: a CR left in the text shifts the code block's highlighting off its characters
    return fs.readFileSync(file, "utf-8").replace(/\r\n?/g, "\n");
  } catch {
    return null;
  }
}

function filesOf(keyword: string, code: string, dir: string): DefinitionFile[] {
  const m = code.match(/"([^"]+)"/);
  if (!m) return [];
  const rel = m[1];
  if (keyword === "grammar") {
    const text = readIfExists(path.join(dir, rel));
    return text === null ? [] : [{ name: rel, language: "langium", code: text.trimEnd() }];
  }
  if ((keyword === "import" || keyword === "metamodel") && rel.endsWith(".ecore")) {
    // The metamodel as XMI: the dialog shows it as source and as a class diagram
    const ecoreText = readIfExists(path.join(dir, rel));
    return ecoreText === null ? [] : [{ name: rel, language: "ecore", code: ecoreText.trimEnd() }];
  }
  return [];
}

/** Splits one .hlpl file into its top-level statements and module blocks. */
function parseFile(file: string, familyDir: string, into: FamilyDefinitions, seen: Set<string>): void {
  const abs = path.resolve(file);
  if (seen.has(abs)) return;
  seen.add(abs);
  const dir = path.dirname(abs);
  const source = path.relative(familyDir, abs).replace(/\\/g, "/");
  const raw = fs.readFileSync(abs, "utf-8").split(/\r?\n/);

  const base = (into.modules.Base ??= { name: "Base", source, statements: [] });
  let i = 0;
  const collect = (start: number, depthAtStart: number): number => {
    // A statement spans until its braces close; returns the index after its last line
    let depth = depthAtStart + braceDelta(stripComments(raw[start]));
    let j = start + 1;
    while (depth > depthAtStart && j < raw.length) {
      depth += braceDelta(stripComments(raw[j]));
      j++;
    }
    return j;
  };
  const statement = (lines: string[], line: number, dirOf: string): DefinitionStatement | null => {
    const code = dedent(lines);
    const keyword = stripComments(code).trim().split(/\s+/)[0];
    const kind = KIND_OF_KEYWORD[keyword];
    if (!kind) return null;
    return { kind, code, line, files: filesOf(keyword, code, dirOf) };
  };

  while (i < raw.length) {
    const code = stripComments(raw[i]).trim();
    if (!code) {
      i++;
      continue;
    }
    const activation = code.match(/^activate\s+([A-Za-z_][\w]*)\s+when\s+(.+)$/);
    if (activation) {
      into.activations.push({ module: activation[1], condition: activation[2].trim() });
      i++;
      continue;
    }
    const moduleHead = code.match(/^module\s+([A-Za-z_][\w]*)\s*\{/);
    const importModule = code.match(/^import\s+module\s+"([^"]+)"/);
    if (importModule) {
      parseFile(path.join(dir, importModule[1]), familyDir, into, seen);
      i++;
    } else if (moduleHead) {
      const end = collect(i, 0);
      const mod = (into.modules[moduleHead[1]] ??= { name: moduleHead[1], source, statements: [] });
      // Statements of the block: from the line after the header to the closing brace
      let k = i + 1;
      while (k < end - 1) {
        const inner = stripComments(raw[k]).trim();
        if (!inner || inner === "}") {
          k++;
          continue;
        }
        const stop = collect(k, 0);
        const st = statement(raw.slice(k, Math.min(stop, end - 1)), k + 1, dir);
        if (st) mod.statements.push(st);
        k = stop;
      }
      i = end;
    } else {
      const end = collect(i, 0);
      const st = statement(raw.slice(i, end), i + 1, dir);
      if (st) base.statements.push(st);
      i = end;
    }
  }
}

export function familyDefinitions(examplesDir: string, family: string): FamilyDefinitions {
  const familyDir = path.join(examplesDir, family);
  const out: FamilyDefinitions = { family, modules: {}, activations: [] };
  parseFile(path.join(familyDir, "family.hlpl"), familyDir, out, new Set());
  return out;
}

type Expr =
  | { t: "var"; name: string }
  | { t: "const" }
  | { t: "not"; e: Expr }
  | { t: "and" | "or"; es: Expr[] }
  | { t: "implies" | "iff"; l: Expr; r: Expr };

/** Parses an activation condition (`!`, `&`, `|`, `=>`, `<=>`, parentheses, true/false). */
function parseCondition(text: string): Expr {
  const toks = text.match(/<=>|=>|[!&|()]|[A-Za-z_][\w]*/g) ?? [];
  let i = 0;
  const peek = () => toks[i];
  const atom = (): Expr => {
    const t = toks[i++];
    if (t === "(") {
      const e = iff();
      i++; // ")"
      return e;
    }
    if (t === "!") return { t: "not", e: atom() };
    if (t === "true" || t === "false") return { t: "const" };
    return { t: "var", name: t };
  };
  const nary = (op: "&" | "|", sub: () => Expr, t: "and" | "or") => (): Expr => {
    const es = [sub()];
    while (peek() === op) {
      i++;
      es.push(sub());
    }
    return es.length === 1 ? es[0] : { t, es };
  };
  const and = nary("&", atom, "and");
  const or = nary("|", and, "or");
  const implies = (): Expr => {
    let l = or();
    while (peek() === "=>") {
      i++;
      l = { t: "implies", l, r: or() };
    }
    return l;
  };
  const iff = (): Expr => {
    let l = implies();
    while (peek() === "<=>") {
      i++;
      l = { t: "iff", l, r: implies() };
    }
    return l;
  };
  return iff();
}

/** Features occurring un-negated in a condition: the same rule as `positive_features` in
 * scripts/workbench_family_export.py (negations pushed inward; `A => B` negates A; both sides of
 * `A <=> B` occur in both polarities). */
function positiveFeatures(e: Expr, negated = false): Set<string> {
  switch (e.t) {
    case "var":
      return negated ? new Set() : new Set([e.name]);
    case "const":
      return new Set();
    case "not":
      return positiveFeatures(e.e, !negated);
    case "and":
    case "or":
      return new Set(e.es.flatMap((x) => [...positiveFeatures(x, negated)]));
    case "implies":
      return new Set([...positiveFeatures(e.l, !negated), ...positiveFeatures(e.r, negated)]);
    case "iff":
      return new Set(
        [e.l, e.r].flatMap((x) => [...positiveFeatures(x, negated), ...positiveFeatures(x, !negated)])
      );
  }
}

/** Kinds of a module: those of its statements; a grammar also yields the bindings (attachments
 * and reference scopes) the parser infers from it. */
export function moduleKinds(mod: ModuleDefinitions): Set<DefinitionKind> {
  const kinds = new Set(mod.statements.map((s) => s.kind));
  if (kinds.has("textual_syntax")) kinds.add("integration");
  return kinds;
}

/** For each feature, the kinds of the modules whose activation names it positively, with those
 * modules and conditions; the base module goes to the root feature (computed like the manifest's
 * `feature_kinds` of scripts/workbench_family_export.py). */
export function featureKinds(defs: FamilyDefinitions, rootFeature: string): Record<string, FeatureKindEntry[]> {
  const found = new Map<string, Map<DefinitionKind, { module: string; condition: string }[]>>();
  const add = (feature: string, mod: ModuleDefinitions, condition: string) => {
    for (const kind of moduleKinds(mod)) {
      const byKind = found.get(feature) ?? new Map();
      found.set(feature, byKind);
      const list = byKind.get(kind) ?? [];
      byKind.set(kind, list);
      if (!list.some((m: { module: string }) => m.module === mod.name)) list.push({ module: mod.name, condition });
    }
  };
  if (defs.modules.Base) add(rootFeature, defs.modules.Base, "always active");
  for (const act of defs.activations) {
    const mod = defs.modules[act.module];
    if (!mod) continue;
    for (const feature of positiveFeatures(parseCondition(act.condition))) add(feature, mod, act.condition);
  }
  const out: Record<string, FeatureKindEntry[]> = {};
  for (const [feature, byKind] of found) {
    out[feature] = KIND_ORDER.filter((k) => byKind.has(k)).map((k) => ({ kind: k, modules: byKind.get(k)! }));
  }
  return out;
}

/** Name of the root feature of `<family>/family.uvl` (first feature under `features`). */
export function rootFeatureOf(examplesDir: string, family: string): string | null {
  const text = readIfExists(path.join(examplesDir, family, "family.uvl"));
  if (!text) return null;
  const lines = text.split(/\r?\n/);
  const start = lines.findIndex((l) => l.trim() === "features");
  for (const l of lines.slice(start + 1)) {
    const name = l.trim().replace(/\s*\{.*$/, "");
    if (name) return name.replace(/^"|"$/g, "");
  }
  return null;
}
