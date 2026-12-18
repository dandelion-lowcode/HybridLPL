/**
 * Feature definitions dialog (interactive workbench): double-clicking a feature of the feature
 * graph opens an Astryx Dialog that shows, in a two-column grid, the source of everything the
 * feature defines, grouped by the six definition kinds of the legend (abstract syntax, graphical
 * syntax, textual syntax, syntax bindings, design intentions, refinement). Each kind lists the
 * modules whose activation names the feature, with their activation condition and the HLPL
 * statements of that kind, plus the files they reference (.langium grammars, Emfatic .emf).
 *
 * Data: GET /api/family/<family>/definitions (runtime/featureDefinitions.ts on the server).
 */
import { useEffect, useState, useSyncExternalStore } from "react";
import { createRoot, type Root } from "react-dom/client";
import { Theme } from "@astryxdesign/core/theme";
import { neutralTheme } from "@astryxdesign/theme-neutral/built";
import { Dialog, DialogHeader } from "@astryxdesign/core/Dialog";
import { CodeBlock, createCodeLanguage, type CodeLanguageToken } from "@astryxdesign/core/CodeBlock";
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { EmptyState } from "@astryxdesign/core/EmptyState";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { Text } from "@astryxdesign/core/Text";
import { Tooltip } from "@astryxdesign/core/Tooltip";
import { TabList, Tab } from "@astryxdesign/core/TabList";
import { MetamodelDiagram } from "./metamodelDiagram.tsx";
import { SyntaxTheme, githubLight } from "@astryxdesign/core/theme/syntax";

export type DefinitionKind =
  | "abstract_syntax"
  | "graphical_syntax"
  | "textual_syntax"
  | "integration"
  | "design_intention"
  | "refinement";

export interface KindDef {
  color: string;
  title: string;
  path: string;
}

interface DefinitionFile {
  name: string;
  language: "langium" | "emfatic" | "ecore";
  code: string;
}
interface DefinitionStatement {
  kind: DefinitionKind;
  code: string;
  line: number;
  files: DefinitionFile[];
}
interface ModuleDefinitions {
  name: string;
  source: string;
  statements: DefinitionStatement[];
}
export interface FamilyDefinitionsResponse {
  family: string;
  modules: Record<string, ModuleDefinitions>;
  activations: { module: string; condition: string }[];
  featureKinds: Record<string, { kind: DefinitionKind; modules: { module: string; condition: string }[] }[]>;
}

const KIND_ORDER: DefinitionKind[] = [
  "abstract_syntax",
  "graphical_syntax",
  "textual_syntax",
  "integration",
  "design_intention",
  "refinement",
];

/* ───────── definitions cache ───────── */

const cache = new Map<string, Promise<FamilyDefinitionsResponse>>();

/** Fetches (once per family) the source of the family's definitions. */
export function loadFamilyDefinitions(family: string): Promise<FamilyDefinitionsResponse> {
  let p = cache.get(family);
  if (!p) {
    p = fetch(`/api/family/${encodeURIComponent(family)}/definitions`).then(async (r) => {
      const body = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(body?.error ?? `HTTP ${r.status}`);
      const defs = body as FamilyDefinitionsResponse;
      // LF line ends everywhere: a CR shifts the code block's highlighting off its characters
      for (const mod of Object.values(defs.modules))
        for (const st of mod.statements) {
          st.code = st.code.replace(/\r\n?/g, "\n");
          for (const f of st.files) f.code = f.code.replace(/\r\n?/g, "\n");
        }
      return defs;
    });
    p.catch(() => cache.delete(family));
    cache.set(family, p);
  }
  return p;
}

/* ───────── code languages (HLPL, Langium, Emfatic) ───────── */

function regexTokenizer(rules: [string, RegExp][]) {
  const re = new RegExp(rules.map(([, r]) => `(${r.source})`).join("|"), "gm");
  return (code: string): CodeLanguageToken[] => {
    const out: CodeLanguageToken[] = [];
    for (const m of code.matchAll(re)) {
      const g = m.slice(1).findIndex((x) => x !== undefined);
      if (g >= 0 && m[0].length) out.push({ type: rules[g][0], start: m.index!, end: m.index! + m[0].length });
    }
    return out;
  };
}

const COMMON: [string, RegExp][] = [
  ["comment", /\/\/[^\n]*|\/\*[\s\S]*?\*\//],
  ["string", /"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'/],
  ["number", /\b\d+(?:\.\d+)?\b/],
];

// HLPL: keywords; declared ids (modules, mappings, tools) as functions; classes and features of the
// feature model as types; `.feature` paths as properties; lexical domains as constants
const hlpl = createCodeLanguage({
  name: "hlpl",
  identifiers: ["hlpl"],
  tokenize: regexTokenizer([
    ...COMMON,
    ["function", /(?<=\b(?:module|node|edge|refedge|create|edit|delete|connect|disconnect|activate|family)\s+)[A-Za-z_]\w*/],
    ["keyword", /\b(?:family|metamodel|features|module|import|classifiers|from|extend|node|edge|refedge|for|in|shape|label|endpoint|connect|disconnect|create|edit|delete|input|grammar|attach|to|scope|named|by|restrict|replace|terminal|with|lexical|is|internal|represent|initialize|address|at|least|one|every|operation|site|activate|when)\b/],
    ["constant", /\b(?:ID|STRING|INT|BOOLEAN|DOUBLE|FLOAT|true|false|rounded|rectangle|ellipse|diamond)\b/],
    ["type", /\b[A-Z]\w*\b/],
    ["property", /(?<=\.)[A-Za-z_]\w*/],
    ["operator", /->|<=>|=>|[!&|]/],
    ["punctuation", /[{}(),.]/],
  ]),
});

// Langium: rule names as functions; returned / referenced types and terminals as types;
// assigned features as properties; terminal regular expressions as constants
const langium = createCodeLanguage({
  name: "langium",
  identifiers: ["langium"],
  tokenize: regexTokenizer([
    ["comment", /\/\/[^\n]*|\/\*[\s\S]*?\*\//],
    ["string", /"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'/],
    ["constant", /\/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+\/[a-z]*/],
    ["keyword", /\b(?:grammar|entry|fragment|hidden|terminal|returns|infer|infers|interface|type|extends|current|with|import|true|false)\b/],
    ["function", /(?<=^\s*(?:(?:entry|fragment|hidden\s+terminal|terminal|grammar)\s+)?)[A-Za-z_]\w*(?=\s*(?:returns\b|infers\b|:|\(|$))/m],
    ["type", /(?<=\[\s*)[A-Za-z_]\w*|(?<=\breturns\s+)\w+|\b[A-Z]\w*\b/],
    ["property", /\b[a-z_]\w*(?=\s*(?:\+=|\?=|=(?!>)))/],
    ["operator", /\+=|\?=|=>|=|\||\*|\+|\?|->|!|&/],
    ["punctuation", /[{}()\[\]:;,.<>]/],
    ["number", /\b\d+\b/],
  ]),
});

const emfatic = createCodeLanguage({
  name: "emfatic",
  identifiers: ["emfatic"],
  tokenize: regexTokenizer([
    ...COMMON,
    ["attribute", /@[\w.]+/],
    ["keyword", /\b(?:package|import|class|abstract|interface|enum|datatype|attr|ref|val|op|extends|readonly|volatile|transient|unsettable|derived|unique|ordered|resolve|id|true|false|null)\b/],
    ["type", /\b(?:E[A-Z]\w*|[A-Z]\w*)\b/],
    ["operator", /[*?+]|\.\./],
    ["punctuation", /[{}();:,=\[\]]/],
  ]),
});

const LANGUAGE = { langium, emfatic, ecore: "xml" } as const;

/** A metamodel (.ecore): its XMI source and its class diagram, in two tabs. */
function MetamodelFile({ f }: { f: DefinitionFile }) {
  const [tab, setTab] = useState<"xmi" | "graph">("graph");
  const panelId = `fd-mm-${f.name.replace(/[^\w-]/g, "_")}`;
  return (
    <div className="fd-metamodel">
      <div className="fd-metamodel-head">
        <code className="fd-file-name">{f.name}</code>
        <TabList role="tablist" value={tab} onChange={(v) => setTab(v as "xmi" | "graph")} size="sm" aria-label={`${f.name} views`}>
          <Tab value="xmi" label="XMI" panelId={panelId} />
          <Tab value="graph" label="Graph" panelId={panelId} />
        </TabList>
      </div>
      <div id={panelId} role="tabpanel" className="fd-metamodel-panel">
        {tab === "xmi" ? (
          <CodeBlock highlightMode="spans" width="100%" code={f.code} language="xml" size="sm" hasLineNumbers title={f.name} hasCopyButton isCollapsible collapsibleThreshold={18} maxHeight={420} />
        ) : (
          <MetamodelDiagram xmi={f.code} name={f.name} />
        )}
      </div>
    </div>
  );
}

/* ───────── store ───────── */

interface OpenState {
  family: string;
  feature: string;
  selected: boolean;
  kindDefs: Record<string, KindDef>;
}
let state: OpenState | null = null;
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((l) => l());
const subscribe = (l: () => void) => {
  listeners.add(l);
  return () => listeners.delete(l);
};

let root: Root | null = null;

/** Opens the definitions dialog of `feature`. */
export function openFeatureDefinitions(s: OpenState): void {
  if (!root) {
    const host = document.createElement("div");
    host.id = "feature-definitions-root";
    document.body.appendChild(host);
    root = createRoot(host);
    root.render(
      <Theme theme={neutralTheme} mode="light">
        <FeatureDefinitionsDialog />
      </Theme>,
    );
  }
  state = s;
  emit();
}

function close() {
  state = null;
  emit();
}

/* ───────── view ───────── */

function KindGlyph({ def }: { def: KindDef }) {
  return (
    <svg width={18} height={18} viewBox="0 0 24 24" aria-hidden="true" style={{ flex: "none" }}>
      <rect width="24" height="24" rx="3" fill={def.color} />
      <path transform="translate(2 2) scale(0.8333)" fill="#ffffff" d={def.path} />
    </svg>
  );
}

/** Statements on consecutive lines of the source, shown as one block. */
function contiguousGroups(sts: DefinitionStatement[]): DefinitionStatement[] {
  const out: DefinitionStatement[] = [];
  for (const st of sts) {
    const prev = out[out.length - 1];
    if (prev && prev.line + prev.code.split("\n").length === st.line) {
      out[out.length - 1] = { ...prev, code: `${prev.code}\n${st.code}`, files: [...prev.files, ...st.files] };
    } else {
      out.push(st);
    }
  }
  return out;
}

function StatementView({ st, source }: { st: DefinitionStatement; source: string }) {
  return (
    <div className="fd-statement">
      <CodeBlock
        highlightMode="spans"
        width="100%"
        code={st.code}
        language={hlpl}
        size="sm"
        hasLineNumbers
        startLineNumber={st.line}
        title={source}
        hasCopyButton
        isWrapped
      />
      {st.files.map((f) => f.language === "ecore" ? <MetamodelFile key={f.name} f={f} /> : (
        <CodeBlock
          highlightMode="spans"
          width="100%"
          key={f.name}
          code={f.code}
          language={LANGUAGE[f.language] ?? undefined}
          size="sm"
          hasLineNumbers
          title={f.name}
          hasCopyButton
          isCollapsible
          collapsibleThreshold={14}
          maxHeight={320}
        />
      ))}
    </div>
  );
}

function KindCard({
  kind,
  def,
  entries,
  modules,
}: {
  kind: DefinitionKind;
  def: KindDef;
  entries: { module: string; condition: string }[];
  modules: Record<string, ModuleDefinitions>;
}) {
  const empty = entries.length === 0;
  return (
    <section className={`fd-card${empty ? " is-empty" : ""}`} aria-label={def.title} data-kind={kind}>
      <header className="fd-card-head">
        <KindGlyph def={def} />
        <Text weight="semibold">{def.title}</Text>
        {!empty && <Badge label={String(entries.length)} variant="neutral" />}
      </header>
      {empty ? (
        <Text color="secondary" size="sm">
          Nothing of this kind is defined for this feature.
        </Text>
      ) : (
        entries.map((e) => {
          const mod = modules[e.module];
          const own = mod?.statements.filter((s) => s.kind === kind) ?? [];
          // Bindings of a grammar module are inferred from the grammar (attachments, scopes)
          const inferred = kind === "integration" && own.length === 0;
          return (
            <div key={e.module} className="fd-module">
              <div className="fd-module-head">
                <code className="fd-module-name">{e.module === "Base" ? "Base (family level)" : e.module}</code>
                <Tooltip content={e.condition === "always active" ? "Active in every configuration" : `Active when ${e.condition}`}>
                  <span tabIndex={0}>
                    <Badge
                      label={e.condition === "always active" ? "always active" : `when ${e.condition}`}
                      variant={e.condition === "always active" ? "neutral" : "info"}
                    />
                  </span>
                </Tooltip>
              </div>
              {inferred ? (
                <Text color="secondary" size="sm">
                  Inferred from the grammar of this module (shown under Textual syntax): its
                  assignments bind to the attributes and references of the abstract syntax.
                </Text>
              ) : (
                contiguousGroups(own).map((st) => <StatementView key={st.line} st={st} source={mod.source} />)
              )}
            </div>
          );
        })
      )}
    </section>
  );
}

function FeatureDefinitionsDialog() {
  const s = useSyncExternalStore(subscribe, () => state);
  const [data, setData] = useState<FamilyDefinitionsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!s) return;
    let live = true;
    setError(null);
    setData(null);
    loadFamilyDefinitions(s.family).then(
      (d) => live && setData(d),
      (e) => live && setError(String(e?.message ?? e)),
    );
    return () => {
      live = false;
    };
  }, [s?.family, s?.feature, attempt]);

  const entriesOf = (kind: DefinitionKind) =>
    data?.featureKinds[s?.feature ?? ""]?.find((k) => k.kind === kind)?.modules ?? [];
  const total = data ? KIND_ORDER.reduce((n, k) => n + (entriesOf(k).length ? 1 : 0), 0) : 0;

  return (
    <Dialog isOpen={s !== null} onOpenChange={(open) => !open && close()} width="min(1180px, 94vw)" maxHeight="88vh">
      <DialogHeader
        title={s?.feature ?? ""}
        subtitle={
          s
            ? `${s.selected ? "Selected" : "Not selected"} in this configuration · ${
                data ? `${total} of 6 definition kinds` : "definitions"
              }`
            : undefined
        }
        onOpenChange={(open) => !open && close()}
        hasDivider
      />
      <SyntaxTheme theme={githubLight}>
      <div className="fd-body" aria-busy={!data && !error}>
        {error ? (
          <EmptyState
            title="The definitions could not be loaded"
            description={error}
            actions={<Button label="Retry" variant="secondary" onClick={() => setAttempt((a) => a + 1)} />}
          />
        ) : (
          <div className="fd-grid" aria-label={`Definitions of ${s?.feature ?? ""}`}>
            {KIND_ORDER.map((kind) => {
              const def = s?.kindDefs[kind];
              if (!def) return null;
              if (!data)
                return (
                  <section key={kind} className="fd-card" aria-label={`Loading ${def.title}`}>
                    <header className="fd-card-head">
                      <KindGlyph def={def} />
                      <Text weight="semibold">{def.title}</Text>
                    </header>
                    <Skeleton width="45%" height={14} />
                    <Skeleton width="100%" height={64} />
                  </section>
                );
              return <KindCard key={kind} kind={kind} def={def} entries={entriesOf(kind)} modules={data.modules} />;
            })}
          </div>
        )}
      </div>
      </SyntaxTheme>
    </Dialog>
  );
}
