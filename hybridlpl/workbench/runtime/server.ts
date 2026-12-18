import http from "node:http";
import path from "node:path";
import fs from "node:fs";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { pathToFileURL } from "node:url";

const execFileAsync = promisify(execFile);
import { WebSocketServer } from "ws";
import { familyDefinitions, featureKinds, rootFeatureOf } from "./featureDefinitions.js";
import { ANALYZER, FAMILY_LABELS, FEATURE_MODELS, GENERATED, WORKBENCH, familiesDirOf } from "./paths.js";

import {
  type AstNode,
  type AstNodeDescription,
  type CstNode,
  DefaultLinker,
  DefaultScopeProvider,
  DefaultValueConverter,
  DocumentState,
  EmptyFileSystem,
  GrammarAST,
  GrammarUtils,
  type LangiumDocument,
  type LinkingError,
  type Module,
  type ReferenceInfo,
  type Scope,
  EMPTY_SCOPE,
  StreamScope,
  URI,
  inject,
  isLinkingError,
  stream,
} from "langium";
import {
  type CompletionAcceptor,
  type CompletionContext,
  type NextFeature,
  DefaultCompletionProvider,
  createDefaultModule,
  createDefaultSharedModule,
  startLanguageServer,
  type LangiumServices,
  type LangiumSharedServices,
  type PartialLangiumServices,
} from "langium/lsp";
import { createConnection } from "vscode-languageserver/node.js";
import type { CancellationToken, CompletionParams, Range as LspRange } from "vscode-languageserver";
import {
  WebSocketMessageReader,
  WebSocketMessageWriter,
  toSocket,
} from "vscode-ws-jsonrpc";
import { validateEcoreStore } from "./validator.js";
import { conformsTo } from "./conformance.js";
import { classToLangiumType, langiumTypeToClass } from "./langium_names.js";
import { EcoreSessionStore } from "./ecore_store.js";
import {
  type RefValue,
  connectTarget,
  disconnectTarget,
  findReferenceDef,
  isManyUpper,
  refTargets,
  toRefValue,
  withRef,
} from "./refs.js";
import {
  buildSprottyDescriptor,
  readJsonIfExists,
  resolveProductDir,
} from "./bundle_loader.js";
import type {
  AbstractModel,
  ClassDef,
  DocumentTypeDesc,
  GraphicalModel,
  IntegrationModel,
  ProductDescriptor,
  SprottyDescriptor,
  TextualModel,
} from "./types.js";


export interface SemanticObject {
  id: string;
  className: string;
  origin: "graphical" | "textual";
  ownerId?: string;
  attrs: Record<string, unknown>;
  /** One target id per single-valued reference, a list of ids per multi-valued one (see refs.ts). */
  refs: Record<string, RefValue>;
}

export interface ProductSession {
  key: string;
  familyId: string;
  cfgId: string;
  productDir: string;
  config: ProductDescriptor | null;
  abstractModel: AbstractModel;
  graphicalModel: GraphicalModel | null;
  textualModel: TextualModel | null;
  integrationModel: IntegrationModel | null;
  analysisReport: { outcome?: string } | null;
  sprottyDescriptor: SprottyDescriptor | null;
  objects: SemanticObject[];
  layout: Record<string, { x: number; y: number }>;
  nextSeq: number;
  lastDiagnostics: Array<{ message: string; severity?: number; range?: unknown }>;
  lastValidationErrors: string[];
  isGraphicalRebuild?: boolean;
  lspLog: Array<{ event: string; detail?: unknown }>;
  langiumServices: Map<
    string,
    {
      shared: LangiumSharedServices;
      connection: Parameters<typeof createDefaultSharedModule>[0]["connection"];
    }
  >;
  ecoreStore: EcoreSessionStore;
  docRepresentedIds: Map<string, string[]>;
}

const sessions = new Map<string, ProductSession>();

/**
 * Supported textual structure of the generated editors. Reference resolution and reconciliation key on
 * the constructed class: each class has at most one textual rule, and each (class, reference) at most
 * one reference site. Products outside this boundary are rejected instead of resolved by first match.
 */
export function unsupportedTextualStructure(textual: TextualModel | null | undefined): string[] {
  const problems: string[] = [];
  const rulesByClass = new Map<string, number>();
  const sitesByRef = new Map<string, number>();
  for (const r of textual?.rules ?? []) {
    if (!r.constructs_class) continue;
    rulesByClass.set(r.constructs_class, (rulesByClass.get(r.constructs_class) ?? 0) + 1);
    for (const el of r.elements ?? []) {
      if (el.kind === "cross_ref" && el.feature) {
        const key = `${r.constructs_class}.${el.feature}`;
        sitesByRef.set(key, (sitesByRef.get(key) ?? 0) + 1);
      }
    }
  }
  for (const [cls, n] of rulesByClass) if (n > 1) problems.push(`${n} textual rules construct class '${cls}'`);
  for (const [ref, n] of sitesByRef) if (n > 1) problems.push(`${n} reference sites for '${ref}'`);
  return problems;
}

export function getOrCreateSession(familyId: string, cfgId: string): ProductSession {
  const key = `${familyId}/${cfgId}`;
  const existing = sessions.get(key);
  if (existing) return existing;

  const productDir = resolveProductDir(GENERATED, familyId, cfgId);

  const desc = readJsonIfExists<ProductDescriptor>(path.join(productDir, "product_descriptor.json"));
  const unsupported = unsupportedTextualStructure(desc?.textual);
  if (unsupported.length) {
    throw new Error(`Product ${key} is outside the supported editor structure: ${unsupported.join("; ")}`);
  }
  const ecorePath = path.join(productDir, "product.ecore");
  const absModel: AbstractModel = desc
    ? { name: desc.id, session_class: desc.session_class, classes: desc.classes }
    : (readJsonIfExists<AbstractModel>(path.join(productDir, "abstract.json")) ?? {
        session_class: "",
        classes: [],
      });
  const ecoreStore =
    desc && fs.existsSync(ecorePath)
      ? EcoreSessionStore.fromProductEcoreXmi(
          fs.readFileSync(ecorePath, "utf-8"),
          desc.session_class,
          `session://${familyId}/${cfgId}.xmi`
        )
      : new EcoreSessionStore(absModel, `session://${familyId}/${cfgId}.xmi`);

  const sess = makeSession({
    key,
    familyId,
    cfgId,
    productDir,
    config: readJsonIfExists<ProductDescriptor>(path.join(productDir, "configuration.json")) ?? (desc ? {
      ...desc,
      features: desc.features ?? {},
    } : null),
    abstractModel: absModel,
    graphicalModel: desc ? (desc.graphical ?? null) : readJsonIfExists<GraphicalModel>(path.join(productDir, "graphical.json")),
    textualModel: desc ? (desc.textual ?? null) : readJsonIfExists<TextualModel>(path.join(productDir, "textual.json")),
    integrationModel: desc
      ? (desc.integration ?? null)
      : readJsonIfExists<IntegrationModel>(path.join(productDir, "integration.json")),
    analysisReport: readJsonIfExists<{ outcome?: string }>(path.join(productDir, "analysis-report.json")) ?? desc,
    sprottyDescriptor:
      readJsonIfExists<SprottyDescriptor>(path.join(productDir, "sprotty-descriptor.json")) ??
      buildSprottyDescriptor(desc?.graphical),
    ecoreStore,
  });
  sessions.set(key, sess);
  return sess;
}

type SessionFields = Omit<
  ProductSession,
  | "objects"
  | "layout"
  | "nextSeq"
  | "lastDiagnostics"
  | "lastValidationErrors"
  | "isGraphicalRebuild"
  | "lspLog"
  | "langiumServices"
  | "docRepresentedIds"
>;

function makeSession(fields: SessionFields): ProductSession {
  const { ecoreStore } = fields;
  return {
    ...fields,
    get objects() {
      return ecoreStore.toDtos() as SemanticObject[];
    },
    layout: {},
    nextSeq: 1,
    lastDiagnostics: [],
    lastValidationErrors: [],
    lspLog: [],
    langiumServices: new Map(),
    docRepresentedIds: new Map(),
  };
}

/**
 * In-memory session for a product descriptor that is not on disk (hand-written descriptors in tests):
 * the session store is built from the descriptor's classes, and the session is not registered.
 */
export function sessionFromDescriptor(desc: ProductDescriptor, key = `memory/${desc.id ?? "product"}`): ProductSession {
  const absModel: AbstractModel = { name: desc.id, session_class: desc.session_class, classes: desc.classes };
  const [familyId, cfgId = ""] = key.split("/");
  return makeSession({
    key,
    familyId,
    cfgId,
    productDir: "",
    config: { ...desc, features: desc.features ?? {} },
    abstractModel: absModel,
    graphicalModel: desc.graphical ?? null,
    textualModel: desc.textual ?? null,
    integrationModel: desc.integration ?? null,
    analysisReport: desc,
    sprottyDescriptor: buildSprottyDescriptor(desc.graphical),
    ecoreStore: new EcoreSessionStore(absModel, `session://${key}.xmi`),
  });
}

export function resetSession(familyId: string, cfgId: string) {
  sessions.delete(`${familyId}/${cfgId}`);
}

/** The constructed families of the evaluation dataset (D6), in selector order: running example first. */
const DATASET_D6 = [
  "sm_example",
  "statemachine_extended",
  "statemachine_nested",
  "statemachine_guarded",
  "statemachine_no_unique",
  "project_workloads",
  "guarded_workflows",
  "guarded_workflows_modular",
];

/**
 * Spelling of a reference target's name at a cross-reference: the name itself if the reference's terminal
 * accepts it, otherwise its quoted form if the terminal accepts that (STRING); undefined if neither (the
 * target cannot be referenced from the text, cf. addressability). Datatype rules and the default (no
 * terminal given) keep the name.
 */
function referenceSpeller(terminal: GrammarAST.AbstractElement | undefined): (name: string) => string | undefined {
  const rule = terminal && GrammarAST.isRuleCall(terminal) ? terminal.rule.ref : undefined;
  if (!rule || !GrammarAST.isTerminalRule(rule)) return (name) => name;
  const re = GrammarUtils.terminalRegex(rule);
  const whole = new RegExp(`^(?:${re.source})$`, re.flags.replace(/[gy]/g, ""));
  return (name) => {
    if (whole.test(name)) return name;
    const quoted = `"${name.replace(/["\\]/g, "\\$&")}"`;
    return whole.test(quoted) ? quoted : undefined;
  };
}

/**
 * Content assist whose reference proposals are spelled as the reference's terminal requires. Langium
 * proposes nothing after a syntax error earlier in the document; in that case the request is retried on
 * the text from the start of the cursor's line, then from earlier line starts, so that Ctrl+Space keeps
 * working below a broken statement.
 */
class GenericHybridCompletionProvider extends DefaultCompletionProvider {
  private readonly documentFactory: LangiumServices["shared"]["workspace"]["LangiumDocumentFactory"];
  constructor(services: LangiumServices) {
    super(services);
    this.documentFactory = services.shared.workspace.LangiumDocumentFactory;
  }

  override async getCompletion(document: LangiumDocument, params: CompletionParams, cancelToken?: CancellationToken) {
    const result = await super.getCompletion(document, params, cancelToken);
    if (result?.items.length) return result;
    const text = document.textDocument.getText();
    const offset = document.textDocument.offsetAt(params.position);
    let lineStart = text.lastIndexOf("\n", offset - 1) + 1;
    for (let tries = 0; lineStart > 0 && tries < 50; tries++) {
      const startLine = document.textDocument.positionAt(lineStart).line;
      const slice = text.slice(lineStart, offset);
      const partial = this.documentFactory.fromString(slice, URI.parse(`${document.uri.toString()}.recovery`));
      const end = partial.textDocument.positionAt(slice.length);
      const retry = await super.getCompletion(partial, { ...params, position: end }, cancelToken);
      if (retry?.items.length) {
        const shift = (r?: LspRange) => r && { start: { ...r.start, line: r.start.line + startLine }, end: { ...r.end, line: r.end.line + startLine } };
        for (const item of retry.items) {
          const edit = item.textEdit as { range?: LspRange; insert?: LspRange; replace?: LspRange } | undefined;
          if (edit) Object.assign(edit, "range" in edit ? { range: shift(edit.range) } : { insert: shift(edit.insert), replace: shift(edit.replace) });
        }
        return retry;
      }
      lineStart = text.lastIndexOf("\n", lineStart - 2) + 1;
    }
    return result;
  }

  protected override completionForCrossReference(
    context: CompletionContext,
    next: NextFeature<GrammarAST.CrossReference>,
    acceptor: CompletionAcceptor
  ) {
    const spell = referenceSpeller(next.feature.terminal);
    return super.completionForCrossReference(context, next, (ctx, item) => {
      const name = "nodeDescription" in item && item.nodeDescription ? item.nodeDescription.name : undefined;
      if (name === undefined) return acceptor(ctx, item);
      const text = spell(name);
      if (text === undefined) return;
      acceptor(ctx, { ...item, label: text, filterText: text, insertText: text });
    });
  }
}

class GenericValueConverter extends DefaultValueConverter {
  protected override runConverter(
    rule: GrammarAST.AbstractRule,
    input: string,
    cstNode: CstNode
  ): string | number | boolean {
    if (rule?.name === "STRING" && input.length >= 2 && input.startsWith('"') && input.endsWith('"')) {
      return input.slice(1, -1).replace(/\\(["\\])/g, "$1");
    }
    if (rule?.name === "INT") {
      return parseInt(input, 10);
    }
    return super.runConverter(rule, input, cstNode) as string | number | boolean;
  }
}

class GenericHybridScopeProvider extends DefaultScopeProvider {
  private sess: ProductSession;
  constructor(services: LangiumServices, sess: ProductSession) {
    super(services);
    this.sess = sess;
  }

  override getScope(context: ReferenceInfo): Scope {
    const baseScope = super.getScope(context);
    const scopes =
      this.sess.integrationModel?.cross_notation_scopes ??
      this.sess.integrationModel?.scopes ??
      [];
    const srcType = langiumTypeToClass(context.container?.$type);
    const rule = (this.sess.textualModel?.rules ?? []).find((r) => r.constructs_class === srcType);
    const refEl = (rule?.elements ?? []).find(
      (el) => el.kind === "cross_ref" && el.feature === context.property
    );
    const siteId = refEl?.site_id;
    const matching =
      (siteId ? scopes.find((sc) => sc.site_id === siteId) : undefined) ??
      scopes.find(
        (sc) =>
          (sc.reference_feature ?? sc.feature) === context.property &&
          (!sc.source_class || !srcType || sc.source_class === srcType)
      );
    // A site without a scope binding resolves nothing: references are reported as unresolved rather
    // than resolved by the native (unscoped) Langium index.
    if (!matching) return EMPTY_SCOPE;

    const tgtClass = matching.target_class;
    const nameAttr = matching.naming_attribute;
    const syntheticUri = URI.parse(`memory:///${this.sess.key}/domain.dsl`);
    const hierarchy = new Map((this.sess.abstractModel?.classes ?? []).map((c) => [c.name, c] as const));
    const candidates = this.sess.objects.filter(
      (o) => conformsTo(hierarchy, o.className, tgtClass) && o.attrs[nameAttr] !== undefined
    );
    const nameCount = new Map<string, number>();
    for (const o of candidates) nameCount.set(String(o.attrs[nameAttr]), (nameCount.get(String(o.attrs[nameAttr])) ?? 0) + 1);
    const descs: AstNodeDescription[] = candidates
      .map((o) => {
        const node: AstNode & Record<string, unknown> = {
          $type: classToLangiumType(tgtClass),
          [nameAttr]: o.attrs[nameAttr],
          $domainId: o.id,
          $ambiguousWith: (nameCount.get(String(o.attrs[nameAttr])) ?? 1) - 1,
        };
        return {
          node,
          name: String(o.attrs[nameAttr]),
          type: tgtClass,
          documentUri: syntheticUri,
          path: `/${tgtClass}/${o.id}`,
        };
      });
    // Objects declared in the edited text but not yet committed are admitted only as targets of the
    // declared class whose names are not already committed; the edit is still validated (keys,
    // ambiguity) before it is committed. No other native candidate is visible.
    const committedNames = new Set(candidates.map((o) => String(o.attrs[nameAttr])));
    const fresh = baseScope
      .getAllElements()
      .filter((d) => d.type === tgtClass && !committedNames.has(d.name))
      .toArray();
    return new StreamScope(stream(descs), new StreamScope(stream(fresh)));
  }
}

/** Resolution states of a textual reference: unresolved (default Langium error), unique, or ambiguous. */
class GenericHybridLinker extends DefaultLinker {
  override getCandidate(refInfo: ReferenceInfo): AstNodeDescription | LinkingError {
    const candidate = super.getCandidate(refInfo);
    if (isLinkingError(candidate)) return candidate;
    const others = (candidate.node as (AstNode & { $ambiguousWith?: number }) | undefined)?.$ambiguousWith ?? 0;
    if (others > 0) {
      return {
        ...refInfo,
        message: `Ambiguous reference '${refInfo.reference.$refText}': ${others + 1} ${candidate.type} objects have this name`,
      };
    }
    return candidate;
  }
}

function formatLiteralForRule(val: unknown, terminals: string[] | undefined, refTerminal?: string): string {
  if (typeof val === "number") return String(val);
  const s = String(val);
  if (refTerminal === "STRING") {
    return `"${s.replace(/\\/g, "\\\\").replace(/"/g, '\\"')}"`;
  }
  if (refTerminal === "ID") return s;
  if (terminals && terminals.includes("ID") && /^[_a-zA-Z][\w_]*$/.test(s)) return s;
  return `"${s.replace(/\\/g, "\\\\").replace(/"/g, '\\"')}"`;
}

/** Print width of the textual projection and the indent of a statement's continuation lines. */
export const PRINT_WIDTH = 40;
const CONTINUATION_INDENT = "    ";

export function renderTextualProjection(sess: ProductSession, ownerId?: string): string {
  const rules = (sess.textualModel?.rules ?? []).filter((r) => r.constructs_class);
  const objById = new Map(sess.objects.map((o) => [o.id, o]));
  const classDefs = new Map<string, ClassDef>();
  for (const c of sess.abstractModel?.classes ?? []) classDefs.set(c.name, c);
  const scopes =
    sess.integrationModel?.cross_notation_scopes ??
    sess.integrationModel?.scopes ??
    [];

  const lines: string[] = [];
  for (const rl of rules) {
    const cname = rl.constructs_class;
    const matching = sess.objects.filter(
      (o) => o.className === cname && (ownerId ? o.ownerId === ownerId : !o.ownerId)
    );
    for (const obj of matching) {
      const tokens: string[] = [];
      const keywordAt = new Set<number>();  // positions of keyword tokens (never literals)
      for (const el of rl.elements ?? []) {
        if (el.kind === "keyword" && el.value) {
          keywordAt.add(tokens.length);
          tokens.push(el.value);
        } else if (el.kind === "assignment" && el.feature) {
          const val = obj.attrs[el.feature];
          if (val !== undefined) {
            const terms = el.terminals?.length ? el.terminals : el.terminal ? [el.terminal] : undefined;
            tokens.push(formatLiteralForRule(val, terms));
          }
        } else if (el.kind === "cross_ref" && el.feature && el.target_class) {
          const targets = refTargets(obj.refs[el.feature]);
          const many =
            Array.isArray(obj.refs[el.feature]) || isManyUpper(findReferenceDef(classDefs, obj.className, el.feature)?.upper);
          const tdef = classDefs.get(el.target_class);
          const sc =
            (el.site_id ? scopes.find((s) => s.site_id === el.site_id) : undefined) ??
            scopes.find(
              (s) =>
                (s.reference_feature ?? s.feature) === el.feature &&
                (!s.source_class || s.source_class === cname)
            );
          const na = sc?.naming_attribute || tdef?.name_attribute || "name";
          const nameOf = (tid: string | undefined) => {
            const tobj = tid ? objById.get(tid) : undefined;
            return formatLiteralForRule(tobj ? tobj.attrs[na] : "UNKNOWN", undefined, el.ref_terminal);
          };
          if (many) {
            // A multi-valued reference is rendered as a comma-separated list of cross-references.
            if (targets.length > 0) tokens.push(targets.map(nameOf).join(", "));
          } else {
            tokens.push(nameOf(targets[0]));
          }
        }
      }
      // No space after an opening bracket keyword, nor before a closing bracket or ';' keyword
      const glued = (i: number) =>
        (keywordAt.has(i - 1) && tokens[i - 1] === "[") || (keywordAt.has(i) && (tokens[i] === "]" || tokens[i] === ";"));
      // Print width: a statement longer than PRINT_WIDTH continues on indented lines, broken only
      // before a keyword that starts an element (never inside a value, before a closing bracket or ';').
      const breakable = (i: number) => i > 0 && keywordAt.has(i) && !glued(i) && ![")", "}", ","].includes(tokens[i]);
      let stmt = "";
      let col = 0;
      tokens.forEach((t, i) => {
        // width of the unit starting here: the token and the tokens glued to it
        let unit = t.length + (i === 0 || glued(i) ? 0 : 1);
        for (let j = i + 1; j < tokens.length && glued(j); j++) unit += tokens[j].length;
        if (breakable(i) && col + unit > PRINT_WIDTH) {
          stmt += `\n${CONTINUATION_INDENT}${t}`;
          col = CONTINUATION_INDENT.length + t.length;
        } else {
          const piece = i === 0 || glued(i) ? t : ` ${t}`;
          stmt += piece;
          col += piece.length;
        }
      });
      lines.push(stmt);
    }
  }
  return lines.join("\n") + (lines.length ? "\n" : "");
}

/** Resolved target AST nodes of a parsed cross-reference: one `Reference`, or a list of them (`+=`). */
function astRefTargets(value: unknown): Array<Record<string, unknown>> {
  const items = Array.isArray(value) ? value : value === undefined || value === null ? [] : [value];
  const out: Array<Record<string, unknown>> = [];
  for (const it of items) {
    const ref = (it as { ref?: Record<string, unknown> } | null)?.ref;
    if (ref) out.push(ref);
  }
  return out;
}

function syncTextualAstToStore(
  sess: ProductSession,
  rootAst: Record<string, unknown>,
  docUriStr: string,
  docTypeObj: DocumentTypeDesc | undefined
) {
  const rules = (sess.textualModel?.rules ?? []).filter((r) => r.constructs_class);
  const classDefs = new Map<string, ClassDef>();
  for (const c of sess.abstractModel.classes) classDefs.set(c.name, c);

  const isRoot = docTypeObj ? Boolean(docTypeObj.is_session_document) : !docUriStr.match(/\/owner_([^/]+)\.dsl$/);
  const ownerMatch = docUriStr.match(/\/owner_([^/]+)\.dsl$/);
  const ownerId = !isRoot && ownerMatch ? ownerMatch[1] : undefined;

  // Only replace textual objects belonging to THIS document_type!
  const docTypeClasses = new Set<string>();
  if (!isRoot && docTypeObj?.semantic_type) {
    docTypeClasses.add(docTypeObj.semantic_type);
  } else if (docTypeObj?.containment_feature) {
    const rootDef = classDefs.get(sess.abstractModel.session_class);
    for (const cf of String(docTypeObj.containment_feature).split(",")) {
      const ref = (rootDef?.references ?? []).find((r) => r.name === cf.trim());
      if (ref) docTypeClasses.add(ref.target);
    }
  } else {
    for (const r of rules) {
      if (r.constructs_class) docTypeClasses.add(r.constructs_class);
    }
  }

  const prevRepIds = new Set(sess.docRepresentedIds.get(docUriStr) ?? []);
  const nextRepIds: string[] = [];

  const preserved = sess.objects.filter((o) => {
    if (ownerId) {
      return !(o.ownerId === ownerId && docTypeClasses.has(o.className));
    }
    if (!docTypeClasses.has(o.className)) return true;
    // Retain graphical objects NOT previously committed to this document;
    // objects previously represented by this document are reconciled against the new AST.
    return o.origin === "graphical" && !o.ownerId && !prevRepIds.has(o.id);
  });

  // Features a document represents for a class: replaced (or removed) by an edit of that document.
  // Every other feature of an existing object belongs to another notation and is preserved.
  const representedFeatures = (cls: string): Set<string> => {
    const out = new Set<string>();
    for (const r of rules) {
      if (r.constructs_class !== cls) continue;
      for (const el of r.elements ?? []) {
        if ((el.kind === "assignment" || el.kind === "cross_ref") && el.feature) out.add(el.feature);
      }
    }
    return out;
  };
  const mergeRepresented = <T,>(existing: Record<string, T>, parsed: Record<string, T>, repr: Set<string>) => {
    const kept: Record<string, T> = {};
    for (const [k, v] of Object.entries(existing)) if (!repr.has(k)) kept[k] = v;
    return { ...kept, ...parsed };
  };
  const pickRepresented = <T,>(o: Record<string, T>, repr: Set<string>) =>
    Object.fromEntries(Object.entries(o).filter(([k]) => repr.has(k))) as Record<string, T>;

  const getNameAttr = (cdef: ClassDef | undefined) =>
    cdef?.name_attribute ?? cdef?.attributes?.find((a) => a.name === "name")?.name;

  const byKey = new Map<string, SemanticObject>();
  // All existing objects per name: equal names are matched one-to-one, never collapsed into one object.
  const byKeyAll = new Map<string, SemanticObject[]>();
  const usedExisting = new Set<string>();
  for (const o of sess.objects) {
    const cdef = classDefs.get(o.className);
    const na = getNameAttr(cdef);
    if (na && o.attrs[na] !== undefined && o.ownerId === ownerId) {
      const k = `${o.className}:${o.attrs[na]}`;
      byKey.set(k, o);
      byKeyAll.set(k, [...(byKeyAll.get(k) ?? []), o]);
    }
  }
  const takeUnused = (k: string): SemanticObject | undefined => {
    const hit = (byKeyAll.get(k) ?? []).find((o) => !usedExisting.has(o.id));
    if (hit) usedExisting.add(hit.id);
    return hit;
  };

  const nextTextualObjs: SemanticObject[] = [];
  const nextLayout = { ...sess.layout };

  if (!isRoot && ownerId) {
    // Per-object fragment: target class determined directly from docTypeObj.semantic_type
    const tgtCls = docTypeObj?.semantic_type;
    if (tgtCls && classDefs.has(tgtCls)) {
      const cdef = classDefs.get(tgtCls);
      const attrs: Record<string, unknown> = {};
      for (const a of cdef?.attributes ?? []) {
        if (rootAst[a.name] !== undefined) attrs[a.name] = rootAst[a.name];
      }
      const refs: Record<string, RefValue> = {};
      for (const r of cdef?.references ?? []) {
        if (r.containment) continue;
        const ids: string[] = [];
        for (const tAst of astRefTargets(rootAst[r.name])) {
          if (typeof tAst.$domainId === "string") {
            ids.push(tAst.$domainId);
          } else {
            const tDef = classDefs.get(r.target);
            const tNa = getNameAttr(tDef);
            const matched = sess.objects.find(
              (o) => conformsTo(classDefs, o.className, r.target) && tNa && o.attrs[tNa] === tAst[tNa]
            );
            if (matched) ids.push(matched.id);
          }
        }
        const value = toRefValue(ids, isManyUpper(r.upper));
        if (value !== undefined) refs[r.name] = value;
      }
      const existingOwned = sess.objects.find((o) => o.ownerId === ownerId && o.className === tgtCls);
      const id = existingOwned?.id ?? `${tgtCls.toLowerCase()}_t${sess.nextSeq++}`;
      const reprO = representedFeatures(tgtCls);
      nextTextualObjs.push({
        id,
        className: tgtCls,
        origin: "textual",
        ownerId,
        attrs: existingOwned ? mergeRepresented(existingOwned.attrs, attrs, reprO) : attrs,
        refs: existingOwned ? mergeRepresented(existingOwned.refs, refs, reprO) : refs,
      });
      nextRepIds.push(id);
    }
  } else {
    const rootClassDef = classDefs.get(sess.abstractModel.session_class);
    if (!rootClassDef) return;

    for (const ref of rootClassDef.references ?? []) {
      const items = rootAst[ref.name] as Array<Record<string, unknown>> | undefined;
      if (!Array.isArray(items)) continue;
      const tgtCls = ref.target;
      const cdef = classDefs.get(tgtCls);
      const na = getNameAttr(cdef);
      const repr = representedFeatures(tgtCls);

      // Single-object in-place textual rename preservation (order-independent):
      const existingOfClass = sess.objects.filter((o) => o.className === tgtCls && !o.ownerId);
      const parsedNames = na ? items.map((it) => it[na]) : [];
      const existingNames = na ? existingOfClass.map((o) => o.attrs[na]) : [];
      let renamedTarget: SemanticObject | undefined;
      let renamedToVal: unknown;
      if (na && existingOfClass.length === items.length && items.length > 0) {
        const missingExisting = existingOfClass.filter((o) => !parsedNames.includes(o.attrs[na]));
        const addedParsed = parsedNames.filter((pn) => !existingNames.includes(pn));
        if (missingExisting.length === 1 && addedParsed.length === 1) {
          renamedTarget = missingExisting[0];
          renamedToVal = addedParsed[0];
        }
      }

      const structKey = (cls: string, attrs: Record<string, unknown>, refs: Record<string, RefValue>) => {
        const aStr = Object.entries(attrs).sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => `${k}=${JSON.stringify(v)}`).join(",");
        const rStr = Object.entries(refs)
          .filter(([, v]) => refTargets(v).length > 0)
          .sort(([a], [b]) => a.localeCompare(b))
          .map(([k, v]) => `${k}=${refTargets(v).join(";")}`)
          .join(",");
        return `${cls}|${aStr}|${rStr}`;
      };

      const parsedItems: Array<{ attrs: Record<string, unknown>; refs: Record<string, RefValue>; sig: string }> = [];
      for (const item of items) {
        const attrs: Record<string, unknown> = {};
        for (const a of cdef?.attributes ?? []) {
          if (item[a.name] !== undefined) attrs[a.name] = item[a.name];
        }
        const refs: Record<string, RefValue> = {};
        for (const r of cdef?.references ?? []) {
          if (r.containment) continue;
          const ids: string[] = [];
          for (const targetAst of astRefTargets(item[r.name])) {
            if (typeof targetAst.$domainId === "string") {
              ids.push(targetAst.$domainId);
            } else {
              const tDef = classDefs.get(r.target);
              const tNa = getNameAttr(tDef);
              const tNameVal = tNa ? targetAst[tNa] : undefined;
              const matched =
                (tNameVal !== undefined && byKey.get(`${r.target}:${String(tNameVal)}`)) ||
                nextTextualObjs.find(
                  (no) => conformsTo(classDefs, no.className, r.target) && tNa && no.attrs[tNa] === tNameVal
                ) ||
                preserved.find(
                  (po) => conformsTo(classDefs, po.className, r.target) && tNa && po.attrs[tNa] === tNameVal
                );
              if (matched) ids.push(matched.id);
            }
          }
          const value = toRefValue(ids, isManyUpper(r.upper));
          if (value !== undefined) refs[r.name] = value;
        }
        parsedItems.push({ attrs, refs, sig: structKey(tgtCls, attrs, refs) });
      }

      if (na) {
        for (const { attrs, refs } of parsedItems) {
          const existingByName = attrs[na] !== undefined ? takeUnused(`${tgtCls}:${attrs[na]}`) : undefined;
          if (renamedTarget && attrs[na] === renamedToVal) {
            const updated: SemanticObject = {
              ...renamedTarget,
              attrs: mergeRepresented(renamedTarget.attrs, attrs, repr),
              refs: mergeRepresented(renamedTarget.refs, refs, repr),
            };
            if (renamedTarget.origin === "graphical") {
              const pIdx = preserved.findIndex((p) => p.id === renamedTarget!.id);
              if (pIdx >= 0) preserved[pIdx] = updated;
              else preserved.push(updated);
            } else {
              nextTextualObjs.push(updated);
            }
            nextRepIds.push(updated.id);
            byKey.set(`${tgtCls}:${attrs[na]}`, updated);
          } else if (existingByName && existingByName.origin === "graphical") {
            const pIdx = preserved.findIndex((p) => p.id === existingByName.id);
            const merged = {
              ...existingByName,
              attrs: mergeRepresented(existingByName.attrs, attrs, repr),
              refs: mergeRepresented(existingByName.refs, refs, repr),
            };
            if (pIdx >= 0) preserved[pIdx] = merged;
            else preserved.push(merged);
            nextRepIds.push(merged.id);
          } else {
            const id = existingByName?.id ?? `${tgtCls.toLowerCase()}_t${sess.nextSeq++}`;
            const obj: SemanticObject = {
              id,
              className: tgtCls,
              origin: "textual",
              attrs: existingByName ? mergeRepresented(existingByName.attrs, attrs, repr) : attrs,
              refs: existingByName ? mergeRepresented(existingByName.refs, refs, repr) : refs,
            };
            nextTextualObjs.push(obj);
            nextRepIds.push(id);
            if (attrs[na] !== undefined) byKey.set(`${tgtCls}:${attrs[na]}`, obj);
            if (!nextLayout[id]) {
              nextLayout[id] = { x: 80 + ((preserved.length + nextTextualObjs.length - 1) * 160), y: 120 };
            }
          }
        }
      } else {
        // Unnamed objects (e.g. Transition/Guard): scoped correspondence with 1-to-1 structural matching,
        // single-edge retarget preservation, deletion of unmatched prevRepIds, and distinct parallel edges.
        const sigOf = (o: SemanticObject) =>
          structKey(o.className, pickRepresented(o.attrs, repr), pickRepresented(o.refs, repr));
        const prevObjs = existingOfClass.filter((o) => prevRepIds.has(o.id));
        const matchedPrev = new Set<string>();
        const matchedGraphical = new Set<string>();
        const unmatchedParsedIdx: number[] = [];

        for (let pi = 0; pi < parsedItems.length; pi++) {
          const p = parsedItems[pi];
          const prevMatch = prevObjs.find(
            (po) => !matchedPrev.has(po.id) && sigOf(po) === p.sig
          );
          if (prevMatch) {
            matchedPrev.add(prevMatch.id);
            if (prevMatch.origin === "graphical") {
              if (!preserved.some((x) => x.id === prevMatch.id)) preserved.push(prevMatch);
            } else {
              nextTextualObjs.push(prevMatch);
            }
            nextRepIds.push(prevMatch.id);
            continue;
          }
          const graphMatch = preserved.find(
            (po) =>
              po.origin === "graphical" &&
              !matchedPrev.has(po.id) &&
              !matchedGraphical.has(po.id) &&
              sigOf(po) === p.sig
          );
          if (graphMatch) {
            matchedGraphical.add(graphMatch.id);
            nextRepIds.push(graphMatch.id);
            continue;
          }
          unmatchedParsedIdx.push(pi);
        }

        const unmatchedPrev = prevObjs.filter((po) => !matchedPrev.has(po.id));
        if (unmatchedPrev.length === 1 && unmatchedParsedIdx.length === 1) {
          const targetObj = unmatchedPrev[0];
          const p = parsedItems[unmatchedParsedIdx[0]];
          const updated: SemanticObject = {
            ...targetObj,
            attrs: mergeRepresented(targetObj.attrs, p.attrs, repr),
            refs: mergeRepresented(targetObj.refs, p.refs, repr),
          };
          if (targetObj.origin === "graphical") {
            const pIdx = preserved.findIndex((x) => x.id === targetObj.id);
            if (pIdx >= 0) preserved[pIdx] = updated;
            else preserved.push(updated);
          } else {
            nextTextualObjs.push(updated);
          }
          nextRepIds.push(updated.id);
        } else {
          for (const pi of unmatchedParsedIdx) {
            const p = parsedItems[pi];
            const id = `${tgtCls.toLowerCase()}_t${sess.nextSeq++}`;
            const obj: SemanticObject = { id, className: tgtCls, origin: "textual", attrs: p.attrs, refs: p.refs };
            nextTextualObjs.push(obj);
            nextRepIds.push(id);
            if (!nextLayout[id]) {
              nextLayout[id] = { x: 80 + ((preserved.length + nextTextualObjs.length - 1) * 160), y: 120 };
            }
          }
        }
      }
    }
  }

  const candidateObjects = [...preserved, ...nextTextualObjs];
  const valDesc = { ...sess.abstractModel, integration: sess.integrationModel ?? undefined };
  const valRes = validateEcoreStore(sess.ecoreStore, sess.textualModel, candidateObjects, valDesc);
  if (!valRes.valid) {
    // Reject invalid semantic state without corrupting last valid sess.objects or docRepresentedIds!
    sess.lastValidationErrors = valRes.errors;
    sess.lspLog.push({ event: "semantic_validation_rejected_textual", detail: valRes.errors });
    return;
  }
  sess.lastValidationErrors = [];
  sess.ecoreStore.applyCandidateDiff(candidateObjects);
  sess.docRepresentedIds.set(docUriStr, nextRepIds);
  sess.layout = nextLayout;
}

async function attachLangiumSession(
  sess: ProductSession,
  docTypeId: string,
  connection: Parameters<typeof createDefaultSharedModule>[0]["connection"]
) {
  const docTypeObj = (sess.integrationModel?.document_types ?? []).find((d) => d.id === docTypeId)
    ?? { id: docTypeId, is_session_document: true };
  let genModPath = path.join(sess.productDir, "langium", docTypeId, "generated", "module.ts");
  if (!fs.existsSync(genModPath)) {
    genModPath = path.join(sess.productDir, "langium", "generated", "module.ts");
  }
  // The generated Langium modules import langium: resolve it from the workbench's dependencies
  const genNm = path.join(GENERATED, "node_modules");
  const wbNm = path.join(WORKBENCH, "node_modules");
  if (!fs.existsSync(genNm) && fs.existsSync(wbNm)) {
    fs.symlinkSync(wbNm, genNm, "junction");
  }
  const mod = (await import(pathToFileURL(genModPath).href)) as Record<
    string,
    Module<LangiumServices, PartialLangiumServices>
  >;
  const sharedKey = Object.keys(mod).find((k) => k.endsWith("GeneratedSharedModule"))!;
  const langKey = Object.keys(mod).find((k) => k.endsWith("GeneratedModule") && k !== sharedKey)!;

  const shared = inject(
    createDefaultSharedModule({ connection, ...EmptyFileSystem }),
    mod[sharedKey] as unknown as Module<LangiumSharedServices, Partial<LangiumSharedServices>>
  );
  const customModule: Module<LangiumServices, PartialLangiumServices> = {
    parser: {
      ValueConverter: () => new GenericValueConverter(),
    },
    lsp: {
      CompletionProvider: (services: LangiumServices) => new GenericHybridCompletionProvider(services),
    },
    references: {
      ScopeProvider: (services: LangiumServices) => new GenericHybridScopeProvider(services, sess),
      Linker: (services: LangiumServices) => new GenericHybridLinker(services),
    },
  };
  const langServices: LangiumServices = inject(
    createDefaultModule({ shared }) as unknown as Module<LangiumServices, PartialLangiumServices>,
    mod[langKey],
    customModule
  );
  shared.ServiceRegistry.register(langServices);

  shared.workspace.DocumentBuilder.onBuildPhase(DocumentState.Validated, async (docs) => {
    for (const doc of docs) {
      if (doc.uri.scheme === "memory") continue;
      const diags = (doc.diagnostics ?? []).map((d) => ({
        message: d.message,
        severity: d.severity,
        range: d.range,
      }));
      sess.lastDiagnostics = diags;
      sess.lspLog.push({ event: "document_validated", detail: { docTypeId, uri: doc.uri.toString(), diagnostics: diags } });
      const hasErrors = diags.some((d) => d.severity === 1);
      if (!hasErrors && doc.parseResult?.value && !sess.isGraphicalRebuild) {
        syncTextualAstToStore(
          sess,
          doc.parseResult.value as unknown as Record<string, unknown>,
          doc.uri.toString(),
          docTypeObj
        );
        await rebuildSessionDocs(sess, docTypeId);
      }
    }
  });

  sess.langiumServices.set(docTypeId, { shared, connection });
  startLanguageServer(shared);
}

async function rebuildSessionDocs(sess: ProductSession, excludeDocTypeId?: string) {
  for (const [docTypeId, { shared, connection }] of sess.langiumServices.entries()) {
    if (excludeDocTypeId && docTypeId === excludeDocTypeId) continue;
    const allDocs = shared.workspace.LangiumDocuments.all.toArray();
    const userUris = allDocs.filter((d) => d.uri.scheme !== "memory").map((d) => d.uri);
    if (userUris.length > 0) {
      sess.isGraphicalRebuild = true;
      try {
        await shared.workspace.DocumentBuilder.update(userUris, []);
      } catch (err) {
        // The editor of this document type disconnected (tab closed or reloaded) during the rebuild:
        // drop its services instead of failing the other editors' rebuild (or the server)
        sess.lspLog.push({ event: "rebuild_skipped", detail: { docTypeId, error: String(err) } });
        if (sess.langiumServices.get(docTypeId)?.connection === connection) sess.langiumServices.delete(docTypeId);
        continue;
      } finally {
        sess.isGraphicalRebuild = false;
      }
      if (connection) {
        for (const uri of userUris) {
          const doc = shared.workspace.LangiumDocuments.getDocument(uri);
          if (doc) {
            const diagnostics = doc.diagnostics ?? [];
            try {
              await connection.sendDiagnostics({ uri: uri.toString(), diagnostics });
            } catch {
              continue; // disconnected meanwhile
            }
            sess.lspLog.push({
              event: "publishDiagnostics",
              detail: { docTypeId, uri: uri.toString(), messages: diagnostics.map((d) => d.message) },
            });
          }
        }
      }
    }
  }
}

export interface ToolResult {
  status: number;
  body: Record<string, unknown>;
}

/**
 * Reference-edge tools (descriptor tools `ConnectReference` / `DisconnectReference` of a
 * `ReferenceEdgeMapping`). Connect adds `targetId` to the owner's reference (replacing the target of a
 * single-valued reference); disconnect removes it. The owner must be drawn by the mapping's source node
 * mapping and the target by its target node mapping (class or subclass). The candidate store is
 * validated before it is committed, as for every other graphical tool.
 */
export async function applyReferenceTool(
  sess: ProductSession,
  tool: "connect" | "disconnect",
  mappingId: string,
  sourceId: string,
  targetId: string
): Promise<ToolResult> {
  const rd = (sess.sprottyDescriptor?.reference_edges ?? []).find((r) => r.id === mappingId);
  if (!rd || !rd.capabilities?.[tool]) {
    return { status: 403, body: { ok: false, error: `Capability '${tool}' disabled for ${mappingId}` } };
  }
  const objects = sess.objects;
  const src = objects.find((o) => o.id === sourceId);
  const tgt = objects.find((o) => o.id === targetId);
  if (!src || !tgt) {
    return { status: 404, body: { ok: false, error: `Object not found: ${!src ? sourceId : targetId}` } };
  }
  const hierarchy = new Map((sess.abstractModel?.classes ?? []).map((c) => [c.name, c] as const));
  const nodes = sess.sprottyDescriptor?.nodes ?? [];
  const srcCls = nodes.find((n) => n.id === rd.source_node)?.domain_class ?? rd.domain_class;
  const tgtCls = nodes.find((n) => n.id === rd.target_node)?.domain_class ?? rd.target_class;
  const reject = (errors: string[]): ToolResult => {
    sess.lastValidationErrors = errors;
    return { status: 422, body: { ok: false, errors } };
  };
  if (!conformsTo(hierarchy, src.className, srcCls) || !conformsTo(hierarchy, src.className, rd.domain_class)) {
    return reject([`'${src.id}' (${src.className}) is not a source of reference edge '${rd.id}' (expected ${srcCls})`]);
  }
  if (!conformsTo(hierarchy, tgt.className, tgtCls)) {
    return reject([`'${tgt.id}' (${tgt.className}) is not a target of reference edge '${rd.id}' (expected ${tgtCls})`]);
  }
  const many = sess.ecoreStore.isManyReference(src.className, rd.reference);
  if (many === undefined) {
    return reject([`'${src.className}' has no non-containment reference '${rd.reference}'`]);
  }
  const current = refTargets(src.refs[rd.reference]);
  if (tool === "connect" && current.includes(tgt.id)) {
    return reject([`'${src.id}.${rd.reference}' already targets '${tgt.id}'`]);
  }
  if (tool === "disconnect" && !current.includes(tgt.id)) {
    return reject([`'${src.id}.${rd.reference}' does not target '${tgt.id}'`]);
  }
  const next =
    tool === "connect"
      ? connectTarget(src.refs[rd.reference], tgt.id, many)
      : disconnectTarget(src.refs[rd.reference], tgt.id, many);
  const candidate = objects.map((o) => (o.id === src.id ? { ...o, refs: withRef(o.refs, rd.reference, next) } : o));
  const valDesc = { ...sess.abstractModel, integration: sess.integrationModel ?? undefined };
  const valRes = validateEcoreStore(sess.ecoreStore, sess.textualModel, candidate, valDesc);
  if (!valRes.valid) return reject(valRes.errors);
  sess.lastValidationErrors = [];
  if (tool === "connect") sess.ecoreStore.addReferenceTarget(src.id, rd.reference, tgt.id);
  else sess.ecoreStore.removeReferenceTarget(src.id, rd.reference, tgt.id);
  await rebuildSessionDocs(sess);
  return { status: 200, body: { ok: true, objects: sess.objects } };
}

async function readJsonBody(req: http.IncomingMessage): Promise<Record<string, unknown>> {
  const chunks: Buffer[] = [];
  for await (const ch of req) chunks.push(ch as Buffer);
  return JSON.parse(Buffer.concat(chunks).toString("utf-8") || "{}") as Record<string, unknown>;
}

export async function startWorkbenchServer(port = 0) {
  const runtimeDir = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"));
  const buildRes = await Bun.build({
    entrypoints: [path.join(runtimeDir, "client.ts")],
    outdir: path.join(runtimeDir, "dist"),
    target: "browser",
    format: "esm",
    splitting: false,
    sourcemap: "inline",
  });
  if (!buildRes.success) {
    throw new Error("Runtime client build failed: " + JSON.stringify(buildRes.logs));
  }
  // Astryx design-system styles of the interactive workbench, a stylesheet of their own so that the
  // compact view (?compact=1, the paper's figures) never loads them; fonts are inlined
  const astryxRes = await Bun.build({
    entrypoints: [path.join(runtimeDir, "react", "astryx.css")],
    outdir: path.join(runtimeDir, "dist"),
    naming: { entry: "[name].[ext]", asset: "[name]-[hash].[ext]" },
  });
  if (!astryxRes.success) {
    throw new Error("Astryx stylesheet build failed: " + JSON.stringify(astryxRes.logs));
  }

  const indexHtml = await Bun.file(path.join(runtimeDir, "index.html")).text();
  const clientJs = await Bun.file(path.join(runtimeDir, "dist", "client.js")).text();
  const cssFile = Bun.file(path.join(runtimeDir, "dist", "client.css"));
  const clientCss = (await cssFile.exists()) ? await cssFile.text() : "";
  const astryxCss = await Bun.file(path.join(runtimeDir, "dist", "astryx.css")).text();

  const server = http.createServer(async (req, res) => {
    const url = new URL(req.url || "/", "http://localhost");
    const p = url.pathname;

    if (req.method === "GET" && (p === "/" || p.startsWith("/product/"))) {
      res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
      res.end(indexHtml);
      return;
    }
    if (req.method === "GET" && p === "/client.js") {
      res.writeHead(200, { "Content-Type": "application/javascript; charset=utf-8" });
      res.end(clientJs);
      return;
    }
    if (req.method === "GET" && p === "/client.css") {
      res.writeHead(200, { "Content-Type": "text/css; charset=utf-8" });
      res.end(clientCss);
      return;
    }
    if (req.method === "GET" && p === "/astryx.css") {
      res.writeHead(200, { "Content-Type": "text/css; charset=utf-8" });
      res.end(astryxCss);
      return;
    }

    if (req.method === "GET" && p === "/api/families") {
      const resultsDir = GENERATED;
      const fmDir = FEATURE_MODELS;
      const families: Array<{ family_id: string; label?: string; manifest: unknown; derived: unknown; uvl: string }> = [];
      const labels = (readJsonIfExists(FAMILY_LABELS) ?? {}) as Record<string, string>;
      for (const fname of fs.readdirSync(resultsDir).filter((f) => f.endsWith("_manifest.json"))) {
        const famId = fname.replace(/_manifest\.json$/, "");
        const manifest = readJsonIfExists(path.join(resultsDir, fname));
        const derived = readJsonIfExists(path.join(resultsDir, `${famId}_derived_constraints.json`));
        const fmPath = fs.existsSync(path.join(fmDir, `${famId}.uvl`))
          ? path.join(fmDir, `${famId}.uvl`)
          : path.join(familiesDirOf(famId), famId, "family.uvl");
        const uvlText = fs.existsSync(fmPath)
          ? fs.readFileSync(fmPath, "utf-8")
          : "";
        // Whether each configuration has an editor bundle the workbench can open (served only, the
        // manifest file is unchanged; the compact view keeps using generation_status)
        const records = (manifest as { records?: Array<Record<string, unknown>> } | null)?.records ?? [];
        for (const r of records) {
          r.editor_available = fs.existsSync(
            path.join(GENERATED, famId, String(r.config_id), "product_descriptor.json")
          );
        }
        families.push({ family_id: famId, label: labels[famId], manifest, derived, uvl: uvlText });
      }
      // The family selector lists the eight constructed families of the paper's dataset (D6), the
      // running example first; other exported families stay reachable by URL only (?family=...)
      const rank = (id: string) => (DATASET_D6.indexOf(id) < 0 ? DATASET_D6.length : DATASET_D6.indexOf(id));
      families.sort((a, b) => rank(a.family_id) - rank(b.family_id) || a.family_id.localeCompare(b.family_id));
      const listed = families.map((f) => ({ ...f, listed: DATASET_D6.includes(f.family_id) }));
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ families: listed }));
      return;
    }

    // Source of a family's definitions by module and kind (the feature definitions dialog)
    const defsMatch = p.match(/^\/api\/family\/([A-Za-z0-9_-]+)\/definitions$/);
    if (req.method === "GET" && defsMatch) {
      const famId = defsMatch[1];
      const exDir = familiesDirOf(famId);
      if (!fs.existsSync(path.join(exDir, famId, "family.hlpl"))) {
        res.writeHead(404, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ ok: false, error: `No family.hlpl for family '${famId}'` }));
        return;
      }
      try {
        const defs = familyDefinitions(exDir, famId);
        const root = rootFeatureOf(exDir, famId);
        res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
        res.end(JSON.stringify({ ...defs, featureKinds: root ? featureKinds(defs, root) : {} }));
      } catch (err) {
        res.writeHead(500, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ ok: false, error: String(err) }));
      }
      return;
    }

    const cxMatch = p.match(/^\/api\/counterexamples\/([^/]+)\/([^/]+)(?:\/(xmi))?$/);
    if (cxMatch) {
      const familyId = decodeURIComponent(cxMatch[1]);
      const cfgId = decodeURIComponent(cxMatch[2]);
      const sub = cxMatch[3] ?? "";
      const pyExe = path.join(ANALYZER, ".venv", "Scripts", "python.exe");
      try {
        if (sub === "xmi") {
          const witnessId = url.searchParams.get("id") ?? "";
          const { stdout } = await execFileAsync(
            pyExe,
            ["-m", "analysis.workbench_witness_adapter", familyId, cfgId, "--xmi", witnessId],
            { cwd: ANALYZER, maxBuffer: 4 * 1024 * 1024 }
          );
          const safeName = `${familyId}_${cfgId}_${witnessId.split("/").pop() || "counterexample"}.xmi`;
          res.writeHead(200, {
            "Content-Type": "application/xml; charset=utf-8",
            "Content-Disposition": `attachment; filename="${safeName}"`,
          });
          res.end(stdout);
          return;
        }
        const { stdout } = await execFileAsync(
          pyExe,
          ["-m", "analysis.workbench_witness_adapter", familyId, cfgId],
          { cwd: ANALYZER, maxBuffer: 8 * 1024 * 1024 }
        );
        res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
        res.end(stdout);
      } catch (err) {
        res.writeHead(500, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ error: String(err) }));
      }
      return;
    }

    const prodMatch = p.match(/^\/api\/product\/([^/]+)\/([^/]+)(?:\/(.*))?$/);
    if (prodMatch) {
      const [, familyId, cfgId, sub = ""] = prodMatch;
      try {
        const sess = getOrCreateSession(familyId, cfgId);

        if (req.method === "GET" && sub === "") {
          res.writeHead(200, { "Content-Type": "application/json" });
          res.end(
            JSON.stringify({
              config: sess.config,
              abstractModel: sess.abstractModel,
              graphicalModel: sess.graphicalModel,
              textualModel: sess.textualModel,
              integrationModel: sess.integrationModel,
              analysisReport: sess.analysisReport,
              sprottyDescriptor: sess.sprottyDescriptor,
              objects: sess.objects,
              layout: sess.layout,
              lastDiagnostics: sess.lastDiagnostics,
              lastValidationErrors: sess.lastValidationErrors,
              lspLog: sess.lspLog,
            })
          );
          return;
        }

        if (req.method === "GET" && sub === "textual-projection") {
          const ownerId = url.searchParams.get("ownerId") || undefined;
          res.writeHead(200, { "Content-Type": "application/json" });
          res.end(JSON.stringify({ text: renderTextualProjection(sess, ownerId) }));
          return;
        }

        if (req.method === "POST" && sub === "reset") {
          resetSession(familyId, cfgId);
          res.writeHead(200, { "Content-Type": "application/json" });
          res.end(JSON.stringify({ ok: true }));
          return;
        }

        if (req.method === "POST" && sub === "graphical/create-node") {
          const body = await readJsonBody(req);
          const nodeDesc = (sess.sprottyDescriptor?.nodes ?? []).find((n) => n.id === body.nodeTypeId);
          if (!nodeDesc || !nodeDesc.capabilities?.create) {
            res.writeHead(403, { "Content-Type": "application/json" });
            res.end(JSON.stringify({ ok: false, error: `Capability 'create' disabled for ${body.nodeTypeId}` }));
            return;
          }
          const id = `${nodeDesc.domain_class.toLowerCase()}_${sess.nextSeq}`;
          const attrs: Record<string, unknown> = {};
          if (nodeDesc.label_attribute) attrs[nodeDesc.label_attribute] = body.name;
          if (body.extraAttrs && typeof body.extraAttrs === "object") {
            Object.assign(attrs, body.extraAttrs as Record<string, unknown>);
          }
          const candidate = [...sess.objects, { id, className: nodeDesc.domain_class, origin: "graphical" as const, attrs, refs: {} }];
          const valDesc = { ...sess.abstractModel, integration: sess.integrationModel ?? undefined };
          const valRes = validateEcoreStore(sess.ecoreStore, sess.textualModel, candidate, valDesc);
          if (!valRes.valid) {
            sess.lastValidationErrors = valRes.errors;
            res.writeHead(422, { "Content-Type": "application/json" });
            res.end(JSON.stringify({ ok: false, errors: valRes.errors }));
            return;
          }
          sess.nextSeq++;
          sess.lastValidationErrors = [];
          sess.ecoreStore.createObject(nodeDesc.domain_class, attrs, {}, { id, origin: "graphical", containmentFeature: nodeDesc.containment });
          sess.layout[id] = {
            x: typeof body.x === "number" ? body.x : 48 + ((sess.objects.length - 1) * 220),
            y: typeof body.y === "number" ? body.y : 72,
          };
          await rebuildSessionDocs(sess);
          res.writeHead(200, { "Content-Type": "application/json" });
          res.end(JSON.stringify({ ok: true, id, objects: sess.objects }));
          return;
        }

        if (req.method === "POST" && sub === "graphical/rename-node") {
          const body = await readJsonBody(req);
          const idx = sess.objects.findIndex((o) => o.id === body.id);
          if (idx < 0) {
            res.writeHead(404, { "Content-Type": "application/json" });
            res.end(JSON.stringify({ ok: false, error: "Object not found" }));
            return;
          }
          const obj = sess.objects[idx];
          const nodeDesc = (sess.sprottyDescriptor?.nodes ?? []).find((n) =>
            body.nodeTypeId ? n.id === body.nodeTypeId : n.domain_class === obj.className
          );
          if (!nodeDesc || !nodeDesc.capabilities?.edit_label) {
            res.writeHead(403, { "Content-Type": "application/json" });
            res.end(JSON.stringify({ ok: false, error: `Capability 'edit_label' disabled for ${obj.className}` }));
            return;
          }
          const updated: SemanticObject = {
            ...obj,
            attrs: { ...obj.attrs, ...(nodeDesc.label_attribute ? { [nodeDesc.label_attribute]: body.name } : {}) },
          };
          const candidate = sess.objects.map((o, i) => (i === idx ? updated : o));
          const valDesc = { ...sess.abstractModel, integration: sess.integrationModel ?? undefined };
          const valRes = validateEcoreStore(sess.ecoreStore, sess.textualModel, candidate, valDesc);
          if (!valRes.valid) {
            sess.lastValidationErrors = valRes.errors;
            res.writeHead(422, { "Content-Type": "application/json" });
            res.end(JSON.stringify({ ok: false, errors: valRes.errors }));
            return;
          }
          sess.lastValidationErrors = [];
          if (nodeDesc.label_attribute) {
            sess.ecoreStore.updateAttribute(String(body.id), nodeDesc.label_attribute, body.name);
          }
          await rebuildSessionDocs(sess);
          res.writeHead(200, { "Content-Type": "application/json" });
          res.end(JSON.stringify({ ok: true, objects: sess.objects }));
          return;
        }

        if (req.method === "POST" && (sub === "graphical/delete-node" || sub === "graphical/delete-edge")) {
          const body = await readJsonBody(req);
          const obj = sess.objects.find((o) => o.id === body.id);
          if (!obj) {
            res.writeHead(404, { "Content-Type": "application/json" });
            res.end(JSON.stringify({ ok: false, error: "Object not found" }));
            return;
          }
          const nodeDesc =
            (sess.sprottyDescriptor?.nodes ?? []).find((n) =>
              body.nodeTypeId ? n.id === body.nodeTypeId : n.domain_class === obj.className
            ) ?? (sess.sprottyDescriptor?.edges ?? []).find((e) => e.domain_class === obj.className);
          if (!nodeDesc || !nodeDesc.capabilities?.delete) {
            res.writeHead(403, { "Content-Type": "application/json" });
            res.end(JSON.stringify({ ok: false, error: `Capability 'delete' disabled for ${obj.className}` }));
            return;
          }
          const candidate = sess.objects.filter((o) => o.id !== body.id);
          const valDesc = { ...sess.abstractModel, integration: sess.integrationModel ?? undefined };
          const valRes = validateEcoreStore(sess.ecoreStore, sess.textualModel, candidate, valDesc);
          if (!valRes.valid) {
            sess.lastValidationErrors = valRes.errors;
            res.writeHead(422, { "Content-Type": "application/json" });
            res.end(JSON.stringify({ ok: false, errors: valRes.errors }));
            return;
          }
          sess.lastValidationErrors = [];
          sess.ecoreStore.deleteObject(String(body.id));
          await rebuildSessionDocs(sess);
          res.writeHead(200, { "Content-Type": "application/json" });
          res.end(JSON.stringify({ ok: true, objects: sess.objects }));
          return;
        }

        if (req.method === "POST" && sub === "graphical/create-edge") {
          const body = await readJsonBody(req);
          const edgeDesc = (sess.sprottyDescriptor?.edges ?? []).find((e) => e.id === body.edgeTypeId);
          if (!edgeDesc || !edgeDesc.capabilities?.create) {
            res.writeHead(403, { "Content-Type": "application/json" });
            res.end(JSON.stringify({ ok: false, error: `Capability 'create' disabled for ${body.edgeTypeId}` }));
            return;
          }
          const id = `${edgeDesc.domain_class.toLowerCase()}_${sess.nextSeq}`;
          const attrs: Record<string, unknown> = {};
          if (edgeDesc.label_attribute && body.label !== undefined) {
            attrs[edgeDesc.label_attribute] = body.label;
          }
          // Values read by the create tool: only the features of its INPUT initializations.
          if (body.inputs !== undefined) {
            const declared = new Set((edgeDesc.create_inputs ?? []).map((i) => i.feature));
            const inputs = (body.inputs && typeof body.inputs === "object" ? body.inputs : {}) as Record<string, unknown>;
            const undeclared = Object.keys(inputs).filter((f) => !declared.has(f));
            if (undeclared.length > 0) {
              res.writeHead(400, { "Content-Type": "application/json" });
              res.end(JSON.stringify({ ok: false, error: `Not an input of the create tool of ${edgeDesc.id}: ${undeclared.join(", ")}` }));
              return;
            }
            Object.assign(attrs, inputs);
          }
          const refs: Record<string, string> = {
            [edgeDesc.source_feature]: String(body.sourceId ?? ""),
            [edgeDesc.target_feature]: String(body.targetId ?? ""),
          };
          const candidate = [...sess.objects, { id, className: edgeDesc.domain_class, origin: "graphical" as const, attrs, refs }];
          const valDesc = { ...sess.abstractModel, integration: sess.integrationModel ?? undefined };
          const valRes = validateEcoreStore(sess.ecoreStore, sess.textualModel, candidate, valDesc);
          if (!valRes.valid) {
            sess.lastValidationErrors = valRes.errors;
            res.writeHead(422, { "Content-Type": "application/json" });
            res.end(JSON.stringify({ ok: false, errors: valRes.errors }));
            return;
          }
          sess.nextSeq++;
          sess.lastValidationErrors = [];
          sess.ecoreStore.createObject(edgeDesc.domain_class, attrs, refs, { id, origin: "graphical", containmentFeature: edgeDesc.containment });
          await rebuildSessionDocs(sess);
          res.writeHead(200, { "Content-Type": "application/json" });
          res.end(JSON.stringify({ ok: true, id, objects: sess.objects }));
          return;
        }

        if (req.method === "POST" && (sub === "graphical/connect-reference" || sub === "graphical/disconnect-reference")) {
          const body = await readJsonBody(req);
          const result = await applyReferenceTool(
            sess,
            sub === "graphical/connect-reference" ? "connect" : "disconnect",
            String(body.mappingId ?? ""),
            String(body.sourceId ?? ""),
            String(body.targetId ?? "")
          );
          res.writeHead(result.status, { "Content-Type": "application/json" });
          res.end(JSON.stringify(result.body));
          return;
        }
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        res.writeHead(404, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ ok: false, error: msg }));
        return;
      }
    }

    res.writeHead(404);
    res.end("Not found");
  });

  const wss = new WebSocketServer({ noServer: true });
  server.on("upgrade", (request, socket, head) => {
    const url = new URL(request.url || "/", "http://localhost");
    if (url.pathname === "/lsp") {
      const familyId = url.searchParams.get("family") || "";
      const cfgId = url.searchParams.get("cfg") || "";
      const docTypeId = url.searchParams.get("docType") || "doc_root";
      wss.handleUpgrade(request, socket, head, async (ws) => {
        try {
          const sess = getOrCreateSession(familyId, cfgId);
          const rpcSocket = toSocket(ws as unknown as Parameters<typeof toSocket>[0]);
          const reader = new WebSocketMessageReader(rpcSocket);
          const writer = new WebSocketMessageWriter(rpcSocket);
          const connection = createConnection(reader, writer);
          await attachLangiumSession(sess, docTypeId, connection);
          sess.lspLog.push({ event: "lsp_connected", detail: { docTypeId } });
          // A closed editor no longer receives rebuilds of the shared model
          ws.on("close", () => {
            if (sess.langiumServices.get(docTypeId)?.connection === connection) sess.langiumServices.delete(docTypeId);
            sess.lspLog.push({ event: "lsp_disconnected", detail: { docTypeId } });
          });
        } catch (err) {
          console.error("LSP attach error:", err);
          ws.close();
        }
      });
    } else {
      socket.destroy();
    }
  });

  await new Promise<void>((resolve) => server.listen(port, "127.0.0.1", () => resolve()));
  const addr = server.address();
  const actualPort = typeof addr === "object" && addr ? addr.port : port;
  return { server, wss, port: actualPort };
}

if (import.meta.main) {
  const { port } = await startWorkbenchServer(4400);
  console.log(`Hybrid LPL Workbench running at http://127.0.0.1:${port}`);
}
