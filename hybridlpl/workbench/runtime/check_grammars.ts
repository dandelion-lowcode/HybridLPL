/**
 * Grammar compilation check of generated Langium grammars (corpus evaluation, RQ1).
 *
 * `bun run runtime/check_grammars.ts <dir>` parses and validates every `*.langium` file of `<dir>` with
 * Langium's own grammar language services (the front end `langium generate` runs before it emits code;
 * a grammar with an error diagnostic is not generated) and prints one JSON object: per file the error
 * messages (empty when the grammar compiles). `evaluation/corpus_evaluation.py` cross-checks a sample of
 * the verdicts with the real `langium generate`.
 */
import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { EmptyFileSystem, URI } from "langium";
import { createLangiumGrammarServices } from "langium/grammar";

const dir = process.argv[2];
if (!dir) throw new Error("usage: bun run runtime/check_grammars.ts <dir>");
const { shared } = createLangiumGrammarServices(EmptyFileSystem);
const files = readdirSync(dir).filter((f) => f.endsWith(".langium")).sort();
const results: Record<string, string[]> = {};
const CHUNK = 200;
for (let i = 0; i < files.length; i += CHUNK) {
  const docs = files.slice(i, i + CHUNK).map((f) =>
    shared.workspace.LangiumDocumentFactory.fromString(
      readFileSync(path.join(dir, f), "utf-8"),
      URI.file(path.resolve(dir, f)),
    ),
  );
  for (const d of docs) shared.workspace.LangiumDocuments.addDocument(d);
  await shared.workspace.DocumentBuilder.build(docs, { validation: true });
  for (const d of docs) {
    const name = path.basename(d.uri.fsPath);
    results[name] = (d.diagnostics ?? []).filter((x) => x.severity === 1).map((x) => x.message);
    shared.workspace.LangiumDocuments.deleteDocument(d.uri);
  }
}
console.log(JSON.stringify({ checked: files.length, results }));
