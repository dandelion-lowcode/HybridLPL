import { readFileSync } from "node:fs";
import { EmptyFileSystem } from "langium";
import { createLangiumGrammarServices } from "langium/grammar";

// Usage: `langium_ast_dump.ts <grammar>` prints the AST of one grammar (exit 1 on a parse error);
// `langium_ast_dump.ts --batch <grammar>...` prints one JSON array with, per grammar,
// `{ path, ast }` or `{ path, errors }`, so a family's grammars are parsed in one process.
const services = createLangiumGrammarServices(EmptyFileSystem).grammar;

interface GrammarAstNode {
  $type: string;
  $cstNode?: { range: { start: { line: number; character: number } }; text?: string };
  cardinality?: string;
  elements?: GrammarAstNode[];
  value?: string;
  feature?: string;
  operator?: string;
  terminal?: GrammarAstNode;
  rule?: { $refText?: string };
  type?: { $refText?: string };
  name?: string;
  definition?: GrammarAstNode;
  entry?: boolean;
  hidden?: boolean;
  returnType?: { $refText?: string };
  rules?: GrammarAstNode[];
}

function serializeExpr(el: GrammarAstNode | undefined): Record<string, unknown> | null {
  if (!el) return null;
  const t = el.$type;
  const span = el.$cstNode ? `${el.$cstNode.range.start.line + 1}:${el.$cstNode.range.start.character}` : "";
  if (t === "Group") {
    return {
      kind: "Sequence",
      multiplicity: el.cardinality || "1",
      span,
      elements: (el.elements ?? []).map(serializeExpr),
    };
  }
  if (t === "Alternatives") {
    return {
      kind: "Alternative",
      multiplicity: el.cardinality || "1",
      span,
      options: (el.elements ?? []).map(serializeExpr),
    };
  }
  if (t === "Keyword") {
    return { kind: "Keyword", value: el.value, multiplicity: el.cardinality || "1", span };
  }
  if (t === "RuleCall") {
    return {
      kind: "RuleCall",
      ruleName: el.rule?.$refText,
      multiplicity: el.cardinality || "1",
      span,
    };
  }
  if (t === "Assignment") {
    const term = el.terminal;
    if (term?.$type === "CrossReference") {
      return {
        kind: "ReferenceSite",
        feature: el.feature,
        operator: el.operator,
        targetType: term.type?.$refText,
        terminal: term.terminal?.rule?.$refText ?? term.terminal?.$cstNode?.text ?? "ID",
        multiplicity: el.cardinality || "1",
        span,
      };
    }
    if (term?.$type === "Alternatives") {
      const alts = (term.elements ?? []).map(
        (x) => (x.rule as { $refText?: string } | undefined)?.$refText ?? x.$cstNode?.text
      );
      return {
        kind: "AttributeAssignment",
        feature: el.feature,
        operator: el.operator,
        terminals: alts,
        multiplicity: el.cardinality || "1",
        span,
      };
    }
    if (term?.$type === "RuleCall") {
      return {
        kind: "AssignmentOrCall",
        feature: el.feature,
        operator: el.operator,
        target: term.rule?.$refText ?? term.$cstNode?.text,
        multiplicity: el.cardinality || "1",
        span,
      };
    }
    return { kind: "UnsupportedGrammarNode", rawType: `Assignment:${term?.$type}`, span };
  }
  return { kind: "UnsupportedGrammarNode", rawType: t, span };
}

function dump(grammarPath: string): { ast?: unknown; errors?: unknown } {
  const parseRes = services.parser.LangiumParser.parse(readFileSync(grammarPath, "utf-8"));
  if (parseRes.lexerErrors.length > 0 || parseRes.parserErrors.length > 0) {
    return {
      errors: {
        lexerErrors: parseRes.lexerErrors.map((e: { message: string }) => e.message),
        parserErrors: parseRes.parserErrors.map((e: { message: string }) => e.message),
      },
    };
  }
  const g = parseRes.value as unknown as GrammarAstNode;
  const rules = (g.rules ?? []).map((r) => {
    if (r.$type === "ParserRule") {
      return {
        kind: "ParserRule",
        name: r.name,
        entry: Boolean(r.entry),
        returnType: r.returnType?.$refText ?? r.name,
        body: serializeExpr(r.definition),
      };
    }
    if (r.$type === "TerminalRule") {
      return {
        kind: "TerminalRule",
        name: r.name,
        hidden: Boolean(r.hidden),
        pattern: r.definition?.$cstNode?.text ?? "",
      };
    }
    return { kind: r.$type, name: r.name };
  });
  return { ast: { name: g.name, rules } };
}

if (process.argv[2] === "--batch") {
  console.log(JSON.stringify(process.argv.slice(3).map((path) => ({ path, ...dump(path) }))));
} else {
  const result = dump(process.argv[2]);
  if (result.errors) {
    console.error(JSON.stringify(result.errors));
    process.exit(1);
  }
  console.log(JSON.stringify(result.ast, null, 2));
}
