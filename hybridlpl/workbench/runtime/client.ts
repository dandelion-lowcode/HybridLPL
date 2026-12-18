import "reflect-metadata";
import ELK, { type ElkNode, type ElkExtendedEdge } from "elkjs/lib/elk.bundled.js";
import * as monaco from "monaco-editor";
import { Container, decorate, injectable } from "inversify";
import {
  AbstractUIExtension,
  LocalModelSource,
  TYPES,
  configureModelElement,
  loadDefaultModules,
  overrideViewerOptions,
  SGraphImpl,
  SNodeImpl,
  SEdgeImpl,
  SLabelImpl,
  SGraphView,
  RectangularNodeView,
  PolylineEdgeView,
  SLabelView,
  svg,
  type RenderingContext,
} from "sprotty";
import type { VNode } from "snabbdom";
import { conformsTo } from "./conformance.js";
import {
  renderEngineering,
  renderEngineeringError,
  renderEngineeringLoading,
  type CounterexampleState,
  type EngineeringModel,
} from "./react/engineering.tsx";
import {
  mountPaneState,
  renderPaneTabs,
  renderPalette,
  renderProduct,
  renderProductError,
  renderProductLoading,
  setInspector,
  type InspectorModel,
  type PaneTabsModel,
  type ToolbarModel,
} from "./react/product.tsx";
import { askText, editInline } from "./react/overlays.tsx";
import { loadFamilyDefinitions, openFeatureDefinitions } from "./react/featureDefinitions.tsx";
import { buildGraphChildren, type GraphChild } from "./graph_model.js";
import { isManyUpper, refTargets } from "./refs.js";
import type { SprottyRefEdgeDesc } from "./types.js";

interface CounterexampleAttr {
  name: string;
  value: unknown;
  isNamingAttr: boolean;
  isViolatingValue: boolean;
}

interface CounterexampleRef {
  name: string;
  targetOid: number;
  targetLabel: string;
  isContainment: boolean;
  isViolatingRef: boolean;
}

interface CounterexampleObject {
  oid: number;
  label: string;
  className: string;
  isTopLevel: boolean;
  parentOid: number | null;
  containmentRole: string | null;
  containmentPath: string;
  isContext: boolean;
  isTarget: boolean;
  attributes: CounterexampleAttr[];
  references: CounterexampleRef[];
}

interface CounterexampleItem {
  id: string;
  violation_kind: string;
  violation_label: string;
  violated_intention: string;
  reference_site: string;
  reference: string;
  binding: string;
  product_digest: string;
  xmi_filename: string;
  naming_attr: string | null;
  naming_value: unknown;
  accepted_terminal: string | null;
  admissible_domain: string | null;
  target_class: string | null;
  explanation: string;
  objects: CounterexampleObject[];
  context_oid: number;
  target_oid: number;
  validation: {
    valid: boolean;
    admissibility_result: boolean;
    addressability_violated: boolean;
    within_size_bound: boolean;
    object_count: number;
    containment_role_count: number;
    theoretical_size_bound: number | null;
    exact_fragment: boolean;
  };
}

interface CounterexampleResponse {
  family: string;
  configuration_id: string;
  product_digest: string;
  outcome: string;
  exact_fragment: boolean | null;
  generation_mode: string;
  status: string;
  message?: string;
  counterexamples: CounterexampleItem[];
}

const counterexampleLayout = new ELK();

/** Placed object box of the counterexample diagram; `muted` objects take no part in the violation. */
interface CxBox { obj: CounterexampleObject; x: number; y: number; w: number; h: number; muted: boolean }
/** Drawn reference: polyline points and the label position (`above` or `below` the line, or free). */
interface CxLink { ref: CounterexampleRef; points: { x: number; y: number }[]; label: { x: number; y: number } }

const CX_ROW_H = 18;      // height of one attribute row
const CX_HEAD_H = 24;     // height of the name compartment
const CX_PAD = 8;

/**
 * The violation on one row: the reference context on the left, the single object it references on
 * the right, both of the same height, with one horizontal arrow per reference (at most two: the first
 * labeled above, the second below). Every other object is muted on a second row, left-aligned under
 * the context. Returns null for any other shape (containment, several referenced objects, references
 * from other objects, more than two references), which ELK then lays out.
 */
function storyLayout(
  cx: CounterexampleItem, width: (o: CounterexampleObject) => number, labelWidth: (t: string) => number
): { boxes: CxBox[]; links: CxLink[]; width: number; height: number } | null {
  const ctx = cx.objects.find((o) => o.oid === cx.context_oid);
  if (!ctx) return null;
  const refs = ctx.references;
  if (refs.length === 0 || refs.length > 2 || refs.some((r) => r.isContainment)) return null;
  const targetOids = new Set(refs.map((r) => r.targetOid));
  if (targetOids.size !== 1) return null;
  const tgt = cx.objects.find((o) => o.oid === refs[0].targetOid);
  if (!tgt || tgt.oid === ctx.oid) return null;
  const rest = cx.objects.filter((o) => o.oid !== ctx.oid && o.oid !== tgt.oid);
  if (rest.some((o) => o.references.length > 0 || o.isTarget || o.isContext)) return null;
  const h = CX_HEAD_H + Math.max(ctx.attributes.length, tgt.attributes.length, 1) * CX_ROW_H + 4;
  const gap = Math.max(64, ...refs.map((r) => labelWidth(r.name) + 24));
  const labelBand = 16;  // room above the row for the first label
  const ctxBox: CxBox = { obj: ctx, x: CX_PAD, y: CX_PAD + labelBand, w: width(ctx), h, muted: false };
  const tgtBox: CxBox = { obj: tgt, x: ctxBox.x + ctxBox.w + gap, y: ctxBox.y, w: width(tgt), h, muted: false };
  const mid = ctxBox.y + h / 2;
  const ys = refs.length === 1 ? [mid] : [mid - 9, mid + 9];
  const links: CxLink[] = refs.map((ref, i) => ({
    ref,
    points: [{ x: ctxBox.x + ctxBox.w, y: ys[i] }, { x: tgtBox.x, y: ys[i] }],
    label: { x: (ctxBox.x + ctxBox.w + tgtBox.x) / 2, y: i === 0 ? ys[i] - 5 : ys[i] + 14 },
  }));
  const boxes = [ctxBox, tgtBox];
  let x = CX_PAD;
  const y2 = ctxBox.y + h + (refs.length === 2 ? 22 : 12);
  for (const o of rest) {
    const bh = CX_HEAD_H + o.attributes.length * CX_ROW_H + (o.attributes.length ? 4 : 0);
    boxes.push({ obj: o, x, y: y2, w: width(o), h: bh, muted: true });
    x += width(o) + 12;
  }
  const right = Math.max(...boxes.map((b) => b.x + b.w)) + CX_PAD;
  const bottom = Math.max(...boxes.map((b) => b.y + b.h)) + CX_PAD;
  return { boxes, links, width: right, height: bottom };
}

/** Counterexample diagram colors: black drawing, red only for the violation. */
const CX_INK = "#000000";
const CX_RED = "#991b1b";

async function renderCounterexampleObjectDiagramSvg(cx: CounterexampleItem): Promise<string> {
  if (!cx.objects.length) return "";
  await document.fonts.ready;
  const context = document.createElement("canvas").getContext("2d")!;
  const family = getComputedStyle(document.body).fontFamily;
  const measure = (text: string, weight = 400, size = 12) => {
    context.font = `${weight} ${size}px ${family}`;
    return Math.ceil(context.measureText(text).width);
  };
  const attrText = (a: CounterexampleAttr) => `${a.name} = ${JSON.stringify(a.value) ?? 'null'}`;
  const boxWidth = (obj: CounterexampleObject) => Math.max(84, measure(`${obj.label} : ${obj.className}`) + 16,
    ...obj.attributes.map((a) => measure(attrText(a), a.isViolatingValue ? 600 : 400) + 16));

  let laid = storyLayout(cx, boxWidth, (t) => measure(t));
  const engine = laid ? 'story' : 'elkjs';
  if (!laid) {
    // ELK owns node positions, orthogonal routes, and edge-label placement.
    const objects = new Map(cx.objects.map((obj) => [String(obj.oid), obj]));
    const references = new Map<string, CounterexampleRef>();
    const edges: ElkExtendedEdge[] = [];
    for (const obj of cx.objects) {
      obj.references.forEach((ref, i) => {
        if (!objects.has(String(ref.targetOid))) return;
        const id = `${obj.oid}:${i}`;
        references.set(id, ref);
        edges.push({ id, sources: [String(obj.oid)], targets: [String(ref.targetOid)],
          labels: [{ text: ref.name, width: measure(ref.name) + 4, height: 16 }],
        });
      });
    }
    const graph: ElkNode = {
      id: 'counterexample',
      layoutOptions: {
        'elk.algorithm': 'layered', 'elk.direction': 'DOWN', 'elk.edgeRouting': 'ORTHOGONAL',
        'elk.padding': '[top=8,left=8,bottom=8,right=8]',
        'elk.spacing.nodeNode': '20', 'elk.spacing.edgeNode': '6', 'elk.spacing.edgeEdge': '8',
        'elk.layered.spacing.nodeNodeBetweenLayers': '8',
        'elk.layered.spacing.edgeEdgeBetweenLayers': '8',
        'elk.layered.spacing.edgeNodeBetweenLayers': '6',
        'elk.layered.mergeEdges': 'false', 'elk.edgeLabels.placement': 'CENTER',
        'elk.layered.considerModelOrder.strategy': 'NODES_AND_EDGES',
        'elk.separateConnectedComponents': 'true', 'elk.aspectRatio': '4', 'elk.spacing.componentComponent': '14',
      },
      children: cx.objects.map((obj) => ({
        id: String(obj.oid), width: boxWidth(obj), height: CX_HEAD_H + obj.attributes.length * CX_ROW_H,
      })), edges,
    };
    const out = await counterexampleLayout.layout(graph);
    const involved = (o: CounterexampleObject) =>
      o.isContext || o.isTarget || o.references.length > 0 || cx.objects.some((p) => p.references.some((r) => r.targetOid === o.oid));
    laid = {
      boxes: (out.children ?? []).map((n) => {
        const obj = objects.get(n.id)!;
        return { obj, x: n.x ?? 0, y: n.y ?? 0, w: n.width!, h: n.height!, muted: !involved(obj) };
      }),
      links: (out.edges ?? []).flatMap((edge) => {
        const ref = references.get(edge.id)!;
        const label = edge.labels?.[0];
        return (edge.sections ?? []).map((section, k) => ({
          ref,
          points: [section.startPoint, ...(section.bendPoints ?? []), section.endPoint],
          label: k === 0 && label ? { x: (label.x ?? 0) + (label.width ?? 0) / 2, y: (label.y ?? 0) + 12 } : { x: NaN, y: NaN },
        }));
      }),
      width: out.width ?? 0,
      height: out.height ?? 0,
    };
  }
  const links = laid.links.map(({ ref, points, label }) => {
    const d = points.map((point, i) => `${i ? 'L' : 'M'} ${point.x} ${point.y}`).join(' ');
    const path = `<path data-cx-reference="${escapeHtml(ref.name)}" data-cx-containment="${ref.isContainment}" d="${d}" fill="none" stroke="${ref.isViolatingRef ? CX_RED : CX_INK}" stroke-width="1.2" ${ref.isContainment ? 'marker-start="url(#cx-containment-diamond)"' : `marker-end="url(#cx-reference-arrow${ref.isViolatingRef ? '-violating' : ''})"`}/>`;
    const text = Number.isNaN(label.x) ? '' : `<text x="${label.x}" y="${label.y}" text-anchor="middle" font-size="11" fill="${CX_INK}" stroke="#ffffff" stroke-width="4" paint-order="stroke">${escapeHtml(ref.name)}</text>`;
    return path + text;
  }).join('');
  const boxes = laid.boxes.map(({ obj, x, y, w, h, muted }) => {
    const rows = obj.attributes.map((attr, i) => {
      const ry = y + CX_HEAD_H + i * CX_ROW_H;
      // red marks the violation only: the row holding the violating value (and the violating reference)
      const bg = attr.isViolatingValue ? `<rect x="${x + 0.75}" y="${ry + 1}" width="${w - 1.5}" height="${CX_ROW_H}" fill="#fee2e2"/>` : '';
      return `${bg}<text x="${x + 8}" y="${ry + 14}" font-size="12" font-weight="${attr.isViolatingValue ? 600 : 400}" fill="${attr.isViolatingValue ? CX_RED : CX_INK}">${escapeHtml(attrText(attr))}</text>`;
    }).join('');
    return `<g data-cx-oid="${obj.oid}"${muted ? ' data-cx-muted="true"' : ''}>
      <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="3" fill="white" stroke="${CX_INK}" stroke-width="${muted ? 1 : 1.3}"${muted ? ' stroke-dasharray="3 2.5"' : ''}/>
      <text x="${x + w / 2}" y="${y + 16}" text-anchor="middle" font-size="12" font-weight="400" text-decoration="underline" fill="${CX_INK}">${escapeHtml(`${obj.label} : ${obj.className}`)}</text>
      ${obj.attributes.length ? `<path d="M ${x} ${y + CX_HEAD_H - 2} H ${x + w}" stroke="${CX_INK}"/>` : ''}
      ${rows}
    </g>`;
  }).join('');
  return `<svg class="cx-svg" data-layout-engine="${engine}" width="${laid.width}" height="${laid.height}" viewBox="0 0 ${laid.width} ${laid.height}" role="img" aria-label="Counterexample object graph with valid semantic references"><defs>
    <marker id="cx-reference-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M 0 1 L 8 4 L 0 7 z" fill="${CX_INK}"/></marker>
    <marker id="cx-reference-arrow-violating" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M 0 1 L 8 4 L 0 7 z" fill="${CX_RED}"/></marker>
    <marker id="cx-containment-diamond" viewBox="0 0 12 10" refX="0" refY="5" markerWidth="9" markerHeight="8" orient="auto"><path d="M 0 5 L 6 1 L 12 5 L 6 9 z" fill="${CX_INK}"/></marker>
    </defs>${links}${boxes}</svg>`;
}

type SModelRoot = Parameters<LocalModelSource["setModel"]>[0];

interface FamilyManifestRecord {
  config_id: string;
  config: Record<string, boolean>;
  active_modules: string[];
  outcome: string;
  reasons: string[];
  generation_status: string;
  /** Served by /api/families: an editor bundle exists under the analyzer's generated-products */
  editor_available?: boolean;
  structural_issues?: string[];
  coverage_issues?: string[];
  initialization_issues?: string[];
  addressability_issues?: string[];
  undetermined_issues?: string[];
  unsupported_issues?: string[];
}

interface FeatureKind {
  kind: string;
  modules: { module: string; condition: string }[];
}

interface DerivedConstraint {
  uvl_constraint: string;
  excluded_cube?: string;
  kind?: string;
}

interface FamilyBundle {
  family_id: string;
  /** Display name of the family (from family_labels.json), if any. */
  label?: string;
  /** Served by /api/families: listed in the family selector (the paper's D6 families) */
  listed?: boolean;
  manifest: {
    family_id: string;
    flamapy_count: number;
    compatible_count: number;
    incompatible_count?: number;
    coverage_fail_count?: number;
    addressability_only_fail_count?: number;
    no_product_count?: number;
    unsupported_count?: number;
    undetermined_count?: number;
    records: FamilyManifestRecord[];
    feature_kinds?: Record<string, FeatureKind[]>;
  };
  derived?: {
    derived_constraints?: DerivedConstraint[];
    active_obligations_count?: number;
  };
  uvl: string;
}

interface SemanticObject {
  id: string;
  className: string;
  origin?: string;
  ownerId?: string;
  attrs: Record<string, unknown>;
  /** One target id per single-valued reference, a list of ids per multi-valued one (see refs.ts). */
  refs: Record<string, string | string[] | undefined>;
}

interface SprottyNodeDesc {
  id: string;
  domain_class: string;
  label_attribute?: string;
  capabilities: { display?: boolean; create?: boolean; edit_label?: boolean; delete?: boolean };
}

interface SprottyEdgeDesc {
  id: string;
  domain_class: string;
  source_feature: string;
  target_feature: string;
  /** INPUT initializations of the create tool: the values it asks for after the two clicks. */
  create_inputs?: { feature: string; input_domain: string | null }[];
  capabilities: { display?: boolean; create?: boolean; delete?: boolean };
}

interface DocumentTypeDesc {
  id: string;
  entry_rule?: string;
  entry_production?: string;
  is_session_document?: boolean;
  owner_class?: string;
  owner_type?: string;
  semantic_type?: string;
}

interface TextualElementDesc {
  kind?: string;
  value?: string;
  target_class?: string;
}

interface TextualRuleDesc {
  name?: string;
  constructs_class?: string;
  elements?: TextualElementDesc[];
}

interface LspDiagnostic {
  severity?: number;
  message: string;
  range?: { start?: { line?: number; character?: number }; end?: { line?: number; character?: number } };
}

type SModelChild = GraphChild;

interface EditorApi {
  setText: (txt: string) => void;
  getText: () => string;
  getMarkers: () => monaco.editor.IMarker[];
  switchOwner: (newOwnerId: string) => Promise<void>;
}

interface ProductState {
  objects: SemanticObject[];
  layout: Record<string, { x: number; y: number }>;
  lastValidationErrors?: string[];
  sprottyDescriptor?: { nodes: SprottyNodeDesc[]; edges: SprottyEdgeDesc[]; reference_edges?: SprottyRefEdgeDesc[] };
}

interface WorkbenchApi extends Partial<EditorApi> {
  editors?: Record<string, EditorApi>;
  refreshStore: () => Promise<ProductState>;
}

declare global {
  interface Window {
    __workbench?: WorkbenchApi;
  }
}

interface UvlNode {
  name: string;
  relation: "root" | "mandatory" | "optional" | "alternative" | "or";
  children: UvlNode[];
  parent?: UvlNode;
}

const appEl = document.getElementById("app")!;

/** Compact mode (`?compact=1`) feeds the paper's figure captures: it keeps the original fixed-width
 * layout and vanilla rendering. The interactive mode renders React views in the Astryx design system
 * (runtime/react/engineering.tsx, runtime/react/product.tsx) instead. */
function setShell(_compact: boolean, _layoutId: string, html: string): void {
  appEl.innerHTML = html;
}
const ribbonEl = document.getElementById("ribbon")!;
const hdrTitle = document.getElementById("hdr-title")!;
const hdrRight = document.getElementById("hdr-right")!;

/** Features with subfeatures in the family's feature model (no domain knowledge in this file). */
/** The error text of a failed API response: its JSON `error` (or `errors`), else its body, else the status. */
async function responseError(r: Response): Promise<string> {
  const body = await r.text().catch(() => "");
  try {
    const j = JSON.parse(body) as { error?: string; errors?: string[] };
    if (j.error) return `HTTP ${r.status}: ${j.error}`;
    if (j.errors?.length) return `HTTP ${r.status}: ${j.errors.join("; ")}`;
  } catch {
    /* not JSON */
  }
  return body.trim() ? `HTTP ${r.status}: ${body.trim().slice(0, 400)}` : `HTTP ${r.status} ${r.statusText}`.trim();
}

function featuresWithChildren(uvlText: string): Set<string> {
  const root = parseUvlTree(uvlText);
  const out = new Set<string>();
  const walk = (n: UvlNode): void => {
    if (n.children.length) out.add(n.name);
    n.children.forEach(walk);
  };
  if (root) walk(root);
  return out;
}

/** The selected features with no selected subfeature: the product's concrete features. */
function concreteSelection(uvlText: string, cfg: Record<string, boolean>): string[] {
  const root = parseUvlTree(uvlText);
  if (!root) return Object.entries(cfg).filter(([, v]) => v).map(([k]) => k);
  const pick = (n: UvlNode): string[] =>
    cfg[n.name] && !n.children.some((c) => cfg[c.name]) ? [n.name] : n.children.flatMap(pick);
  return pick(root);
}

/** The other members of a feature's alternative group, from the feature model. */
function alternativeSiblings(uvlText: string, name: string): string[] {
  const root = parseUvlTree(uvlText);
  const find = (n: UvlNode): UvlNode | undefined =>
    n.children.find((c) => c.name === name) ? n : n.children.map(find).find(Boolean);
  const parent = root ? find(root) : undefined;
  const self = parent?.children.find((c) => c.name === name);
  if (!parent || self?.relation !== "alternative") return [];
  return parent.children.filter((c) => c !== self && c.relation === "alternative").map((c) => c.name);
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function cleanDiagnostic(msg: string): string {
  return msg.replace(/^(site '[^']+'): \1\s+/i, "$1 ");
}

function renderConstraintInlineMath(uvl: string): string {
  const op = (sym: string) => `<span class="constraint-op">${sym}</span>`;
  const feat = (name: string) => `<span class="constraint-feat">${escapeHtml(name)}</span>`;

  const parts = uvl.split("|").map((s) => s.trim()).filter(Boolean);
  const neg = parts.filter((p) => p.startsWith("!")).map((p) => p.slice(1).trim());
  const pos = parts.filter((p) => !p.startsWith("!"));

  if (neg.length > 0 && pos.length > 0) {
    const lhs =
      neg.length === 1
        ? feat(neg[0])
        : `${op("(")}${neg.map(feat).join(op("∧"))}${op(")")}`;
    const rhs =
      pos.length === 1
        ? feat(pos[0])
        : `${op("(")}${pos.map(feat).join(op("∨"))}${op(")")}`;
    return `${lhs}${op("⇒")}${rhs}`;
  }
  return parts
    .map((p) => (p.startsWith("!") ? `${op("¬")}${feat(p.slice(1).trim())}` : feat(p)))
    .join(op("∨"));
}

function formatConstraintHuman(uvl: string): string {
  const parts = uvl.split("|").map((s) => s.trim()).filter(Boolean);
  const neg = parts.filter((p) => p.startsWith("!")).map((p) => p.slice(1).trim());
  const pos = parts.filter((p) => !p.startsWith("!"));
  if (neg.length > 0 && pos.length > 0) {
    const lhs = neg.length === 1 ? neg[0] : `(${neg.join(" ∧ ")})`;
    const rhs = pos.length === 1 ? pos[0] : `(${pos.join(" ∨ ")})`;
    return `${lhs} ⇒ ${rhs}`;
  }
  return parts.map((p) => (p.startsWith("!") ? `¬${p.slice(1).trim()}` : p)).join(" ∨ ");
}

function constraintViolated(uvl: string, cfg: Record<string, boolean>): boolean {
  const parts = uvl.split("|").map((s) => s.trim()).filter(Boolean);
  for (const p of parts) {
    const isNeg = p.startsWith("!");
    const fname = isNeg ? p.slice(1).trim() : p;
    const val = Boolean(cfg[fname]);
    if (isNeg ? !val : val) return false;
  }
  return true;
}

/** Kinds of language definitions (colors and Material Symbols icons of the paper's figures). */
const DEFINITION_KINDS: Record<string, { color: string; title: string; path: string }> = {
  abstract_syntax: { color: "#4d5b6c", title: "Abstract syntax", path: "M15,21V18H11V8H9v3H2V3H9V6h6V3h7v8H15V8H13v8h2V13h7v8H15ZM4,5V9V5ZM17,15v4V15ZM17,5V9V5Zm0,4h3V5H17V9Zm0,10h3V15H17v4ZM4,9H7V5H4V9Z" },
  graphical_syntax: { color: "#235a84", title: "Graphical syntax", path: "M6,21q-1.13,0-2.22-0.55T2,19q0.65,0 1.33-0.51T4,17q0-1.25 0.88-2.13T7,14t2.13,0.88T10,17q0,1.65-1.17,2.82T6,21Zm0-2q0.83,0 1.41-0.59T8,17q0-0.43-0.29-0.71T7,16q-0.42,0-0.71,0.29T6,17q0,0.57-0.14,1.05q-0.14,0.47-0.36,0.9Q5.63,19 5.75,19T6,19Zm5.75-4L9,12.25L18.65,2.6L21.4,5.35L11.75,15ZM7,17Z" },
  textual_syntax: { color: "#177166", title: "Textual syntax", path: "M3,18V16H15v2H3Zm0-5V11H21v2H3ZM3,8V6H21V8H3Z" },
  integration: { color: "#916120", title: "Syntax bindings", path: "M19.28,9.17L15.75,5.65l-2.13,2.1L11.5,5.65L14.33,2.8Q14.63,2.5 15,2.36t0.75-0.14q0.4,0 0.76,0.14Q16.88,2.5 17.15,2.8l2.13,2.13q0.45,0.42 0.66,0.99t0.21,1.14T19.94,8.17q-0.21,0.55-0.66,1ZM5.5,13.77q-0.45-0.45-0.45-1.06T5.5,11.65L7.95,9.17l2.13,2.13L7.6,13.77q-0.42,0.45-1.04,0.45T5.5,13.77ZM4.43,21.2Q4.15,20.9 4,20.54T3.85,19.77q0-0.4 0.14-0.76t0.44-0.66L11.5,11.3L8.33,8.1Q7.88,7.68 7.88,7.06T8.33,6Q8.75,5.55 9.38,5.55T10.45,6l3.17,3.17l1.43-1.42l2.8,2.85q0.3,0.3 0.3,0.7T17.85,12t-0.7,0.3T16.45,12l-9.2,9.2q-0.3,0.3-0.66,0.44T5.85,21.78T5.1,21.63T4.43,21.2Z" },
  design_intention: { color: "#8e3e46", title: "Design intentions", path: "M12,22q-2.07,0-3.9-0.79q-1.82-0.79-3.17-2.14Q3.58,17.73 2.79,15.9T2,12Q2,9.92 2.79,8.1Q3.58,6.27 4.93,4.93Q6.28,3.57 8.1,2.79Q9.93,2 12,2q1.45,0 2.79,0.39T17.28,3.5L15.8,4.95Q14.95,4.5 14,4.25T12,4Q8.65,4 6.33,6.32T4,12t2.33,5.68T12,20t5.68-2.32T20,12q0-0.63-0.1-1.23T19.63,9.6L21.2,8.05q0.4,0.93 0.6,1.91T22,12q0,2.07-0.79,3.9t-2.14,3.17q-1.35,1.35-3.17,2.14T12,22Zm0-4q-2.5,0-4.25-1.75T6,12T7.75,7.75T12,6q0.63,0 1.2,0.11q0.57,0.11 1.1,0.34l-1.6,1.6Q12.53,8 12.36,8T12,8Q10.35,8 9.18,9.17T8,12t1.18,2.82T12,16q0.8,0 1.54-0.31t1.31-0.89q0.27-0.27 0.49-0.59t0.36-0.66l2.25-2.28q0.18,1.38-0.27,2.69q-0.45,1.31-1.43,2.29q-0.8,0.8-1.9,1.27T12,18Zm0-3.6l-3-3L10.4,10L12,11.6L20.6,3L22,4.4l-10,10Z" },
  refinement: { color: "#606828", title: "Refinement", path: "M11,21v-6h2v2h8v2H13v2h-2Zm-8-2v-2h6v2H3Zm4-4v-2H3v-2h4v-2h2v6h-2Zm4-2v-2h10v2H11Zm4-4v-6h2v2h4v2H17v2h-2Zm-12-2v-2h10v2H3Z" },
};

/** The false literals of the violated derived constraints (a clause is violated exactly when all its
 * literals are false): selected features it negates are involved, unselected features it names
 * positively are the ones to enable. */
function clauseMarks(constraints: DerivedConstraint[], cfg: Record<string, boolean>): { involved: Set<string>; toEnable: Set<string> } {
  const involved = new Set<string>();
  const toEnable = new Set<string>();
  for (const c of constraints) {
    if (!constraintViolated(c.uvl_constraint, cfg)) continue;
    for (const part of c.uvl_constraint.split("|").map((t) => t.trim())) {
      if (part.startsWith("!")) {
        if (cfg[part.slice(1).trim()]) involved.add(part.slice(1).trim());
      } else if (!cfg[part]) toEnable.add(part);
    }
  }
  return { involved, toEnable };
}
/** A requires edge: a violated derived constraint that is an implication. */
interface RequiresArrow {
  from: string;
  to: string;
  formula: string;
}

/** Requires edges of the violated derived constraints with exactly one positive literal (implications
 * "A and B require C"): one edge from every negated feature that is not an ancestor of the positive
 * one, since a child already requires its parent. Other violated clauses (disjunctions) get no edge:
 * their features are already marked to enable. */
function requiresArrows(constraints: DerivedConstraint[], cfg: Record<string, boolean>, root: UvlNode): RequiresArrow[] {
  const parent = new Map<string, string>();
  const walk = (n: UvlNode): void => n.children.forEach((c) => (parent.set(c.name, n.name), walk(c)));
  walk(root);
  const isAncestor = (a: string, b: string): boolean => {
    for (let p = parent.get(b); p; p = parent.get(p)) if (p === a) return true;
    return false;
  };
  const arrows: RequiresArrow[] = [];
  for (const c of constraints) {
    if (!constraintViolated(c.uvl_constraint, cfg)) continue;
    const parts = c.uvl_constraint.split("|").map((t) => t.trim());
    const pos = parts.filter((t) => !t.startsWith("!"));
    const neg = parts.filter((t) => t.startsWith("!")).map((t) => t.slice(1).trim());
    if (pos.length !== 1 || neg.length === 0) continue;
    const formula = `${neg.length > 1 ? "(" : ""}${neg.join(" ∧ ")}${neg.length > 1 ? ")" : ""} ⇒ ${pos[0]}`;
    for (const a of neg) if (!isAncestor(a, pos[0])) arrows.push({ from: a, to: pos[0], formula });
  }
  return arrows;
}

let activeInvolved = new Set<string>();
let activeToEnable = new Set<string>();
let activeFeatureKinds: Record<string, FeatureKind[]> = {};

/** Display form of a core diagnostic: Python list literals printed as plain lists. */
function formatDiagnostic(msg: string): string {
  return cleanDiagnostic(msg).replace(/\[((?:'[^']*'(?:,\s*)?)+)\]/g, (_m, items: string) =>
    items.split(/,\s*/).map((t) => t.replace(/^'|'$/g, "")).join(", ")
  );
}

/** The download icon of the workbench's download buttons (augmented UVL, counterexample). */
const DOWNLOAD_ICON = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>`;

/** Short display form of a core diagnostic (the core's text is kept in the manifest and the tooltips):
 *  the two message shapes of the analysis that name a constructor or a reference site are rephrased,
 *  occurrence numbers of sites and quotes around single names are dropped. */
function displayDiagnostic(msg: string): string {
  const text = formatDiagnostic(msg);
  const ctor = /^Enabled constructor '([^']+)' for '([^']+)' omits required features (.+)$/.exec(text);
  if (ctor) return `${ctor[1]} does not set ${ctor[3].split(/,\s*/).map((f) => `${ctor[2]}.${f}`).join(", ")}`;
  const site = /^site '([^']+)'\s+accepts '([^']+)' but '([^']+)' admits '([^']+)'$/.exec(text);
  if (site) return `${site[1].replace(/#\d+$/, "")} accepts ${site[2]}, ${site[3]} admits ${site[4]}`;
  return text.replace(/'([^'\s]+)'/g, (_m, name: string) => name.replace(/#\d+$/, ""));
}

interface Problem { category?: string; raw: string; text: string }

/** The core's diagnostics of a configuration, each with the core's category. */
function categorizedProblems(r: FamilyManifestRecord): Problem[] {
  const groups: Array<[string, string[] | undefined]> = [
    ["Composition", r.structural_issues], ["Coverage", r.coverage_issues],
    ["Initialization", r.initialization_issues], ["Addressability", r.addressability_issues],
    ["Undetermined", r.undetermined_issues], ["Unsupported", r.unsupported_issues],
  ];
  if (r.initialization_issues === undefined) return r.reasons.map((m) => ({ raw: m, text: displayDiagnostic(m) }));  // manifest without categories
  return groups.flatMap(([category, msgs]) => (msgs ?? []).map((m) => ({ category, raw: m, text: displayDiagnostic(m) })));
}

function flattenTree(n: UvlNode): string[] {
  return [n.name, ...n.children.flatMap(flattenTree)];
}

/** Lightweight UVL tree parser for Flamapy-style feature configurator and graph. */
function parseUvlTree(uvlText: string): UvlNode | null {
  const lines = uvlText.split(/\r?\n/);
  const stack: Array<{ indent: number; node?: UvlNode; rel?: UvlNode["relation"] }> = [];
  let root: UvlNode | null = null;
  let inFeatures = false;

  for (const rawLine of lines) {
    const noCmt = rawLine.replace(/\/\/.*$/, "");
    if (!noCmt.trim()) continue;
    const trimmed = noCmt.trim();
    if (trimmed === "features") {
      inFeatures = true;
      continue;
    }
    if (trimmed === "constraints") {
      break;
    }
    if (!inFeatures) continue;
    const indent = noCmt.search(/\S/);
    while (stack.length > 0 && stack[stack.length - 1].indent >= indent) {
      stack.pop();
    }
    if (trimmed === "mandatory" || trimmed === "optional" || trimmed === "alternative" || trimmed === "or") {
      stack.push({ indent, rel: trimmed });
      continue;
    }
    const name = trimmed.replace(/\s*\{.*\}\s*$/, "").trim();
    let rel: UvlNode["relation"] = root ? "optional" : "root";
    let parent: UvlNode | undefined;
    for (let i = stack.length - 1; i >= 0; i--) {
      if (stack[i].rel && rel === "optional") {
        rel = stack[i].rel!;
      }
      if (stack[i].node) {
        parent = stack[i].node;
        break;
      }
    }
    const node: UvlNode = { name, relation: rel, children: [], parent };
    if (!root) {
      root = node;
    } else if (parent) {
      parent.children.push(node);
    }
    stack.push({ indent, node });
  }
  return root;
}

/** The family's UVL with the derived constraints appended to its constraints section (created if absent). */
function augmentedUvl(uvlText: string, constraints: DerivedConstraint[]): string {
  const lines = uvlText.trimEnd().split(/\r?\n/);
  if (constraints.length) {
    const hasSection = lines.some((l) => l.trim() === "constraints");
    lines.push("", ...(hasSection ? [] : ["constraints"]), "    // Derived compatibility constraints (Z3 symbolic analysis)");
    for (const c of constraints) lines.push(`    ${c.uvl_constraint}`);
  }
  return lines.join("\n") + "\n";
}

function highlightUvl(uvlText: string, constraints: DerivedConstraint[]): string {
  const lines = augmentedUvl(uvlText, constraints).trimEnd().split("\n");
  return lines
    .map((line) => {
      const esc = escapeHtml(line);
      if (esc.trim().startsWith("//")) return `<span class="uvl-cmt">${esc}</span>`;
      return esc.replace(
        /\b(namespace|features|mandatory|optional|alternative|or|constraints)\b/g,
        '<span class="uvl-kw">$1</span>'
      );
    })
    .join("\n");
}

/** Render a crisp Flamapy-inspired SVG Feature Model Diagram with mandatory/optional/group arcs. */
function renderFeatureGraphSvg(
  root: UvlNode,
  cfg: Record<string, boolean>,
  isCompatible: boolean,
  constraints: DerivedConstraint[]
): string {
  interface Placed {
    node: UvlNode;
    x: number;
    y: number;
    w: number;
    h: number;
    depth: number;
  }
  const placed: Placed[] = [];
  const byName = new Map<string, Placed>();

  const leafCount = (n: UvlNode): number =>
    n.children.length === 0 ? 1 : n.children.reduce((s, c) => s + leafCount(c), 0);

  const totalLeaves = Math.max(1, leafCount(root));
  const withKinds = Object.keys(activeFeatureKinds).length > 0;
  const nodeH = withKinds ? 38 : 22;
  const iconSize = 14;
  const iconGap = 2.5;
  const levelGap = withKinds ? 54 : 48;
  const colW = Math.max(108, Math.min(120, Math.floor(660 / totalLeaves)));

  let cursor = 0;
  function layout(n: UvlNode, depth: number): number {
    const nKinds = (activeFeatureKinds[n.name] ?? []).length;
    const w = Math.max(58, Math.min(106, Math.round(n.name.length * 5.5 + 14)), nKinds * (iconSize + iconGap) - iconGap + 12);
    let cx: number;
    if (n.children.length === 0) {
      cx = cursor * colW + colW / 2 + 10;
      cursor++;
    } else {
      const childXs = n.children.map((c) => layout(c, depth + 1));
      cx = (childXs[0] + childXs[childXs.length - 1]) / 2;
    }
    const p: Placed = { node: n, x: cx, y: 16 + depth * levelGap, w, h: nodeH, depth };
    placed.push(p);
    byName.set(n.name, p);
    return cx;
  }
  layout(root, 0);

  const minX = Math.min(...placed.map((p) => p.x - p.w / 2)) - 4;
  const minY = Math.min(...placed.map((p) => p.y)) - 8;
  const maxX = Math.max(...placed.map((p) => p.x + p.w / 2)) + 6;
  const boxesBottom = Math.max(...placed.map((p) => p.y + p.h));
  // Requires edges of the violated implications, routed below the tree; wider spans run lower
  const arrows = isCompatible ? [] : requiresArrows(constraints, cfg, root)
    .filter((a) => byName.has(a.from) && byName.has(a.to))
    .map((a) => ({ ...a, span: Math.abs(byName.get(a.from)!.x - byName.get(a.to)!.x) }))
    .sort((x, y) => x.span - y.span);
  const arrowSvg = arrows
    .map((a, i) => {
      const f = byName.get(a.from)!;
      const t = byName.get(a.to)!;
      const low = boxesBottom + 12 + i * 16;
      const [x1, y1, x2, y2] = [f.x, f.y + f.h, t.x, t.y + t.h + 1.5];
      // Down, across, and up with rounded corners: nested spans never cross
      const r = 6;
      const dir = Math.sign(x2 - x1) || 1;
      const n = (v: number) => v.toFixed(1);
      const d = `M ${n(x1)} ${n(y1)} V ${n(low - r)} Q ${n(x1)} ${n(low)} ${n(x1 + dir * r)} ${n(low)} H ${n(x2 - dir * r)} Q ${n(x2)} ${n(low)} ${n(x2)} ${n(low - r)} V ${n(y2)}`;
      const tip = `${a.from} requires ${a.to}: ${a.formula}`;
      return `<g class="fg-requires" data-from="${escapeHtml(a.from)}" data-to="${escapeHtml(a.to)}"><title>${escapeHtml(tip)}</title>
        <path d="${d}" fill="none" stroke="transparent" stroke-width="8"/>
        <path d="${d}" fill="none" stroke="#b45309" stroke-width="1.3" stroke-dasharray="5 3" marker-end="url(#fg-requires-head)"/></g>`;
    })
    .join("");
  const maxY = Math.max(boxesBottom, ...arrows.map((_, i) => boxesBottom + 12 + i * 16)) + 6;
  const svgW = maxX - minX;
  const svgH = maxY - minY;

  const edges: string[] = [];
  const arcs: string[] = [];

  for (const p of placed) {
    if (p.node.children.length === 0) continue;
    const px = p.x;
    const py = p.y + p.h;

    // Group arcs for alternative / or children
    const altKids = p.node.children.filter((c) => c.relation === "alternative");
    const orKids = p.node.children.filter((c) => c.relation === "or");
    for (const [grp, filled] of [
      [altKids, false],
      [orKids, true],
    ] as Array<[UvlNode[], boolean]>) {
      if (grp.length >= 2) {
        const first = byName.get(grp[0].name)!;
        const last = byName.get(grp[grp.length - 1].name)!;
        const r = 16;
        const a1 = Math.atan2(first.y - py, first.x - px);
        const a2 = Math.atan2(last.y - py, last.x - px);
        const x1 = px + r * Math.cos(a1);
        const y1 = py + r * Math.sin(a1);
        const x2 = px + r * Math.cos(a2);
        const y2 = py + r * Math.sin(a2);
        arcs.push(
          `<path d="M ${px.toFixed(1)} ${py.toFixed(1)} L ${x1.toFixed(1)} ${y1.toFixed(1)} A ${r} ${r} 0 0 0 ${x2.toFixed(1)} ${y2.toFixed(1)} Z" fill="${
            filled ? "#334155" : "#ffffff"
          }" stroke="#334155" stroke-width="1.2"/>`
        );
      }
    }

    for (const c of p.node.children) {
      const cp = byName.get(c.name)!;
      const hasCircle = c.relation === "mandatory" || c.relation === "optional";
      const circleY = cp.y - 3.2;
      const lineY2 = hasCircle ? circleY : cp.y; // ends at the circle's center; the circle is drawn on top
      edges.push(
        `<line x1="${px.toFixed(1)}" y1="${py.toFixed(1)}" x2="${cp.x.toFixed(1)}" y2="${lineY2.toFixed(1)}" stroke="#475569" stroke-width="1.15"/>`
      );
      if (hasCircle) {
        const fill = c.relation === "mandatory" ? "#1e293b" : "#ffffff";
        edges.push(
          `<circle cx="${cp.x.toFixed(1)}" cy="${circleY.toFixed(1)}" r="3.2" fill="${fill}" stroke="#1e293b" stroke-width="1.2"/>`
        );
      }
    }
  }

  // Square icons of the kinds of the modules whose presence condition names the feature positively
  const kindIcons = (p: Placed): string => {
    const kinds = (activeFeatureKinds[p.node.name] ?? []).filter((k) => DEFINITION_KINDS[k.kind]);
    const x0 = p.x - (kinds.length * iconSize + (kinds.length - 1) * iconGap) / 2;
    return kinds
      .map((k, i) => {
        const d = DEFINITION_KINDS[k.kind];
        const tip = `${d.title}: ${k.modules.map((m) => `${m.module} (${m.condition})`).join(", ")}`;
        return `<svg x="${(x0 + i * (iconSize + iconGap)).toFixed(1)}" y="${(p.y + 19.5).toFixed(1)}" width="${iconSize}" height="${iconSize}" viewBox="0 0 24 24" class="fg-kind" data-kind="${k.kind}"><title>${escapeHtml(tip)}</title><rect width="24" height="24" rx="2.5" fill="${d.color}"/><path transform="translate(2 2) scale(0.8333)" fill="#ffffff" d="${d.path}"/></svg>`;
      })
      .join("");
  };

  const boxes = placed
    .map((p) => {
      const selected = Boolean(cfg[p.node.name]);
      const isAbstract = p.node.children.length > 0;
      const involved = !isCompatible && selected && activeInvolved.has(p.node.name);
      const suggested = !isCompatible && !selected && activeToEnable.has(p.node.name);
      const fill = involved
        ? "#fff7e6"
        : selected
          ? isAbstract
            ? "#dbeafe"
            : "#bae6fd"
          : isAbstract
            ? "#f1f5f9"
            : "#f8fafc";
      const stroke = involved ? "#d97706" : suggested ? "#15803d" : selected ? "#2563eb" : "#94a3b8";
      const sw = involved || selected || suggested ? "1.6" : "1.1";
      const dash = suggested ? ` stroke-dasharray="4 2.5"` : "";
      const textFill = selected ? "#0f172a" : suggested ? "#15803d" : "#64748b";
      const bx = (p.x + p.w / 2 - 2).toFixed(1);
      // Selection is shown by the fill (and the tree's checkbox); only features to enable get a badge
      const badge = suggested
        ? `<circle cx="${bx}" cy="${(p.y + 2).toFixed(1)}" r="5" fill="#15803d" stroke="#ffffff" stroke-width="1.2"/><text x="${bx}" y="${(p.y + 5.2).toFixed(1)}" text-anchor="middle" font-size="9" font-weight="700" fill="#ffffff">+</text>`
        : "";
      return `
        <g data-feature="${escapeHtml(p.node.name)}" style="cursor:pointer">
          <rect x="${(p.x - p.w / 2).toFixed(1)}" y="${p.y.toFixed(1)}" width="${p.w.toFixed(1)}" height="${p.h}" rx="4.5" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"${dash}/>
          <text x="${p.x.toFixed(1)}" y="${(p.y + (withKinds ? 13 : 14.5)).toFixed(1)}" text-anchor="middle" font-size="10" font-weight="${
            selected ? "600" : "500"
          }" fill="${textFill}" font-family="Google Sans, Segoe UI, sans-serif">${escapeHtml(p.node.name)}</text>
          ${kindIcons(p)}
          ${badge}
        </g>`;
    })
    .join("");

  return `<svg class="fg-svg" viewBox="${minX.toFixed(1)} ${minY.toFixed(1)} ${svgW.toFixed(1)} ${svgH.toFixed(1)}" preserveAspectRatio="xMidYMid meet">
    <defs><marker id="fg-requires-head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 Z" fill="#b45309"/></marker></defs>
    ${arcs.join("")}
    ${edges.join("")}
    ${arrowSvg}
    ${boxes}
  </svg>`;
}

function decorateSprottySvg(
  onRename?: (id: string, newName: string) => Promise<void>,
  _selectedId?: string | null,
  onSelect?: (id: string) => void
) {
  const host = document.getElementById("sprotty-container");
  if (!host) return;
  const svgEl = (Array.from(host.querySelectorAll("svg")).find(
    (s) => !s.closest(".sprotty-palette")
  ) ?? null) as SVGSVGElement | null;
  if (!svgEl) return;
  const NS = "http://www.w3.org/2000/svg";

  if (!svgEl.querySelector("#hlpl-arrow")) {
    const defs = document.createElementNS(NS, "defs");
    const marker = document.createElementNS(NS, "marker");
    marker.setAttribute("id", "hlpl-arrow");
    marker.setAttribute("viewBox", "0 0 10 10");
    marker.setAttribute("refX", "9");
    marker.setAttribute("refY", "5");
    marker.setAttribute("markerWidth", "7");
    marker.setAttribute("markerHeight", "7");
    marker.setAttribute("orient", "auto-start-reverse");
    const arrowPath = document.createElementNS(NS, "path");
    arrowPath.setAttribute("d", "M 0 1.2 L 10 5 L 0 8.8 z");
    arrowPath.setAttribute("fill", "#334155");
    marker.appendChild(arrowPath);
    defs.appendChild(marker);
    svgEl.insertBefore(defs, svgEl.firstChild);
  }

  // Delegated single-click selection on #sprotty-container (survives Sprotty VDOM patches)
  if (onSelect && host.dataset.clickDelegated !== "1") {
    host.dataset.clickDelegated = "1";
    host.addEventListener("click", (ev) => {
      const target = ev.target as Element | null;
      if (target?.closest(".sprotty-palette")) return;
      // An object drawn as an edge (not a reference edge) is selected by a click on its line.
      const edgeG = target?.closest("g.sprotty-edge[id]") as SVGGElement | null;
      const edgeId = edgeG?.id.replace(/^sprotty-container_/, "").replace(/^sprotty_/, "");
      if (edgeId && !edgeId.startsWith("refedge__")) {
        onSelect(edgeId);
        return;
      }
      const g = target?.closest("g[id]") as SVGGElement | null;
      if (!g || !g.querySelector("rect.sprotty-node")) return;
      const rawId = g.id.replace(/^sprotty-container_/, "").replace(/^sprotty_/, "");
      onSelect(rawId);
      const renameId = document.getElementById("rename-node-id") as HTMLInputElement | null;
      const deleteId = document.getElementById("delete-object-id") as HTMLInputElement | null;
      const srcId = document.getElementById("edge-source-id") as HTMLInputElement | null;
      const tgtId = document.getElementById("edge-target-id") as HTMLInputElement | null;
      if (renameId) renameId.value = rawId;
      if (deleteId) deleteId.value = rawId;
      if (srcId && !srcId.value) srcId.value = rawId;
      else if (tgtId && srcId && srcId.value !== rawId) tgtId.value = rawId;
    });
  }

  // Delegated double-click inline rename on #sprotty-container (survives Sprotty VDOM patches)
  if (onRename && host.dataset.dblclickWired !== "1") {
    host.dataset.dblclickWired = "1";
    host.addEventListener("dblclick", (ev) => {
      const target = ev.target as Element | null;
      const g = target?.closest("g[id]") as SVGGElement | null;
      if (!g || !g.querySelector("rect.sprotty-node")) return;
      ev.stopPropagation();
      const rawId = g.id.replace(/^sprotty-container_/, "").replace(/^sprotty_/, "");
      const stage = host.parentElement ?? host;
      stage.querySelector(".inline-rename-input")?.remove();
      const labelEl = g.querySelector("text.sprotty-label");
      const curFull = labelEl?.textContent ?? "";
      const curName = curFull.replace(/\s*\([^)]+\)$/, "");
      const gRect = g.getBoundingClientRect();
      if (document.documentElement.classList.contains("astryx-mode")) {
        // Interactive view: an Astryx TextInput over the node (Enter / blur commit, Escape cancels)
        editInline({
          rect: { left: gRect.left + 6, top: gRect.top + 9, width: Math.max(110, gRect.width - 12) },
          value: curName,
          label: `Rename ${curName}`,
          onCommit: (val) => {
            if (val.trim() && val !== curName) void onRename(rawId, val);
          },
        });
        return;
      }
      const hRect = stage.getBoundingClientRect();
      const inp = document.createElement("input");
      inp.type = "text";
      inp.className = "inline-rename-input";
      inp.value = curName;
      inp.style.left = `${Math.max(4, gRect.left - hRect.left + 6)}px`;
      inp.style.top = `${Math.max(4, gRect.top - hRect.top + 9)}px`;
      inp.style.width = `${Math.max(110, gRect.width - 12)}px`;
      let committed = false;
      const finish = async (commit: boolean) => {
        if (committed) return;
        committed = true;
        const val = inp.value;
        inp.remove();
        if (commit && val.trim() && val !== curName) {
          await onRename(rawId, val);
        }
      };
      inp.addEventListener("keydown", (ke) => {
        if (ke.key === "Enter") finish(true);
        else if (ke.key === "Escape") finish(false);
      });
      inp.addEventListener("blur", () => finish(true));
      stage.appendChild(inp);
      inp.focus();
      inp.select();
    });
  }
}

/** Configurator branches the user collapsed (kept across re-renders and reloads). */
const collapsedTreeNodes = new Set<string>(JSON.parse(localStorage.getItem("hlpl-ft-collapsed") ?? "[]") as string[]);

function renderFeatureTreeHtml(node: UvlNode, cfg: Record<string, boolean>, isCompatible: boolean, interactive: boolean): string {
  const checked = Boolean(cfg[node.name]);
  const isGroup = node.children.length > 0;
  const suggested = !isCompatible && !checked && activeToEnable.has(node.name);
  const checkCls = checked ? (isGroup ? "group-checked" : "checked") : "";
  const checkSym = checked ? "✓" : "";
  const rowCls = [
    "ft-row",
    isGroup ? "is-group" : "",
    suggested ? "is-suggested" : !checked ? "is-unselected" : "",
  ]
    .filter(Boolean)
    .join(" ");
  // As in FeatureIDE's configuration editor: only the features to change are marked, by the name's color
  // (green bold: enabling them makes the product compatible); involved features are marked in the graph
  const collapsed = isGroup && collapsedTreeNodes.has(node.name);
  const caret = isGroup
    ? `<button type="button" class="ft-caret" data-ft-collapse="${escapeHtml(node.name)}" aria-expanded="${!collapsed}" aria-label="${collapsed ? "Expand" : "Collapse"} ${escapeHtml(node.name)}">▾</button>`
    : '<span class="ft-caret"></span>';
  const kidsHtml = node.children.length
    ? `<ul class="ft-children">${node.children.map((c) => renderFeatureTreeHtml(c, cfg, isCompatible, interactive)).join("")}</ul>`
    : "";
  return `
    <li class="ft-item${collapsed ? " is-collapsed" : ""}" role="none">
      <div class="${rowCls}" role="treeitem" tabindex="0" aria-checked="${checked ? "true" : "false"}" ${interactive ? `data-toggle-feat="${escapeHtml(node.name)}"` : ""}>
        ${caret}
        <span class="ft-check ${checkCls}" aria-hidden="true">${checkSym}</span>
        <span class="ft-name"${suggested ? ' title="Enabling it satisfies a violated derived constraint"' : ""}>${escapeHtml(node.name)}</span>
      </div>
      ${kidsHtml}
    </li>`;
}

interface LspRange {
  start: { line: number; character: number };
  end: { line: number; character: number };
}
interface LspCompletionItem {
  label: string;
  kind?: number;
  detail?: string;
  documentation?: string | { kind: string; value: string };
  sortText?: string;
  filterText?: string;
  insertText?: string;
  insertTextFormat?: number;
  textEdit?: { newText: string; range?: LspRange; insert?: LspRange; replace?: LspRange };
}
interface LspCompletionList {
  isIncomplete?: boolean;
  items: LspCompletionItem[];
}

/** Completion providers of the open product editors by Monaco language id (replaced when an editor is rebuilt). */
const completionProviders = new Map<string, monaco.IDisposable>();

/** LSP CompletionItemKind (1-based) to Monaco's enum, by name. */
const LSP_COMPLETION_KINDS = [
  "Text", "Method", "Function", "Constructor", "Field", "Variable", "Class", "Interface", "Module", "Property",
  "Unit", "Value", "Enum", "Keyword", "Snippet", "Color", "File", "Reference", "Folder", "EnumMember",
  "Constant", "Struct", "Event", "Operator", "TypeParameter",
] as const;

function lspToMonacoCompletion(it: LspCompletionItem, wordRange: monaco.IRange): monaco.languages.CompletionItem {
  const kindName = it.kind ? LSP_COMPLETION_KINDS[it.kind - 1] : undefined;
  const kind = (kindName && monaco.languages.CompletionItemKind[kindName]) ?? monaco.languages.CompletionItemKind.Text;
  const toRange = (r: LspRange): monaco.IRange =>
    new monaco.Range(r.start.line + 1, r.start.character + 1, r.end.line + 1, r.end.character + 1);
  const editRange = it.textEdit?.range ?? it.textEdit?.replace;
  const doc = it.documentation;
  return {
    label: it.label,
    kind,
    detail: it.detail,
    documentation: typeof doc === "string" ? doc : doc ? { value: doc.value } : undefined,
    sortText: it.sortText,
    filterText: it.filterText,
    insertText: it.textEdit?.newText ?? it.insertText ?? it.label,
    insertTextRules: it.insertTextFormat === 2 ? monaco.languages.CompletionItemInsertTextRule.InsertAsSnippet : undefined,
    range: editRange ? toRange(editRange) : wordRange,
  };
}

/** Configuration shown when a family opens without one in the URL (the running example: Figure 10a). */
const DEFAULT_CONFIG: Record<string, string> = { sm_example: "cfg_562db297" };

async function renderEngineeringUI() {
  const params = new URLSearchParams(location.search);
  const compact = params.get("compact") === "1";
  if (compact) document.body.classList.add("compact-mode");

  let families: FamilyBundle[];
  if (compact) {
    const res = await fetch("/api/families");
    families = ((await res.json()) as { families: FamilyBundle[] }).families;
  } else {
    // Interactive view: skeleton while the families load; a failure replaces it with the cause and a retry
    renderEngineeringLoading(appEl);
    let failure: string | null = null;
    families = [];
    try {
      const res = await fetch("/api/families");
      if (!res.ok) failure = await responseError(res);
      else families = ((await res.json()) as { families: FamilyBundle[] }).families;
      if (!failure && !families.length) failure = "The server returned no language family.";
    } catch (e) {
      failure = `Network error: ${(e as Error).message}`;
    }
    if (failure) {
      renderEngineeringError(appEl, {
        title: "The workspace can't be loaded",
        description: "The language families and their derived constraints could not be fetched from the workbench server.",
        detail: failure,
        onRetry: () => void renderEngineeringUI(),
      });
      return;
    }
  }
  // The selector lists the dataset's families (running example first); a family outside it, opened by
  // URL, is added so that the selector still names the active family
  const preferredFam = params.get("family") ?? (families.find((f) => f.listed !== false) ?? families[0])?.family_id;
  const selectorFamilies = () => families.filter((f) => f.listed !== false || f.family_id === fam.family_id);
  let activeFamId = preferredFam;
  let activeTab: "graph" | "source" | "configs" = (params.get("tab") as "graph" | "source" | "configs") || "graph";

  const getFam = () => families.find((f) => f.family_id === activeFamId) ?? families[0];
  let fam = getFam();

  // Without a configuration in the URL, the running example opens on Figure 10a's configuration
  const initialCfgId = params.get("config") ?? params.get("highlight") ?? DEFAULT_CONFIG[fam.family_id];
  let activeRecord: FamilyManifestRecord =
    (initialCfgId ? fam.manifest.records.find((r) => r.config_id === initialCfgId) : undefined) ??
    fam.manifest.records[0];

  const cxCache = new Map<string, CounterexampleResponse>();
  let cxIndex = 0;
  let lastCxKey = "";

  function renderCounterexampleBody(host: HTMLElement, data: CounterexampleResponse) {
    if (data.status === "validated_counterexamples" && data.counterexamples.length > 0) {
      if (cxIndex >= data.counterexamples.length) cxIndex = 0;
      const cx = data.counterexamples[cxIndex];
      const total = data.counterexamples.length;
      const v = cx.validation;
      // The problem rows of the addressability failures select their counterexample; the pager is kept
      // only if some counterexample has no such row
      const rows = Array.from(document.querySelectorAll<HTMLElement>(".problem-row[data-cx-site]"));
      const rowSites = new Set(rows.map((r) => r.dataset.cxSite));
      const showPager = total > 1 && data.counterexamples.some((c) => !rowSites.has(c.reference_site));
      rows.forEach((r) => r.classList.toggle("is-shown", r.dataset.cxSite === cx.reference_site));
      // One sentence from the validated witness: the target's naming value, the terminal, the reference
      const target = cx.objects.find((o) => o.oid === cx.target_oid);
      const attrName = (cx.naming_attr ?? "").split(".").pop();
      const sentence =
        cx.violation_kind === "lexical" && target && attrName && cx.accepted_terminal
          ? escapeHtml(`${target.label}.${attrName} = ${JSON.stringify(cx.naming_value)} has no ${cx.accepted_terminal} spelling at ${cx.reference}.`)
          : escapeHtml(cx.explanation);
      host.innerHTML = `
        <div class="cx-section" data-cx-digest="${escapeHtml(data.product_digest)}" data-cx-site="${escapeHtml(cx.reference_site)}">
          ${
            showPager
              ? `<div class="cx-top"><span class="cx-site">${escapeHtml(cx.reference_site)}</span><span class="cx-nav">
                    <button type="button" id="btn-cx-prev" class="cx-nav-btn" aria-label="Previous counterexample" ${cxIndex === 0 ? "disabled" : ""}>‹</button>
                    <span>${cxIndex + 1} of ${total}</span>
                    <button type="button" id="btn-cx-next" class="cx-nav-btn" aria-label="Next counterexample" ${cxIndex >= total - 1 ? "disabled" : ""}>›</button>
                  </span></div>`
              : ""
          }
          <div class="cx-diagram-box" aria-live="polite">Laying out counterexample…</div>
          <p class="cx-explain">${sentence}</p>
          <div class="cx-foot">
            ${v.admissibility_result ? "" : `<span class="cx-status err">✕ does not conform to the abstract syntax</span>`}
            <a id="btn-cx-export" class="ide-btn cx-download" href="/api/counterexamples/${encodeURIComponent(
              data.family
            )}/${encodeURIComponent(data.configuration_id)}/xmi?id=${encodeURIComponent(cx.id)}" download="${escapeHtml(
        cx.xmi_filename
      )}">${DOWNLOAD_ICON}Download counterexample</a>
          </div>
        </div>
      `;
      const diagram = host.querySelector<HTMLElement>(".cx-diagram-box");
      void renderCounterexampleObjectDiagramSvg(cx).then((svg) => {
        if (diagram?.isConnected) diagram.innerHTML = svg;
      }).catch(() => {
        if (diagram?.isConnected) diagram.textContent = "Counterexample layout unavailable.";
      });
      document.getElementById("btn-cx-prev")?.addEventListener("click", () => {
        if (cxIndex > 0) {
          cxIndex--;
          renderCounterexampleBody(host, data);
        }
      });
      document.getElementById("btn-cx-next")?.addEventListener("click", () => {
        if (cxIndex < total - 1) {
          cxIndex++;
          renderCounterexampleBody(host, data);
        }
      });
      return;
    }

    host.innerHTML = `<div class="cx-neutral">${escapeHtml(
      data.message ?? "No compatibility counterexample."
    )}</div>`;
  }

  async function loadAndRenderCounterexamples(familyId: string, cfgId: string) {
    const key = `${familyId}:${cfgId}`;
    const host = document.getElementById("cx-panel-body");
    if (!host) return;
    if (cxCache.has(key)) {
      renderCounterexampleBody(host, cxCache.get(key)!);
      return;
    }
    try {
      const r = await fetch(`/api/counterexamples/${encodeURIComponent(familyId)}/${encodeURIComponent(cfgId)}`);
      if (!r.ok) {
        host.innerHTML = `<div class="cx-neutral">Counterexample unavailable (HTTP ${r.status}).</div>`;
        return;
      }
      const payload = (await r.json()) as CounterexampleResponse;
      cxCache.set(key, payload);
      if (activeFamId === familyId && activeRecord.config_id === cfgId) {
        const curHost = document.getElementById("cx-panel-body");
        if (curHost) renderCounterexampleBody(curHost, payload);
      }
    } catch {
      host.innerHTML = `<div class="cx-neutral">Counterexample unavailable.</div>`;
    }
  }

  /** Interactive mode: whether a configuration has an editor to open. Products the old pipeline
   * force-generated for incompatible configurations (GENERATED_INVALID_OVERRIDE) are blocked like
   * every other incompatible configuration: the current generator refuses them. */
  /** Interactive mode: feature kinds derived from the .hlpl of families whose manifest has none. */
  const derivedFeatureKinds = new Map<string, Record<string, FeatureKind[]>>();
  const derivedKindsRequested = new Set<string>();
  function requestDerivedKinds(familyId: string) {
    if (derivedKindsRequested.has(familyId)) return;
    derivedKindsRequested.add(familyId);
    loadFamilyDefinitions(familyId).then(
      (d) => {
        derivedFeatureKinds.set(familyId, d.featureKinds as Record<string, FeatureKind[]>);
        if (fam.family_id === familyId) render();
      },
      () => derivedKindsRequested.delete(familyId),
    );
  }

  function opensEditor(r: { generation_status: string; outcome?: string; editor_available?: boolean }): boolean {
    if (r.editor_available !== undefined) return r.editor_available && r.outcome === "COMPATIBLE";
    return r.generation_status.startsWith("GENERATED") && r.generation_status !== "GENERATED_INVALID_OVERRIDE";
  }

  function selectBestMatchingRecord(desired: Record<string, boolean>, pinned?: string) {
    const exact = fam.manifest.records.find((r) =>
      Object.keys(r.config).every((k) => Boolean(r.config[k]) === Boolean(desired[k]))
    );
    if (exact) {
      activeRecord = exact;
      return;
    }
    // Nearest valid configuration matching leaf preferences. The feature the user just toggled
    // (pinned) keeps its new value: the other features follow the cross-tree constraints, e.g.
    // enabling GuardText under `GuardText => GraphicalActivities` also enables GraphicalActivities
    // rather than leaving the configuration unchanged
    const withChildren = featuresWithChildren(fam.uvl);
    const keeping = pinned
      ? fam.manifest.records.filter((r) => Boolean(r.config[pinned]) === Boolean(desired[pinned]))
      : [];
    const candidates = keeping.length ? keeping : fam.manifest.records;
    let best = candidates[0];
    let bestDist = Infinity;
    for (const r of candidates) {
      let dist = 0;
      for (const k of Object.keys(r.config)) {
        if (Boolean(r.config[k]) !== Boolean(desired[k])) dist += withChildren.has(k) ? 1 : 3;
      }
      if (dist < bestDist) {
        bestDist = dist;
        best = r;
      }
    }
    activeRecord = best;
  }

  /** Interactive mode: counterexample fetches by key (the cache is cxCache) and their failures. */
  const cxErrors = new Map<string, string>();
  const cxLoading = new Set<string>();

  function toggleFeatureInteractive(fname: string) {
    const next = { ...activeRecord.config, [fname]: !activeRecord.config[fname] };
    if (next[fname]) for (const sib of alternativeSiblings(fam.uvl, fname)) next[sib] = false;
    selectBestMatchingRecord(next, fname);
    render();
  }

  function downloadAugmentedUvl() {
    const constraints = fam.derived?.derived_constraints ?? [];
    const blob = new Blob([augmentedUvl(fam.uvl, constraints)], { type: "text/plain" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${fam.family_id}_augmented.uvl`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  /** The counterexample panel's state; starts the fetch (once) and re-renders when it completes. */
  function counterexampleState(isOk: boolean, problemSites: Set<string>): CounterexampleState {
    const familyId = fam.family_id;
    const cfgId = activeRecord.config_id;
    const key = `${familyId}:${cfgId}`;
    const data = cxCache.get(key);
    if (!data) {
      const err = cxErrors.get(key);
      if (err) {
        return {
          kind: "error",
          text: "The counterexample of this configuration could not be fetched.",
          detail: err,
          onRetry: () => {
            cxErrors.delete(key);
            render();
          },
        };
      }
      if (!cxLoading.has(key)) {
        cxLoading.add(key);
        void (async () => {
          try {
            const r = await fetch(`/api/counterexamples/${encodeURIComponent(familyId)}/${encodeURIComponent(cfgId)}`);
            if (!r.ok) cxErrors.set(key, await responseError(r));
            else cxCache.set(key, (await r.json()) as CounterexampleResponse);
          } catch (e) {
            cxErrors.set(key, `Network error: ${(e as Error).message}`);
          } finally {
            cxLoading.delete(key);
          }
          if (activeFamId === familyId && activeRecord.config_id === cfgId) render();
        })();
      }
      return isOk ? { kind: "message", text: "No compatibility counterexample." } : { kind: "loading" };
    }
    if (data.status === "validated_counterexamples" && data.counterexamples.length > 0) {
      if (cxIndex >= data.counterexamples.length) cxIndex = 0;
      const cx = data.counterexamples[cxIndex];
      const total = data.counterexamples.length;
      // The problem rows of the addressability failures select their counterexample; the pager is kept
      // only if some counterexample has no such row
      const showPager = total > 1 && data.counterexamples.some((c) => !problemSites.has(c.reference_site));
      const target = cx.objects.find((o) => o.oid === cx.target_oid);
      const attrName = (cx.naming_attr ?? "").split(".").pop();
      const sentence =
        cx.violation_kind === "lexical" && target && attrName && cx.accepted_terminal
          ? `${target.label}.${attrName} = ${JSON.stringify(cx.naming_value)} has no ${cx.accepted_terminal} spelling at ${cx.reference}.`
          : cx.explanation;
      return {
        kind: "view",
        view: {
          key: `${data.product_digest}:${cx.id}:${cxIndex}`,
          site: cx.reference_site,
          index: cxIndex,
          total,
          showPager,
          sentence,
          conforms: Boolean(cx.validation.admissibility_result),
          href: `/api/counterexamples/${encodeURIComponent(data.family)}/${encodeURIComponent(data.configuration_id)}/xmi?id=${encodeURIComponent(cx.id)}`,
          filename: cx.xmi_filename,
          digest: data.product_digest,
          svg: () => renderCounterexampleObjectDiagramSvg(cx),
        },
      };
    }
    return { kind: "message", text: data.message ?? "No compatibility counterexample." };
  }

  function renderInteractive(c: {
    m: FamilyBundle["manifest"];
    constraints: DerivedConstraint[];
    uvlRoot: UvlNode | null;
    isOk: boolean;
    problems: Problem[];
    repairedTarget: FamilyManifestRecord | undefined;
    repairLabel: string;
    outcomeWord: string;
  }) {
    const { m, constraints, uvlRoot, isOk, problems, repairedTarget } = c;
    const nViolated = constraints.filter((k) => constraintViolated(k.uvl_constraint, activeRecord.config)).length;
    const kindsShown = new Set(Object.values(activeFeatureKinds).flatMap((ks) => ks.map((k) => k.kind)));

    const problemGroups = new Map<string, EngineeringModel["problems"][number]["items"]>();
    for (const p of problems) {
      const category = p.category ?? "Problems";
      const site = p.category === "Addressability" ? /site '([^']+)'/.exec(p.raw)?.[1] : undefined;
      problemGroups.set(category, [...(problemGroups.get(category) ?? []), { text: p.text, title: formatDiagnostic(p.raw), site }]);
    }
    const problemSites = new Set([...problemGroups.values()].flat().flatMap((p) => (p.site ? [p.site] : [])));

    let uvl: EngineeringModel["uvl"] = null;
    if (activeTab === "source") {
      const text = augmentedUvl(fam.uvl, constraints);
      const lines = text.split("\n");
      const derivedStart = lines.findIndex((l) => l.includes("Derived compatibility constraints"));
      const violated = constraints
        .filter((k) => constraintViolated(k.uvl_constraint, activeRecord.config))
        .map((k) => ({
          line: lines.findIndex((l, i) => i > derivedStart && l.trim() === k.uvl_constraint.trim()) + 1,
          message: `Violated by configuration ${activeRecord.config_id}: \`${k.uvl_constraint}\``,
        }))
        .filter((v) => v.line > 0);
      uvl = { text, violated };
    }

    let configs: EngineeringModel["configs"] = null;
    if (activeTab === "configs") {
      const cfgFilter = params.get("configs")
        ? new Set(params.get("configs")!.split(",").map((s) => s.trim()).filter(Boolean))
        : null;
      const rows = cfgFilter ? m.records.filter((r) => cfgFilter.has(r.config_id)) : m.records;
      configs = {
        rows: rows.map((r) => ({
          configId: r.config_id,
          features: concreteSelection(fam.uvl, r.config).join(", "),
          outcome: r.outcome,
          diagnostics: r.reasons.map(cleanDiagnostic).join("; ") || "All obligations satisfied",
          openHref: opensEditor(r)
            ? `/product/${encodeURIComponent(fam.family_id)}/${encodeURIComponent(r.config_id)}`
            : undefined,
        })),
        activeId: activeRecord.config_id,
        onSelect: selectConfigInteractive,
      };
    }

    const model: EngineeringModel = {
      families: selectorFamilies().map((f) => ({ id: f.family_id, label: f.label ?? f.family_id })),
      familyId: fam.family_id,
      outcomes: [
        { cls: "none", label: "No product", tip: "Composition fails: no product", n: m.no_product_count ?? 0 },
        { cls: "inc", label: "Incompatible", tip: "", n: (m.incompatible_count ?? m.flamapy_count - m.compatible_count) - (m.no_product_count ?? 0) },
        { cls: "uns", label: "Unsupported", tip: "", n: m.unsupported_count ?? 0 },
        { cls: "und", label: "Undetermined", tip: "", n: m.undetermined_count ?? 0 },
        { cls: "ok", label: "Compatible", tip: "", n: m.compatible_count },
      ],
      onFamily: selectFamilyInteractive,
      onDownloadUvl: downloadAugmentedUvl,
      tab: activeTab,
      onTab: selectTabInteractive,
      configCount: m.flamapy_count,
      tree: uvlRoot,
      cfg: activeRecord.config,
      suggested: activeToEnable,
      onToggleFeature: toggleFeatureInteractive,
      graph:
        activeTab === "graph" && uvlRoot
          ? {
              familyId: fam.family_id,
              root: uvlRoot,
              cfg: activeRecord.config,
              isCompatible: isOk,
              involved: activeInvolved,
              toEnable: activeToEnable,
              kinds: activeFeatureKinds,
              kindDefs: DEFINITION_KINDS,
              requires: isOk ? [] : requiresArrows(constraints, activeRecord.config, uvlRoot),
              onToggle: toggleFeatureInteractive,
              onOpenDefinitions: (feature: string) =>
                openFeatureDefinitions({
                  family: fam.family_id,
                  feature,
                  selected: Boolean(activeRecord.config[feature]),
                  kindDefs: DEFINITION_KINDS,
                }),
            }
          : null,
      legend: Object.entries(DEFINITION_KINDS)
        .filter(([kind]) => kindsShown.has(kind))
        .map(([kind, def]) => ({ kind, def })),
      constraintsBar: constraints.length ? { total: constraints.length, violated: nViolated } : null,
      uvl,
      configs,
      isCompatible: isOk,
      outcomeWord: c.outcomeWord,
      action: repairedTarget
        ? { kind: "repair", label: c.repairLabel, onClick: () => { activeRecord = repairedTarget; render(); } }
        : opensEditor(activeRecord)
          ? { kind: "open", href: `/product/${encodeURIComponent(fam.family_id)}/${encodeURIComponent(activeRecord.config_id)}` }
          : isOk
            ? { kind: "unavailable" }
            : { kind: "blocked" },
      problems: [...problemGroups].map(([category, items]) => ({ category, items })),
      problemCount: problems.length,
      configKey: `${fam.family_id}:${activeRecord.config_id}`,
      counterexample: counterexampleState(isOk, problemSites),
      onShowSite: (site) => {
        const data = cxCache.get(`${fam.family_id}:${activeRecord.config_id}`);
        const index = data?.counterexamples.findIndex((k) => k.reference_site === site) ?? -1;
        if (data && index >= 0) {
          cxIndex = index;
          render();
        }
      },
      onCxStep: (delta) => {
        const data = cxCache.get(`${fam.family_id}:${activeRecord.config_id}`);
        const next = cxIndex + delta;
        if (data && next >= 0 && next < data.counterexamples.length) {
          cxIndex = next;
          render();
        }
      },
    };
    renderEngineering(appEl, model);
  }

  function selectFamilyInteractive(id: string) {
    activeFamId = id;
    fam = getFam();
    activeRecord = fam.manifest.records.find((r) => r.config_id === DEFAULT_CONFIG[fam.family_id]) ?? fam.manifest.records[0];
    render();
  }
  function selectTabInteractive(tab: typeof activeTab) {
    activeTab = tab;
    render();
  }
  function selectConfigInteractive(id: string) {
    const hit = fam.manifest.records.find((r) => r.config_id === id);
    if (hit) {
      activeRecord = hit;
      render();
    }
  }

  function render() {
    fam = getFam();
    const cxKey = `${fam.family_id}:${activeRecord.config_id}`;
    if (cxKey !== lastCxKey) {
      lastCxKey = cxKey;
      cxIndex = 0;
    }
    const m = fam.manifest;
    const constraints = fam.derived?.derived_constraints ?? [];
    const uvlRoot = parseUvlTree(fam.uvl);
    const isOk = activeRecord.outcome === "COMPATIBLE";
    ({ involved: activeInvolved, toEnable: activeToEnable } = clauseMarks(constraints, activeRecord.config));
    // Older manifests carry no feature_kinds: the interactive view derives them from the family's
    // .hlpl (the compact view, used for the paper's figures, keeps showing the manifest as is)
    activeFeatureKinds = fam.manifest.feature_kinds ?? (compact ? {} : derivedFeatureKinds.get(fam.family_id) ?? {});
    if (!compact && !fam.manifest.feature_kinds) requestDerivedKinds(fam.family_id);
    const problems = categorizedProblems(activeRecord);
    // Repair: enable the features the violated clauses name positively (and their unselected
    // ancestors); offered only if the core reports that configuration valid and compatible
    const parentOf = new Map<string, string>();
    const walkParents = (n: UvlNode): void => n.children.forEach((c) => { parentOf.set(c.name, n.name); walkParents(c); });
    if (uvlRoot) walkParents(uvlRoot);
    const repairFeatures: string[] = [];
    for (const f of activeToEnable) {
      for (let x: string | undefined = f; x && !activeRecord.config[x] && !repairFeatures.includes(x); x = parentOf.get(x)) repairFeatures.push(x);
    }
    const repairedConfig: Record<string, boolean> = { ...activeRecord.config, ...Object.fromEntries(repairFeatures.map((f) => [f, true])) };
    const repairedTarget = isOk || repairFeatures.length === 0 ? undefined : fam.manifest.records.find((r) =>
      r.outcome === "COMPATIBLE" && Object.keys(repairedConfig).every((k) => Boolean(r.config[k]) === Boolean(repairedConfig[k])));
    const featureOrder = uvlRoot ? flattenTree(uvlRoot) : [];
    repairFeatures.sort((x, y) => featureOrder.indexOf(x) - featureOrder.indexOf(y));
    const repairLabel = repairFeatures.length > 1
      ? `${repairFeatures.slice(0, -1).join(", ")} and ${repairFeatures[repairFeatures.length - 1]}`
      : repairFeatures[0] ?? "";
    const outcomeWord: Record<string, string> = { COMPATIBLE: "Compatible", INCOMPATIBLE: "Incompatible", UNSUPPORTED: "Unsupported", UNDETERMINED: "Undetermined" };

    if (!compact) {
      renderInteractive({ m, constraints, uvlRoot, isOk, problems, repairedTarget, repairLabel, outcomeWord: outcomeWord[activeRecord.outcome] ?? activeRecord.outcome });
      return;
    }

        // Augmented UVL in the top bar, the family selector atop the configurator: no ribbon row, so the
    // center and right panels use the full height below the top bar
    hdrRight.innerHTML = `
      <button type="button" id="btn-download-uvl" class="ide-btn">
        ${DOWNLOAD_ICON}
        Download augmented UVL
      </button>`;
    const familySelectHtml = `
          <select id="fam-selector" class="ide-select" aria-label="Language family">
            ${selectorFamilies()
              .map(
                (f) =>
                  `<option value="${escapeHtml(f.family_id)}" ${f.family_id === fam.family_id ? "selected" : ""}>${escapeHtml(
                    f.label ?? f.family_id
                  )}</option>`
              )
              .join("")}
          </select>`;

    // Center content by tab
    let centerMainHtml = "";
    if (activeTab === "graph" && uvlRoot) {
      // Derived constraints as one line; the formulas are on the UVL tab and in the arrows' tooltips
      const nViolated = constraints.filter((c) => constraintViolated(c.uvl_constraint, activeRecord.config)).length;
      const cBarHtml = constraints.length
        ? `<div class="fg-constraints">
            <span class="fg-constraints-label">Derived constraints</span>
            <button type="button" class="fg-constraints-link" data-tab="source">${
              nViolated ? `<span class="fg-c-err">${nViolated} violated</span> · ` : ""
            }<span class="fg-c-ok">${constraints.length - nViolated} satisfied</span> ›</button>
          </div>`
        : "";
      // Legend of the kind icons that occur in the graph (the tabs of the paper's language-definition figures)
      const kindsShown = new Set(Object.values(activeFeatureKinds).flatMap((ks) => ks.map((k) => k.kind)));
      const legendHtml = kindsShown.size
        ? `<div class="fg-legend" aria-label="Kinds of language definitions">${Object.entries(DEFINITION_KINDS)
            .filter(([kind]) => kindsShown.has(kind))
            .map(([kind, d]) => `<div class="fg-legend-row" data-kind="${kind}"><svg width="9" height="9" viewBox="0 0 24 24" aria-hidden="true"><rect width="24" height="24" rx="2.5" fill="${d.color}"/><path transform="translate(2 2) scale(0.8333)" fill="#ffffff" d="${d.path}"/></svg>${escapeHtml(d.title)}</div>`)
            .join("")}</div>`
        : "";
      centerMainHtml = `<div class="fg-wrap">${legendHtml}${
        compact
          ? renderFeatureGraphSvg(uvlRoot, activeRecord.config, isOk, constraints)
          : `<div id="fm-flow-host" class="fm-flow-host"></div>`
      }</div>${cBarHtml}`;
    } else if (activeTab === "source") {
      centerMainHtml = compact
        ? `<pre class="uvl-code">${highlightUvl(fam.uvl, constraints)}</pre>`
        : `<div id="uvl-editor-host" class="uvl-editor-host"></div>`;
    } else {
      const cfgFilter = params.get("configs")
        ? new Set(params.get("configs")!.split(",").map((s) => s.trim()).filter(Boolean))
        : null;
      const rows = cfgFilter ? m.records.filter((r) => cfgFilter.has(r.config_id)) : m.records;
      centerMainHtml = `
        <div style="padding:8px 12px;overflow:auto;flex:1;">
          <table class="ide-table">
            <thead><tr><th>Config</th><th>Selected features</th><th>Outcome</th><th>Diagnostics</th><th>Editor</th></tr></thead>
            <tbody>
              ${rows
                .map((r) => {
                  const leaves = concreteSelection(fam.uvl, r.config).join(", ");
                  const isSel = r.config_id === activeRecord.config_id;
                  const act = r.generation_status.startsWith("GENERATED")
                    ? `<a class="ide-btn primary" href="/product/${encodeURIComponent(fam.family_id)}/${encodeURIComponent(r.config_id)}">Open</a>`
                    : `<span style="color:#64748b">Blocked</span>`;
                  return `<tr class="${isSel ? "row-active" : ""}" data-select-cfg="${escapeHtml(r.config_id)}" style="cursor:pointer">
                    <td><code>${escapeHtml(r.config_id)}</code></td>
                    <td>${escapeHtml(leaves || "—")}</td>
                    <td><strong style="color:${r.outcome === "COMPATIBLE" ? "#15803d" : "#dc2626"}">${escapeHtml(r.outcome)}</strong></td>
                    <td>${escapeHtml(r.reasons.map(cleanDiagnostic).join("; ") || "All obligations satisfied")}</td>
                    <td>${act}</td>
                  </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>`;
    }

    // Problems in the right column, between the fix button and the counterexample they select: grouped by
    // the core's category (collapsible, with counts), an icon column, and wrapped lines under the text
    const problemGroups = new Map<string, Problem[]>();
    for (const p of problems) problemGroups.set(p.category ?? "Problems", [...(problemGroups.get(p.category ?? "Problems") ?? []), p]);
    const errIcon = `<svg class="problem-icon" width="12" height="12" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.4" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M5.6 5.6l4.8 4.8M10.4 5.6l-4.8 4.8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>`;
    const problemsHtml = problems.length
      ? `<section class="problems-section" aria-label="Problems">
          <div class="sidebar-header"><span>Problems <span class="count-badge">${problems.length}</span></span></div>
          <div class="problems-list">${[...problemGroups]
            .map(([category, items]) => `<div class="problem-group" data-category="${escapeHtml(category)}">
              <button type="button" class="problem-group-head" aria-expanded="true"><svg class="chev" width="10" height="10" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg><span class="problem-group-name">${escapeHtml(category)}</span><span class="count-badge">${items.length}</span></button>
              ${items
                .map((p) => {
                  const site = p.category === "Addressability" ? /site '([^']+)'/.exec(p.raw)?.[1] : undefined;
                  return `<div class="problem-row"${site ? ` data-cx-site="${escapeHtml(site)}" role="button" tabindex="0"` : ""} title="${escapeHtml(formatDiagnostic(p.raw))}">${errIcon}<span class="problem-text">${escapeHtml(p.text)}</span></div>`;
                })
                .join("")}
            </div>`)
            .join("")}</div>
        </section>`
      : "";

    setShell(compact, "engineering", `
      <aside class="ide-left" aria-label="Feature configurator">
        <div class="sidebar-header">
          <span>Configurator</span>
        </div>
        <div class="sidebar-body">
          ${
            uvlRoot
              ? `<ul class="ft-root" role="tree" aria-label="Feature model">${renderFeatureTreeHtml(uvlRoot, activeRecord.config, isOk, true)}</ul>`
              : `<div style="color:var(--ink-muted)">No UVL tree available</div>`
          }
        </div>
      </aside>

      <main class="ide-center">
        <div class="tab-bar" role="tablist" aria-label="Engineering views">
          <button type="button" role="tab" aria-selected="${activeTab === "graph"}" class="ide-tab ${activeTab === "graph" ? "active" : ""}" data-tab="graph">Feature Graph</button>
          <button type="button" role="tab" aria-selected="${activeTab === "source"}" class="ide-tab ${activeTab === "source" ? "active" : ""}" data-tab="source">UVL &amp; Constraints</button>
          <button type="button" role="tab" aria-selected="${activeTab === "configs"}" class="ide-tab ${activeTab === "configs" ? "active" : ""}" data-tab="configs">Configurations (${m.flamapy_count})</button>
        </div>
        <div class="center-viewport">${centerMainHtml}</div>
      </main>

      <aside class="ide-right" aria-label="Compatibility summary">
        <div class="sidebar-header">
          <span>Compatibility</span>
          <span class="compat-status ${isOk ? "ok" : "err"}">${isOk ? "✓" : "✕"} ${escapeHtml(outcomeWord[activeRecord.outcome] ?? activeRecord.outcome)}</span>
        </div>
        <div class="props-section">
          ${
            repairedTarget
              ? `<button type="button" id="btn-card-repair" class="ide-btn primary repair-btn"><svg class="bulb" viewBox="0 0 24 24" aria-hidden="true"><path d="M12,22q-.83,0-1.41-.59T10,20h4q0,.83-.59,1.41T12,22Zm-4-3v-2h8v2H8Zm.25-3Q6.53,14.98 5.51,13.25T4.5,9.5q0-3.13 2.19-5.31T12,2t5.31,2.19T19.5,9.5q0,2.03-1.01,3.75T15.75,16H8.25Z"/></svg>Enable ${escapeHtml(repairLabel)}</button>`
              : activeRecord.generation_status.startsWith("GENERATED")
                ? `<a href="/product/${encodeURIComponent(fam.family_id)}/${encodeURIComponent(activeRecord.config_id)}" class="ide-btn primary full">Open synchronized editor</a>`
                : `<button type="button" class="ide-btn full" disabled>Resolve errors to generate editor</button>`
          }
        </div>
        ${problemsHtml}
        <div class="sidebar-header" style="border-top:1px solid var(--border);">
          <span>Counterexample</span>
        </div>
        <div id="cx-panel-body">
          <div class="cx-neutral">${
            isOk ? "No compatibility counterexample." : "Validating counterexample…"
          }</div>
        </div>
      </aside>
    `);

    // Family bar in the header row: everything about the family (selector, outcomes of its valid
    // configurations) beside the logo; no second bar
    ribbonEl.className = "ide-ribbon";
    ribbonEl.style.display = "none";
    ribbonEl.innerHTML = "";
    hdrTitle.className = "topbar-meta family-bar";
    hdrTitle.innerHTML = `${familySelectHtml}
          <div class="outcome-boxes" aria-label="Outcomes of the valid configurations">
            ${[
              ["none", "No product", "Composition fails: no product", m.no_product_count ?? 0],
              ["inc", "Incompatible", "", (m.incompatible_count ?? m.flamapy_count - m.compatible_count) - (m.no_product_count ?? 0)],
              ["uns", "Unsupported", "", m.unsupported_count ?? 0],
              ["und", "Undetermined", "", m.undetermined_count ?? 0],
              ["ok", "Compatible", "", m.compatible_count],
            ]
              .map(([cls, label, tip, n]) => `<div class="outcome-box ${cls}"${tip ? ` data-tip="${tip}"` : ""} aria-label="${tip || label}"><span class="outcome-label">${label}</span><span class="outcome-n">${n}</span></div>`)
              .join("")}
          </div>`;

    loadAndRenderCounterexamples(fam.family_id, activeRecord.config_id);

    document.querySelectorAll<HTMLButtonElement>(".problem-group-head").forEach((head) => {
      head.addEventListener("click", () => {
        const collapsed = head.parentElement!.classList.toggle("collapsed");
        head.setAttribute("aria-expanded", String(!collapsed));
      });
    });
    // An addressability problem row shows the counterexample of its site
    document.querySelectorAll<HTMLElement>(".problem-row[data-cx-site]").forEach((row) => {
      const show = () => {
        const data = cxCache.get(`${fam.family_id}:${activeRecord.config_id}`);
        const host = document.getElementById("cx-panel-body");
        const index = data?.counterexamples.findIndex((c) => c.reference_site === row.dataset.cxSite) ?? -1;
        if (data && host && index >= 0) {
          cxIndex = index;
          renderCounterexampleBody(host, data);
        }
      };
      row.addEventListener("click", show);
      row.addEventListener("keydown", (ke) => {
        if (ke.key === "Enter" || ke.key === " ") {
          ke.preventDefault();
          show();
        }
      });
    });

    // Wire events
    document.getElementById("fam-selector")?.addEventListener("change", (ev) => {
      activeFamId = (ev.target as HTMLSelectElement).value;
      fam = getFam();
      activeRecord = fam.manifest.records[0];
      render();
    });
    document.querySelectorAll<HTMLElement>("[data-tab]").forEach((el) => {
      el.addEventListener("click", () => {
        activeTab = el.dataset.tab as typeof activeTab;
        render();
      });
    });
    const toggleFeature = (fname: string) => {
      const next = { ...activeRecord.config, [fname]: !activeRecord.config[fname] };
      if (next[fname]) for (const sib of alternativeSiblings(fam.uvl, fname)) next[sib] = false;
      selectBestMatchingRecord(next);
      render();
    };
    document.querySelectorAll<HTMLButtonElement>("[data-ft-collapse]").forEach((btn) => {
      btn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const name = btn.dataset.ftCollapse!;
        const item = btn.closest(".ft-item")!;
        const collapsed = item.classList.toggle("is-collapsed");
        if (collapsed) collapsedTreeNodes.add(name);
        else collapsedTreeNodes.delete(name);
        btn.setAttribute("aria-expanded", String(!collapsed));
        localStorage.setItem("hlpl-ft-collapsed", JSON.stringify([...collapsedTreeNodes]));
      });
      btn.addEventListener("keydown", (ke) => ke.stopPropagation());
    });
    document.querySelectorAll<HTMLElement>("[data-toggle-feat]").forEach((el) => {
      const toggle = () => toggleFeature(el.dataset.toggleFeat!);
      el.addEventListener("click", toggle);
      el.addEventListener("keydown", (ke) => {
        if (ke.key === "Enter" || ke.key === " ") {
          ke.preventDefault();
          toggle();
        }
      });
    });
    document.querySelectorAll<HTMLElement>("[data-select-cfg]").forEach((el) => {
      el.addEventListener("click", () => {
        const hit = fam.manifest.records.find((r) => r.config_id === el.dataset.selectCfg);
        if (hit) {
          activeRecord = hit;
          render();
        }
      });
    });
    const doRepair = () => {
      if (repairedTarget) {
        activeRecord = repairedTarget;
        render();
      }
    };
    // The family's UVL augmented with the derived compatibility constraints
    document.getElementById("btn-download-uvl")?.addEventListener("click", () => {
      const blob = new Blob([augmentedUvl(fam.uvl, constraints)], { type: "text/plain" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `${fam.family_id}_augmented.uvl`;
      a.click();
      URL.revokeObjectURL(a.href);
    });
    document.getElementById("btn-card-repair")?.addEventListener("click", doRepair);
  }

  render();
}

async function renderProductWorkbench(familyId: string, cfgId: string) {
  const params = new URLSearchParams(location.search);
  const compact = params.get("compact") === "1";
  if (compact) document.body.classList.add("compact-mode");

  let data: any; // eslint-disable-line @typescript-eslint/no-explicit-any
  let famBundle: FamilyBundle | undefined;
  if (compact) {
    const res = await fetch(`/api/product/${familyId}/${cfgId}`);
    data = await res.json();
    famBundle = ((await (await fetch("/api/families")).json()) as { families: FamilyBundle[] }).families.find((f) => f.family_id === familyId);
  } else {
    // Interactive view: skeleton while the product loads; a failure replaces it with the cause, the way
    // back to the configurator and a retry
    renderProductLoading(appEl);
    let failure: string | null = null;
    const famP = fetch("/api/families")
      .then((r) => (r.ok ? (r.json() as Promise<{ families: FamilyBundle[] }>) : null))
      .then((j) => j?.families.find((f) => f.family_id === familyId))
      .catch(() => undefined);
    try {
      const res = await fetch(`/api/product/${familyId}/${cfgId}`);
      if (!res.ok) failure = await responseError(res);
      else data = await res.json();
    } catch (e) {
      failure = `Network error: ${(e as Error).message}`;
    }
    famBundle = await famP;
    if (failure) {
      renderProductError(
        appEl,
        {
          title: "This product can't be opened in the workbench",
          description: `The editor of configuration ${cfgId} could not be generated for ${famBundle?.label ?? familyId}.`,
          detail: failure,
          back: { label: "Back to configurator", href: `/?family=${encodeURIComponent(familyId)}&config=${encodeURIComponent(cfgId)}` },
          onRetry: () => void renderProductWorkbench(familyId, cfgId),
        },
        famBundle?.label ?? familyId,
      );
      return;
    }
  }
  const hasGraphical = Boolean(data.sprottyDescriptor);
  const hasTextual = Boolean(data.textualModel?.rules?.length);
  const isOverride = Boolean(data.config?.experimental_invalid_override);
  // The product: selected features with no selected child (from the family's feature model)
  const selected = (data.config?.features ?? {}) as Record<string, boolean>;
  const productFeats = concreteSelection(famBundle?.uvl ?? "", selected);

  const famLabel = famBundle?.label ?? familyId;
  if (compact) hdrTitle.innerHTML = `<span style="color:#cbd5e1">/</span> <strong>${escapeHtml(famLabel)}</strong>${
    isOverride
      ? ` <span style="font-size:11px;font-weight:600;color:#d97706;background:#fffbeb;border:1px solid #fcd34d;padding:1px 7px;border-radius:999px">Experimental override</span>`
      : ""
  }`;
  if (compact) hdrRight.innerHTML = `<span class="product-chips" aria-label="Product features">${productFeats
    .map((f) => `<span class="product-chip">${escapeHtml(f)}</span>`)
    .join("")}</span><a href="/?${compact ? "compact=1&" : ""}family=${encodeURIComponent(familyId)}&config=${encodeURIComponent(cfgId)}" class="topbar-link">Configurator</a>`;

  let modelSource: LocalModelSource | null = null;
  let syncProjectionFn: (() => Promise<void>) | null = null;
  /** Whether the text had no errors before the current graphical edit: the edit itself may invalidate
   * textual references (a renamed target), which the projection then repairs. */
  let textCleanFn: (() => boolean) | null = null;
  let textCleanBeforeEdit = true;
  /** User text edits so far, and their count when the current graphical edit began: a projection
   * never overwrites a text edit made after that. */
  let userTextEdits = 0;
  let userTextEditsAtGraphicalEdit = 0;
  let lastMutationErrors: string[] = [];
  let lastRenamedId: string | null = null;
  let selectedObjectId: string | null = null;
  let latestState: ProductState | null = null;
  /** Palette reference tool awaiting its clicks: the owner node first, then the target node. */
  let pendingRefTool: { tool: "connect" | "disconnect"; mappingId: string; sourceId?: string } | null = null;
  /** Palette edge-creation tool awaiting its clicks: the source node first, then the target node. */
  let pendingEdgeTool: { edgeTypeId: string; sourceId?: string } | null = null;
  const refEdgeDescs: SprottyRefEdgeDesc[] = (data.sprottyDescriptor?.reference_edges ?? []) as SprottyRefEdgeDesc[];

  async function postGraphical(endpoint: string, payload: Record<string, unknown>) {
    textCleanBeforeEdit = textCleanFn ? textCleanFn() : true;
    userTextEditsAtGraphicalEdit = userTextEdits;
    const resp = await fetch(`/api/product/${familyId}/${cfgId}/graphical/${endpoint}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const resJson = await resp.json();
    if (!resp.ok) {
      lastMutationErrors = resJson.errors || [resJson.error || `HTTP ${resp.status}`];
    } else {
      lastMutationErrors = [];
      if (endpoint === "rename-node" && typeof payload.id === "string") {
        lastRenamedId = payload.id;
        selectedObjectId = payload.id;
      } else if ((endpoint === "create-node" || endpoint === "create-edge") && typeof resJson.id === "string") {
        selectedObjectId = resJson.id;
      }
      if (syncProjectionFn) await syncProjectionFn();
    }
    await refreshStore();
  }

  // Interactive mode: the same quick forms as an Astryx toolbar (runtime/react/product.tsx)
  let toolbarModel: ToolbarModel | null = null;
  if (!compact && hasGraphical && data.sprottyDescriptor) {
    const d = data.sprottyDescriptor as { nodes: SprottyNodeDesc[]; edges: SprottyEdgeDesc[] };
    const refTools = refEdgeDescs.filter((r) => r.capabilities.connect || r.capabilities.disconnect);
    toolbarModel = {
      nodeTypes: d.nodes.filter((n) => n.capabilities.create).map((n) => ({ value: n.id, label: n.domain_class })),
      canRename: d.nodes.some((n) => n.capabilities.edit_label),
      edgeTypes: d.edges.filter((e) => e.capabilities.create).map((e) => ({ value: e.id, label: e.domain_class })),
      refTools: refTools.map((r) => ({ value: r.id, label: `${r.domain_class}.${r.reference}` })),
      canConnect: refTools.some((r) => r.capabilities.connect),
      canDisconnect: refTools.some((r) => r.capabilities.disconnect),
      canDelete: d.nodes.some((n) => n.capabilities.delete) || d.edges.some((e) => e.capabilities.delete),
      createNode: (nodeTypeId, name) => void postGraphical("create-node", { nodeTypeId, name }),
      rename: (id, name) => void postGraphical("rename-node", { id, name }),
      createEdge: (edgeTypeId, sourceId, targetId, label) =>
        void postGraphical("create-edge", {
          edgeTypeId,
          sourceId,
          targetId,
          label: label ? (isNaN(Number(label)) ? label : Number(label)) : undefined,
        }),
      connect: (mappingId, sourceId, targetId) => void postGraphical("connect-reference", { mappingId, sourceId, targetId }),
      disconnect: (mappingId, sourceId, targetId) => void postGraphical("disconnect-reference", { mappingId, sourceId, targetId }),
      deleteObject: (id) => void postGraphical("delete-node", { id }),
    };
  }

  // Build single-row quick-form controls in ribbon (hidden in compact mode; canvas has native Sprotty palette)
  if (compact) {
  ribbonEl.className = "ide-ribbon editor-ribbon";
  ribbonEl.innerHTML = "";
  const descForPalette = hasGraphical
    ? (data.sprottyDescriptor as { nodes: SprottyNodeDesc[]; edges: SprottyEdgeDesc[] })
    : null;
  if (hasGraphical && descForPalette) {
    const creatableNodes = descForPalette.nodes.filter((n) => n.capabilities.create);
    const creatableEdges = descForPalette.edges.filter((e) => e.capabilities.create);
    const canRename = descForPalette.nodes.some((n) => n.capabilities.edit_label);
    const canDelete =
      descForPalette.nodes.some((n) => n.capabilities.delete) || descForPalette.edges.some((e) => e.capabilities.delete);

    const qWrap = document.createElement("div");
    qWrap.className = "quick-form-controls";
    qWrap.style.display = "flex";
    qWrap.style.alignItems = "center";
    qWrap.style.gap = "6px";
    qWrap.style.flexWrap = "wrap";
    qWrap.style.width = "100%";

    if (creatableNodes.length > 0) {
      const sel = document.createElement("select");
      sel.id = "create-node-type";
      sel.className = "ide-select";
      for (const n of creatableNodes) {
        const opt = document.createElement("option");
        opt.value = n.id;
        opt.textContent = n.domain_class;
        sel.appendChild(opt);
      }
      const inp = document.createElement("input");
      inp.id = "create-node-name";
      inp.className = "ide-input";
      inp.placeholder = "Name";
      inp.style.width = "88px";
      const btn = document.createElement("button");
      btn.id = "btn-create-node";
      btn.className = "ide-btn primary";
      btn.textContent = "+ Node";
      btn.onclick = () => postGraphical("create-node", { nodeTypeId: sel.value, name: inp.value });
      qWrap.append(sel, inp, btn);
    }

    if (canRename) {
      const sep = document.createElement("span");
      sep.className = "ribbon-sep";
      const rid = document.createElement("input");
      rid.id = "rename-node-id";
      rid.className = "ide-input";
      rid.placeholder = "ID";
      rid.style.width = "60px";
      const rval = document.createElement("input");
      rval.id = "rename-node-name";
      rval.className = "ide-input";
      rval.placeholder = "New name";
      rval.style.width = "84px";
      const rbtn = document.createElement("button");
      rbtn.id = "btn-rename-node";
      rbtn.className = "ide-btn";
      rbtn.textContent = "Rename";
      rbtn.onclick = () => postGraphical("rename-node", { id: rid.value, name: rval.value });
      qWrap.append(sep, rid, rval, rbtn);
    }

    if (creatableEdges.length > 0) {
      const sep = document.createElement("span");
      sep.className = "ribbon-sep";
      const esel = document.createElement("select");
      esel.id = "create-edge-type";
      esel.className = "ide-select";
      for (const e of creatableEdges) {
        const opt = document.createElement("option");
        opt.value = e.id;
        opt.textContent = e.domain_class;
        esel.appendChild(opt);
      }
      const sInp = document.createElement("input");
      sInp.id = "edge-source-id";
      sInp.className = "ide-input";
      sInp.placeholder = "Source";
      sInp.style.width = "58px";
      const tInp = document.createElement("input");
      tInp.id = "edge-target-id";
      tInp.className = "ide-input";
      tInp.placeholder = "Target";
      tInp.style.width = "58px";
      const lInp = document.createElement("input");
      lInp.id = "edge-label-val";
      lInp.className = "ide-input";
      lInp.placeholder = "Attr";
      lInp.style.width = "48px";
      const ebtn = document.createElement("button");
      ebtn.id = "btn-create-edge";
      ebtn.className = "ide-btn";
      ebtn.textContent = "+ Edge";
      ebtn.onclick = () =>
        postGraphical("create-edge", {
          edgeTypeId: esel.value,
          sourceId: sInp.value,
          targetId: tInp.value,
          label: lInp.value ? (isNaN(Number(lInp.value)) ? lInp.value : Number(lInp.value)) : undefined,
        });
      qWrap.append(sep, esel, sInp, tInp, lInp, ebtn);
    }

    const refTools = refEdgeDescs.filter((r) => r.capabilities.connect || r.capabilities.disconnect);
    if (refTools.length > 0) {
      const sep = document.createElement("span");
      sep.className = "ribbon-sep";
      const rsel = document.createElement("select");
      rsel.id = "refedge-type";
      rsel.className = "ide-select";
      for (const r of refTools) {
        const opt = document.createElement("option");
        opt.value = r.id;
        opt.textContent = `${r.domain_class}.${r.reference}`;
        rsel.appendChild(opt);
      }
      const rsInp = document.createElement("input");
      rsInp.id = "refedge-source-id";
      rsInp.className = "ide-input";
      rsInp.placeholder = "Owner";
      rsInp.style.width = "58px";
      const rtInp = document.createElement("input");
      rtInp.id = "refedge-target-id";
      rtInp.className = "ide-input";
      rtInp.placeholder = "Target";
      rtInp.style.width = "58px";
      qWrap.append(sep, rsel, rsInp, rtInp);
      const payload = () => ({ mappingId: rsel.value, sourceId: rsInp.value, targetId: rtInp.value });
      if (refTools.some((r) => r.capabilities.connect)) {
        const cbtn = document.createElement("button");
        cbtn.id = "btn-connect-reference";
        cbtn.className = "ide-btn";
        cbtn.textContent = "Connect";
        cbtn.onclick = () => postGraphical("connect-reference", payload());
        qWrap.append(cbtn);
      }
      if (refTools.some((r) => r.capabilities.disconnect)) {
        const xbtn = document.createElement("button");
        xbtn.id = "btn-disconnect-reference";
        xbtn.className = "ide-btn";
        xbtn.textContent = "Disconnect";
        xbtn.onclick = () => postGraphical("disconnect-reference", payload());
        qWrap.append(xbtn);
      }
    }

    if (canDelete) {
      const sep = document.createElement("span");
      sep.className = "ribbon-sep";
      const did = document.createElement("input");
      did.id = "delete-object-id";
      did.className = "ide-input";
      did.placeholder = "ID";
      did.style.width = "58px";
      const dbtn = document.createElement("button");
      dbtn.id = "btn-delete-object";
      dbtn.className = "ide-btn danger";
      dbtn.textContent = "Delete";
      dbtn.onclick = () => postGraphical("delete-node", { id: did.value });
      qWrap.append(sep, did, dbtn);
    }
    ribbonEl.appendChild(qWrap);
  } else {
    ribbonEl.innerHTML = `<span style="font-size:12px;color:#475569">Textual-only synchronized product</span>`;
  }
  }

  // Build crisp 2-pane + EMF Model Tree Inspector IDE shell
  if (!compact) {
    renderProduct(appEl, {
      familyLabel: famLabel,
      isOverride,
      features: productFeats,
      configuratorHref: `/?family=${encodeURIComponent(familyId)}&config=${encodeURIComponent(cfgId)}`,
      toolbar: toolbarModel,
      editorClass: hasGraphical && hasTextual ? "editor-split" : "editor-single",
      lspStatusText: hasTextual ? "Connecting LSP..." : "Graphical-only",
    });
  } else setShell(compact, "product", `
    <main class="ide-center">
      <div id="editor-host" class="${hasGraphical && hasTextual ? "editor-split" : "editor-single"}"></div>
      <section class="ide-bottom editor-bottom" aria-label="Diagnostics panel">
        <div class="bottom-heading">Problems (<span id="problem-count-badge">0</span>)<span id="lsp-status" hidden>${hasTextual ? "Connecting LSP..." : "Graphical-only"}</span></div>
        <div id="bottom-diags" class="bottom-content"></div>
      </section>
    </main>

    <aside class="ide-right" aria-label="Selected element properties">
      <div class="sidebar-header">
        <span>Selected Element</span>
      </div>
      <div id="semantic-summary" style="flex:1;overflow:auto;">Loading…</div>
    </aside>
  `);

  const editorHost = document.getElementById("editor-host")!;
  const bottomDiags = document.getElementById("bottom-diags")!;

  function renderSemanticStoreHtml(latest: ProductState): string {
    const alerts: string[] = [];
    if (lastMutationErrors.length) {
      alerts.push(`<div class="store-alert">VALIDATION REJECTED: ${escapeHtml(lastMutationErrors.join("; "))}</div>`);
    }
    if (latest.lastValidationErrors?.length) {
      alerts.push(`<div class="store-alert">TEXTUAL VALIDATION REJECTED: ${escapeHtml(latest.lastValidationErrors.join("; "))}</div>`);
    }

    const objById = new Map(latest.objects.map((o) => [o.id, o]));
    const classDefs = new Map<
      string,
      {
        name: string;
        attributes?: Array<{ name: string; type: string }>;
        references?: Array<{ name: string; target: string; containment?: boolean; lower?: number; upper?: number | string }>;
        supertypes?: string[];
      }
    >();
    for (const c of data.abstractModel?.classes ?? []) classDefs.set(c.name, c);

    const activeObj =
      (selectedObjectId ? objById.get(selectedObjectId) : undefined) ??
      (lastRenamedId ? objById.get(lastRenamedId) : undefined) ??
      latest.objects[0];

    let propsHtml = "";
    if (activeObj) {
      const cdef = classDefs.get(activeObj.className);
      const attrDefs = cdef?.attributes ?? Object.keys(activeObj.attrs).map((name) => ({ name, type: "String" }));
      const refDefs = (cdef?.references ?? []).filter((r) => !r.containment);
      const nodeDesc = latest.sprottyDescriptor?.nodes.find((n) => n.domain_class === activeObj.className);

      const attrRows = attrDefs
        .map((ad) => {
          const val = activeObj.attrs[ad.name];
          const isLabelEditable = Boolean(nodeDesc?.capabilities.edit_label && nodeDesc.label_attribute === ad.name);
          const edited = lastRenamedId === activeObj.id && ad.name === nodeDesc?.label_attribute;
          const fieldId = `prop-${activeObj.id}-${ad.name}`;
          let controlHtml = "";
          if (ad.type === "Boolean") {
            controlHtml = `<input id="${escapeHtml(fieldId)}" type="checkbox" class="prop-check" data-prop-attr="${escapeHtml(ad.name)}" ${
              val ? "checked" : ""
            } ${isLabelEditable ? "" : "disabled"} />`;
          } else if (ad.type === "Int") {
            controlHtml = `<input id="${escapeHtml(fieldId)}" type="number" class="prop-input" data-prop-obj="${escapeHtml(
              activeObj.id
            )}" data-prop-attr="${escapeHtml(ad.name)}" value="${escapeHtml(val !== undefined ? String(val) : "")}" ${
              isLabelEditable ? "" : "readonly"
            } />`;
          } else {
            controlHtml = `<input id="${escapeHtml(fieldId)}" type="text" class="prop-input" data-prop-obj="${escapeHtml(
              activeObj.id
            )}" data-prop-attr="${escapeHtml(ad.name)}" value="${escapeHtml(val !== undefined ? String(val) : "")}" ${
              isLabelEditable ? "" : "readonly"
            } />`;
          }
          return `<div class="prop-field ${edited ? "prop-edited" : ""}"><label class="prop-label" for="${escapeHtml(
            fieldId
          )}">${escapeHtml(ad.name)}</label>${controlHtml}</div>`;
        })
        .join("");

      const nameOfObj = (o: SemanticObject | undefined, fallback: string) =>
        o ? String(o.attrs.name ?? o.id) : fallback;
      const directRefRows = refDefs
        .map((rd) => {
          const targets = refTargets(activeObj.refs[rd.name]);
          const many = isManyUpper(rd.upper) || Array.isArray(activeObj.refs[rd.name]);
          const fieldId = `prop-ref-${activeObj.id}-${rd.name}`;
          // Editing goes through the reference-edge tools of a mapping drawing this reference, if any.
          const mapping = refEdgeDescs.find(
            (r) => r.reference === rd.name && conformsTo(classDefs, activeObj.className, r.domain_class)
          );
          const canConnect = Boolean(mapping?.capabilities.connect);
          const canDisconnect = Boolean(mapping?.capabilities.disconnect);
          const tgtNodeCls = mapping
            ? (latest.sprottyDescriptor?.nodes.find((n) => n.id === mapping.target_node)?.domain_class ?? rd.target)
            : rd.target;
          const candidates = latest.objects.filter(
            (o) => conformsTo(classDefs, o.className, rd.target) && conformsTo(classDefs, o.className, tgtNodeCls)
          );
          const refAttrs = mapping
            ? `data-ref-mapping="${escapeHtml(mapping.id)}" data-ref-owner="${escapeHtml(activeObj.id)}"`
            : "";
          const label = `<label class="prop-label" for="${escapeHtml(fieldId)}">${escapeHtml(rd.name)}${
            many ? ` <span class="ref-mult">[${escapeHtml(String(rd.lower ?? 0))}..${escapeHtml(String(rd.upper ?? "1"))}]</span>` : ""
          }</label>`;
          if (!many) {
            const curId = targets[0];
            const opts =
              (curId ? "" : `<option value="" selected></option>`) +
              candidates
                .map(
                  (c) =>
                    `<option value="${escapeHtml(c.id)}" ${c.id === curId ? "selected" : ""}>${escapeHtml(
                      String(c.attrs.name ?? c.id)
                    )}</option>`
                )
                .join("");
            return `<div class="prop-field">${label}<select id="${escapeHtml(fieldId)}" class="prop-select" ${
              canConnect ? `data-ref-picker="1" ${refAttrs}` : "disabled"
            }>${opts}</select></div>`;
          }
          const chips = targets
            .map((tid) => {
              const tname = nameOfObj(objById.get(tid), tid);
              const removeBtn = canDisconnect
                ? `<button type="button" class="ref-chip-remove" data-ref-remove="${escapeHtml(tid)}" ${refAttrs} aria-label="Remove ${escapeHtml(
                    tname
                  )}" title="Disconnect">×</button>`
                : "";
              return `<span class="ref-chip" data-ref-target="${escapeHtml(tid)}"><button type="button" class="ref-chip-name" data-select-obj="${escapeHtml(
                tid
              )}">${escapeHtml(tname)}</button>${removeBtn}</span>`;
            })
            .join("");
          const addable = candidates.filter((c) => !targets.includes(c.id));
          const adder =
            canConnect && addable.length > 0
              ? `<div class="ref-add-row"><select id="${escapeHtml(fieldId)}" class="prop-select">${addable
                  .map((c) => `<option value="${escapeHtml(c.id)}">${escapeHtml(String(c.attrs.name ?? c.id))}</option>`)
                  .join("")}</select><button type="button" class="ide-btn ref-add-btn" data-ref-add="${escapeHtml(
                  fieldId
                )}" ${refAttrs}>Add</button></div>`
              : "";
          return `<div class="prop-field">${label}<div class="ref-chips" id="${escapeHtml(fieldId)}-list">${
            chips || `<span class="ref-empty">none</span>`
          }</div>${adder}</div>`;
        })
        .join("");

      const outgoing = latest.objects.filter(
        (o) => o.id !== activeObj.id && Object.values(o.refs).some((v) => refTargets(v).includes(activeObj.id))
      );
      // Objects referencing the selected one, labeled by the meta-model reference (Class.reference)
      const relRows = outgoing
        .flatMap((rel) =>
          Object.entries(rel.refs)
            .filter(([, v]) => refTargets(v).includes(activeObj.id))
            .map(([refName]) => {
              const otherRefs = Object.values(rel.refs)
                .flatMap((v) => refTargets(v))
                .filter((v) => v !== activeObj.id)
                .map((v) => {
                  const tgt = objById.get(v);
                  return tgt?.attrs?.name ? `${escapeHtml(String(tgt.attrs.name))}` : escapeHtml(v);
                })
                .join(", ");
              return `<div class="prop-field"><span class="prop-label">${escapeHtml(`${rel.className}.${refName}`)}</span><button type="button" class="prop-link-box" data-select-obj="${escapeHtml(rel.id)}"><span>${escapeHtml(
                rel.id
              )}${otherRefs ? ` → ${otherRefs}` : ""}</span></button></div>`;
            })
        )
        .join("");
      const relSection = relRows ? `<div class="prop-group-heading">Referenced by</div>${relRows}` : "";

      propsHtml = `
        <div class="props-section">
          <div class="prop-field">
            <span class="prop-label">ID</span>
            <div class="prop-readonly-box">${escapeHtml(activeObj.id)}</div>
          </div>
          ${attrRows}
          ${directRefRows}
          ${relSection}
        </div>`;
    } else {
      propsHtml = `<div class="props-section" style="color:#64748b;font-size:11px">Select an element in the diagram to edit its properties.</div>`;
    }

    // Hidden machine-readable store reflection keeps automated E2E store assertions intact without cluttering the UI
    const hiddenStore = `<span hidden>${escapeHtml(JSON.stringify(latest.objects))}</span>`;

    return `
      ${alerts.length ? `<div class="props-section">${alerts.join("")}</div>` : ""}
      ${propsHtml}
      ${hiddenStore}
    `;
  }

  function wirePropertyInputs() {
    const sumEl = document.getElementById("semantic-summary");
    if (!sumEl) return;
    sumEl.querySelectorAll<HTMLElement>("[data-select-obj]").forEach((el) => {
      el.addEventListener("click", () => selectObject(el.dataset.selectObj!));
    });
    sumEl.querySelectorAll<HTMLSelectElement>("select[data-ref-picker]").forEach((sel) => {
      sel.addEventListener("change", () => {
        if (!sel.value) return;
        postGraphical("connect-reference", {
          mappingId: sel.dataset.refMapping,
          sourceId: sel.dataset.refOwner,
          targetId: sel.value,
        });
      });
    });
    sumEl.querySelectorAll<HTMLButtonElement>("button[data-ref-add]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sel = document.getElementById(btn.dataset.refAdd!) as HTMLSelectElement | null;
        if (!sel?.value) return;
        postGraphical("connect-reference", {
          mappingId: btn.dataset.refMapping,
          sourceId: btn.dataset.refOwner,
          targetId: sel.value,
        });
      });
    });
    sumEl.querySelectorAll<HTMLButtonElement>("button[data-ref-remove]").forEach((btn) => {
      btn.addEventListener("click", () =>
        postGraphical("disconnect-reference", {
          mappingId: btn.dataset.refMapping,
          sourceId: btn.dataset.refOwner,
          targetId: btn.dataset.refRemove,
        })
      );
    });
    sumEl.querySelectorAll<HTMLInputElement>("input.prop-input:not([readonly])").forEach((inp) => {
      const commit = async () => {
        const oid = inp.dataset.propObj;
        const val = inp.value;
        if (!oid || !val.trim()) return;
        const cur = latestState?.objects.find((o) => o.id === oid);
        const attr = inp.dataset.propAttr;
        if (cur && attr && String(cur.attrs[attr] ?? "") === val) return;
        await postGraphical("rename-node", { id: oid, name: val });
      };
      inp.addEventListener("keydown", (ke) => {
        if (ke.key === "Enter") inp.blur();
      });
      inp.addEventListener("blur", commit);
    });
  }

  /** The "Selected Element" panel: vanilla HTML in compact mode, the Astryx inspector otherwise. */
  function showInspector(latest: ProductState) {
    if (compact) {
      const sumEl = document.getElementById("semantic-summary");
      if (sumEl) {
        sumEl.innerHTML = renderSemanticStoreHtml(latest);
        wirePropertyInputs();
      }
      return;
    }
    setInspector(inspectorModel(latest));
  }

  /** The same content as renderSemanticStoreHtml, as data for runtime/react/product.tsx. */
  function inspectorModel(latest: ProductState): InspectorModel {
    const alerts: string[] = [];
    if (lastMutationErrors.length) alerts.push(`VALIDATION REJECTED: ${lastMutationErrors.join("; ")}`);
    if (latest.lastValidationErrors?.length) alerts.push(`TEXTUAL VALIDATION REJECTED: ${latest.lastValidationErrors.join("; ")}`);
    const objById = new Map(latest.objects.map((o) => [o.id, o]));
    const classDefs = new Map<
      string,
      {
        name: string;
        attributes?: Array<{ name: string; type: string }>;
        references?: Array<{ name: string; target: string; containment?: boolean; lower?: number; upper?: number | string }>;
        supertypes?: string[];
      }
    >();
    for (const c of data.abstractModel?.classes ?? []) classDefs.set(c.name, c);
    const activeObj =
      (selectedObjectId ? objById.get(selectedObjectId) : undefined) ??
      (lastRenamedId ? objById.get(lastRenamedId) : undefined) ??
      latest.objects[0];
    const nameOf = (o: SemanticObject | undefined, fallback: string) => (o ? String(o.attrs.name ?? o.id) : fallback);
    const mappingOf = (refName: string) =>
      activeObj ? refEdgeDescs.find((r) => r.reference === refName && conformsTo(classDefs, activeObj.className, r.domain_class)) : undefined;

    let object: InspectorModel["object"];
    if (activeObj) {
      const cdef = classDefs.get(activeObj.className);
      const attrDefs = cdef?.attributes ?? Object.keys(activeObj.attrs).map((name) => ({ name, type: "String" }));
      const refDefs = (cdef?.references ?? []).filter((r) => !r.containment);
      const nodeDesc = latest.sprottyDescriptor?.nodes.find((n) => n.domain_class === activeObj.className);
      const attrs = attrDefs.map((ad) => {
        const v = activeObj.attrs[ad.name];
        return {
          fieldId: `prop-${activeObj.id}-${ad.name}`,
          name: ad.name,
          type: ad.type,
          value: v === undefined || v === null ? undefined : typeof v === "boolean" || typeof v === "number" ? v : String(v),
          editable: Boolean(nodeDesc?.capabilities.edit_label && nodeDesc.label_attribute === ad.name),
          edited: lastRenamedId === activeObj.id && ad.name === nodeDesc?.label_attribute,
        };
      });
      const refs = refDefs.map((rd): InspectorModel["object"] extends infer O ? O extends { refs: (infer R)[] } ? R : never : never => {
        const targets = refTargets(activeObj.refs[rd.name]);
        const many = isManyUpper(rd.upper) || Array.isArray(activeObj.refs[rd.name]);
        const fieldId = `prop-ref-${activeObj.id}-${rd.name}`;
        const mapping = mappingOf(rd.name);
        const tgtNodeCls = mapping
          ? (latest.sprottyDescriptor?.nodes.find((n) => n.id === mapping.target_node)?.domain_class ?? rd.target)
          : rd.target;
        const candidates = latest.objects.filter(
          (o) => conformsTo(classDefs, o.className, rd.target) && conformsTo(classDefs, o.className, tgtNodeCls)
        );
        const option = (o: SemanticObject) => ({ value: o.id, label: String(o.attrs.name ?? o.id) });
        if (!many) {
          return {
            kind: "single",
            fieldId,
            name: rd.name,
            current: targets[0],
            options: candidates.map(option),
            canConnect: Boolean(mapping?.capabilities.connect),
          };
        }
        return {
          kind: "many",
          fieldId,
          name: rd.name,
          mult: `${rd.lower ?? 0}..${rd.upper ?? "1"}`,
          chips: targets.map((tid) => ({ id: tid, name: nameOf(objById.get(tid), tid) })),
          canDisconnect: Boolean(mapping?.capabilities.disconnect),
          addable: candidates.filter((c) => !targets.includes(c.id)).map(option),
          canConnect: Boolean(mapping?.capabilities.connect),
        };
      });
      const referencedBy = latest.objects
        .filter((o) => o.id !== activeObj.id && Object.values(o.refs).some((v) => refTargets(v).includes(activeObj.id)))
        .flatMap((rel) =>
          Object.entries(rel.refs)
            .filter(([, v]) => refTargets(v).includes(activeObj.id))
            .map(([refName]) => {
              const others = Object.values(rel.refs)
                .flatMap((v) => refTargets(v))
                .filter((v) => v !== activeObj.id)
                .map((v) => {
                  const tgt = objById.get(v);
                  return tgt?.attrs?.name ? String(tgt.attrs.name) : v;
                })
                .join(", ");
              return { label: `${rel.className}.${refName}`, objId: rel.id, text: `${rel.id}${others ? ` → ${others}` : ""}` };
            })
        );
      object = { id: activeObj.id, attrs, refs, referencedBy };
    }
    return {
      alerts,
      object,
      storeJson: JSON.stringify(latest.objects),
      onSelect: (id) => selectObject(id),
      onCommit: (attr, value) => {
        if (!activeObj || !value.trim()) return;
        const cur = latestState?.objects.find((o) => o.id === activeObj.id);
        if (cur && String(cur.attrs[attr] ?? "") === value) return;
        void postGraphical("rename-node", { id: activeObj.id, name: value });
      },
      onConnect: (refName, targetId) => {
        const mapping = mappingOf(refName);
        if (!mapping || !activeObj || !targetId) return;
        void postGraphical("connect-reference", { mappingId: mapping.id, sourceId: activeObj.id, targetId });
      },
      onDisconnect: (refName, targetId) => {
        const mapping = mappingOf(refName);
        if (!mapping || !activeObj) return;
        void postGraphical("disconnect-reference", { mappingId: mapping.id, sourceId: activeObj.id, targetId });
      },
    };
  }

  function setRefToolHint(text: string) {
    const hint = document.getElementById("palette-ref-hint");
    if (hint) {
      hint.textContent = text;
      hint.hidden = !text;
    }
  }

  function selectObject(id: string) {
    if (pendingEdgeTool) {
      const edgeDesc = ((data.sprottyDescriptor?.edges ?? []) as SprottyEdgeDesc[]).find(
        (e) => e.id === pendingEdgeTool!.edgeTypeId
      );
      if (!pendingEdgeTool.sourceId) {
        pendingEdgeTool.sourceId = id;
        setRefToolHint(`${edgeDesc?.domain_class ?? "Edge"}: click the target node`);
      } else {
        const { edgeTypeId, sourceId } = pendingEdgeTool;
        pendingEdgeTool = null;
        setRefToolHint("");
        // Ask for each value the create tool reads from the user; cancelling aborts the creation.
        void (async () => {
          const inputs: Record<string, string> = {};
          for (const inp of edgeDesc?.create_inputs ?? []) {
            const question = `${edgeDesc!.domain_class}.${inp.feature}:`;
            const value = compact ? prompt(question) : await askText(question);
            if (value === null) return;
            inputs[inp.feature] = value;
          }
          await postGraphical("create-edge", { edgeTypeId, sourceId, targetId: id, inputs });
        })();
        return;
      }
    }
    if (pendingRefTool) {
      if (!pendingRefTool.sourceId) {
        pendingRefTool.sourceId = id;
        setRefToolHint(`${pendingRefTool.tool === "connect" ? "Connect" : "Disconnect"}: click the target node`);
      } else {
        const { tool, mappingId, sourceId } = pendingRefTool;
        pendingRefTool = null;
        setRefToolHint("");
        void postGraphical(`${tool}-reference`, { mappingId, sourceId, targetId: id });
        return;
      }
    }
    selectedObjectId = id;
    if (latestState) {
      showInspector(latestState);
      if (modelSource && lastGraphModel) {
        modelSource.setModel(lastGraphModel);
      }
    }
  }

  let lastGraphModel: SModelRoot | null = null;
  /** Interactive view: the Astryx owner pickers of the fragment documents (compact: native selects). */
  const ownerPickers = new Map<string, { ownerCls: string; value: string; options: { value: string; label: string }[]; render: () => void }>();

  async function refreshStore(): Promise<ProductState> {
    const r = await fetch(`/api/product/${familyId}/${cfgId}`);
    const latest = (await r.json()) as ProductState;
    latestState = latest;
    if (modelSource && latest.sprottyDescriptor) {
      const hierarchy = new Map<string, { supertypes?: string[] }>();
      for (const c of data.abstractModel?.classes ?? []) hierarchy.set(c.name, c);
      const children: SModelChild[] = buildGraphChildren(latest.objects, latest.layout, latest.sprottyDescriptor, hierarchy);
      lastGraphModel = { id: "graph", type: "graph", children } as SModelRoot;
      await modelSource.setModel(lastGraphModel);
      const canInlineRename = latest.sprottyDescriptor.nodes.some((n) => n.capabilities.edit_label);
      const renameCb = canInlineRename
        ? (id: string, newName: string) => postGraphical("rename-node", { id, name: newName })
        : undefined;
      requestAnimationFrame(() => decorateSprottySvg(renameCb, selectedObjectId, selectObject));
      setTimeout(() => decorateSprottySvg(renameCb, selectedObjectId, selectObject), 30);
    }
    showInspector(latest);
    for (const picker of ownerPickers.values()) {
      const hierarchy = new Map<string, { supertypes?: string[] }>();
      for (const c of data.abstractModel?.classes ?? []) hierarchy.set(c.name, c);
      const owners = latest.objects.filter((o) => conformsTo(hierarchy, o.className, picker.ownerCls));
      picker.options = owners.map((o) => ({ value: o.id, label: `${String(o.attrs.name || o.id)} (${o.id})` }));
      // Like the native select: keep the chosen owner if it still exists, else the first one
      if (!owners.some((o) => o.id === picker.value)) picker.value = owners[0]?.id ?? "";
      picker.render();
    }
    document.querySelectorAll<HTMLSelectElement>("select[data-owner-class]").forEach((ownerSel) => {
      const ownerCls = ownerSel.dataset.ownerClass!;
      const curVal = ownerSel.value;
      const hierarchy = new Map<string, { supertypes?: string[] }>();
      for (const c of data.abstractModel?.classes ?? []) hierarchy.set(c.name, c);
      const owners = latest.objects.filter((o) => conformsTo(hierarchy, o.className, ownerCls));
      ownerSel.innerHTML = owners
        .map((o) => `<option value="${escapeHtml(o.id)}">${escapeHtml(String(o.attrs.name || o.id))} (${escapeHtml(o.id)})</option>`)
        .join("");
      if (curVal && owners.some((o) => o.id === curVal)) ownerSel.value = curVal;
    });
    return latest;
  }

  // Interactive view: while the diagram loads, the text pane's place already shows its skeleton
  let textPanePlaceholder: HTMLElement | null = null;
  if (!compact && hasGraphical && hasTextual) {
    textPanePlaceholder = document.createElement("div");
    textPanePlaceholder.className = "editor-pane";
    textPanePlaceholder.innerHTML = `<div class="tab-bar ax-pane-tabbar"></div><div class="ax-pane-stage" id="pane-stage-placeholder" role="tabpanel"></div>`;
  }

  if (hasGraphical) {
    const desc = data.sprottyDescriptor as { nodes: SprottyNodeDesc[]; edges: SprottyEdgeDesc[] };

    const gPane = document.createElement("div");
    gPane.className = "editor-pane";
    let clearDiagramSkeleton = () => {};
    if (compact) {
      gPane.innerHTML = `
      <div class="tab-bar" style="padding:0 8px">
        <span class="ide-tab active" style="cursor:default">Diagram</span>
      </div>
      <div id="sprotty-container" style="flex:1;position:relative;min-height:0;overflow:hidden;"></div>
    `;
      editorHost.appendChild(gPane);
    } else {
      gPane.innerHTML = `
      <div class="tab-bar ax-pane-tabbar"></div>
      <div class="ax-pane-stage" id="pane-stage-diagram" role="tabpanel" aria-label="Diagram">
        <div id="sprotty-container" style="flex:1;position:relative;min-height:0;overflow:hidden;"></div>
      </div>
    `;
      editorHost.appendChild(gPane);
      renderPaneTabs(gPane.querySelector<HTMLElement>(".ax-pane-tabbar")!, { label: "Diagram", panelId: "pane-stage-diagram" });
      clearDiagramSkeleton = mountPaneState(gPane.querySelector<HTMLElement>(".ax-pane-stage")!, { kind: "diagram" });
      if (textPanePlaceholder) {
        editorHost.appendChild(textPanePlaceholder);
        renderPaneTabs(textPanePlaceholder.querySelector<HTMLElement>(".ax-pane-tabbar")!, {
          panelId: "pane-stage-placeholder",
          label: (() => {
            const dt0 = data.integrationModel?.document_types?.[0] as DocumentTypeDesc | undefined;
            return !dt0 || dt0.is_session_document ? "model.dsl" : `${(dt0.owner_class ?? dt0.owner_type ?? "").toLowerCase()}.dsl`;
          })(),
        });
        mountPaneState(textPanePlaceholder.querySelector<HTMLElement>(".ax-pane-stage")!, { kind: "text", label: "Loading text editor" });
      }
    }

    /** Palette node tool: asks for the name, then creates the node clear of the palette. */
    async function createNodeWithName(nodeTypeId: string, cls: string) {
      const question = `New ${cls} name:`;
      const name = compact ? prompt(question) : await askText(question);
      if (!name) return;
      // Place the node clear of the palette (which overlays the diagram) and right of the drawn nodes.
      const host = document.getElementById("sprotty-container");
      const paletteEl = document.querySelector(".sprotty-palette");
      const paletteRight =
        host && paletteEl ? paletteEl.getBoundingClientRect().right - host.getBoundingClientRect().left + 24 : 0;
      const drawnRight = Math.max(
        0,
        ...((lastGraphModel?.children ?? []) as { type?: string; position?: { x: number }; size?: { width: number } }[])
          .filter((c) => c.type === "node:generic" && c.position && c.size)
          .map((c) => c.position!.x + c.size!.width + 80)
      );
      void postGraphical("create-node", { nodeTypeId, name, x: Math.round(Math.max(paletteRight, drawnRight)), y: 56 });
    }
    /** Palette edge tool: the next two node clicks give the source and the target. */
    function pickEdgeTool(edgeTypeId: string, cls: string | undefined) {
      pendingRefTool = null;
      if (pendingEdgeTool && pendingEdgeTool.edgeTypeId === edgeTypeId) {
        pendingEdgeTool = null; // clicking the active tool again cancels it
        setRefToolHint("");
        return;
      }
      pendingEdgeTool = { edgeTypeId };
      setRefToolHint(`${cls ?? "Edge"}: click the source node`);
    }
    /** Palette reference tool: the next two node clicks give the owner and the target. */
    function pickRefTool(tool: "connect" | "disconnect", mappingId: string) {
      pendingEdgeTool = null;
      if (pendingRefTool && pendingRefTool.tool === tool && pendingRefTool.mappingId === mappingId) {
        pendingRefTool = null; // clicking the active tool again cancels it
        setRefToolHint("");
        return;
      }
      pendingRefTool = { tool, mappingId };
      setRefToolHint(`${tool === "connect" ? "Connect" : "Disconnect"}: click the owner node`);
    }

    /** Idiomatic Sprotty AbstractUIExtension tool palette driven declaratively by sprottyDescriptor (GLSP-style groups). */
    class DescriptorToolPalette extends AbstractUIExtension {
      id(): string {
        return "sprotty-tool-palette";
      }
      containerClass(): string {
        return "sprotty-palette";
      }
      protected initializeContents(containerElement: HTMLElement): void {
        const creatableNodes = desc.nodes.filter((n) => n.capabilities.create);
        const creatableEdges = desc.edges.filter((e) => e.capabilities.create);
        const canDelete =
          desc.nodes.some((n) => n.capabilities.delete) || desc.edges.some((e) => e.capabilities.delete);

        if (!compact) {
          // Interactive view: Astryx buttons with Astryx tooltips; same data attributes and actions
          renderPalette(containerElement, {
            nodes: creatableNodes.map((n) => ({ id: n.id, cls: n.domain_class })),
            edges: creatableEdges.map((e) => ({ id: e.id, cls: e.domain_class })),
            refTools: refEdgeDescs.flatMap((r) =>
              (["connect", "disconnect"] as const)
                .filter((tool) => r.capabilities[tool])
                .map((tool) => ({
                  tool,
                  mappingId: r.id,
                  reference: r.reference,
                  tip: `${tool === "connect" ? "Connect" : "Disconnect"} ${r.domain_class}.${r.reference}: click the owner node, then the target node`,
                })),
            ),
            canDelete,
            onNode: (nodeTypeId, cls) => void createNodeWithName(nodeTypeId, cls),
            onEdge: (edgeTypeId, cls) => pickEdgeTool(edgeTypeId, cls),
            onRefTool: (tool, mappingId) => pickRefTool(tool, mappingId),
            onDelete: () => {
              if (selectedObjectId) void postGraphical("delete-node", { id: selectedObjectId });
            },
          });
          return;
        }

        containerElement.innerHTML = `
          <div class="palette-head">Palette</div>
          ${creatableNodes
            .map(
              (n) =>
                `<button class="palette-tool" data-pal-node="${escapeHtml(n.id)}" data-pal-cls="${escapeHtml(
                  n.domain_class
                )}"><svg width="13" height="13" viewBox="0 0 16 16" fill="#dbeafe" stroke="#2563eb" stroke-width="1.6"><rect x="1.5" y="3.5" width="13" height="9" rx="2.5"/></svg>${escapeHtml(
                  n.domain_class
                )}</button>`
            )
            .join("")}
          ${creatableEdges
            .map(
              (e) =>
                `<button class="palette-tool" data-pal-edge="${escapeHtml(e.id)}" data-pal-cls="${escapeHtml(
                  e.domain_class
                )}" title="${escapeHtml(e.domain_class)}: click the source node, then the target node"><svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="#334155" stroke-width="1.6"><path d="M2 12L13 4M9 3.5h4.5V8"/></svg>${escapeHtml(
                  e.domain_class
                )}</button>`
            )
            .join("")}
          ${refEdgeDescs
            .flatMap((r) =>
              (["connect", "disconnect"] as const)
                .filter((tool) => r.capabilities[tool])
                .map(
                  (tool) =>
                    `<button class="palette-tool" data-pal-ref-tool="${tool}" data-pal-ref-mapping="${escapeHtml(
                      r.id
                    )}" title="${tool === "connect" ? "Connect" : "Disconnect"} ${escapeHtml(
                      `${r.domain_class}.${r.reference}`
                    )}: click the owner node, then the target node"><svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="${
                      tool === "connect" ? "#334155" : "#dc2626"
                    }" stroke-width="1.6" stroke-dasharray="2.5 2"><path d="M2 12L13 4"/></svg>${
                      tool === "connect" ? "" : "− "
                    }${escapeHtml(r.reference)}</button>`
                )
            )
            .join("")}
          <div class="palette-hint" id="palette-ref-hint" hidden></div>
          ${
            canDelete
              ? `<button class="palette-tool danger" data-pal-delete="1"><svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="#dc2626" stroke-width="1.6"><path d="M4 4l8 8M12 4l-8 8"/></svg>Delete</button>`
              : ""
          }
        `;
        containerElement.querySelectorAll<HTMLButtonElement>("[data-pal-node]").forEach((btn) => {
          btn.addEventListener("click", () => void createNodeWithName(btn.dataset.palNode!, btn.dataset.palCls ?? ""));
        });
        containerElement.querySelectorAll<HTMLButtonElement>("[data-pal-edge]").forEach((btn) => {
          btn.addEventListener("click", () => pickEdgeTool(btn.dataset.palEdge!, btn.dataset.palCls));
        });
        containerElement.querySelectorAll<HTMLButtonElement>("[data-pal-ref-tool]").forEach((btn) => {
          btn.addEventListener("click", () =>
            pickRefTool(btn.dataset.palRefTool as "connect" | "disconnect", btn.dataset.palRefMapping!)
          );
        });
        containerElement.querySelector<HTMLButtonElement>("[data-pal-delete]")?.addEventListener("click", () => {
          if (selectedObjectId) postGraphical("delete-node", { id: selectedObjectId });
        });
      }
    }

    /** Native Sprotty node view rendering a Tailwind-style outer focus ring when selected. */
    class SelectableNodeView extends RectangularNodeView {
      override render(node: Readonly<SNodeImpl>, context: RenderingContext): VNode | undefined {
        const activeId = selectedObjectId ?? lastRenamedId;
        const isSel = Boolean(activeId && node.id === activeId);
        const w = Math.max(node.size.width, 0);
        const h = Math.max(node.size.height, 0);
        return svg(
          "g",
          { "class-node-selected": isSel },
          isSel
            ? svg("rect", {
                "class-sprotty-selection-ring": true,
                x: -4,
                y: -4,
                width: w + 8,
                height: h + 8,
                rx: 9.5,
                ry: 9.5,
              })
            : null,
          svg("rect", {
            "class-sprotty-node": true,
            "class-mouseover": node.hoverFeedback,
            "class-selected": node.selected || isSel,
            x: 0,
            y: 0,
            width: w,
            height: h,
            rx: 6,
            ry: 6,
          }),
          ...context.renderChildren(node)
        );
      }
    }
    decorate(injectable(), SelectableNodeView);

    /** Native Sprotty label view displaying only the semantic name while preserving exact DOM textContent. */
    class CleanLabelView extends SLabelView {
      override render(label: Readonly<SLabelImpl>, _context: RenderingContext): VNode | undefined {
        const m = label.text.match(/^(.+) (\([^)]+\))$/);
        if (m) {
          return svg(
            "text",
            { "class-sprotty-label": true, "text-anchor": "middle" },
            svg("tspan", { "class-lbl-main": true }, m[1]),
            svg("tspan", { "class-lbl-id": true }, ` ${m[2]}`)
          );
        }
        return svg("text", { "class-sprotty-label": true, "text-anchor": "middle" }, label.text);
      }
    }
    decorate(injectable(), CleanLabelView);

    /** Native Sprotty polyline edge view marking the edge of the selected object. */
    class SelectableEdgeView extends PolylineEdgeView {
      override render(edge: Readonly<SEdgeImpl>, context: RenderingContext): VNode | undefined {
        const vnode = super.render(edge, context);
        if (vnode?.data && edge.id === selectedObjectId) {
          vnode.data.class = { ...(vnode.data.class ?? {}), "edge-selected": true };
          // the same glow as the selection ring of nodes, drawn under the edge's line
          const line = (vnode.children ?? []).find(
            (c): c is VNode => typeof c === "object" && c !== null && (c as VNode).sel === "path"
          );
          const d = line?.data?.attrs?.d;
          if (d !== undefined) {
            vnode.children = [svg("path", { "class-sprotty-selection-glow": true, d: String(d) }), ...(vnode.children ?? [])];
          }
        }
        return vnode;
      }
    }
    decorate(injectable(), SelectableEdgeView);

    const container = new Container();
    loadDefaultModules(container);
    overrideViewerOptions(container, { needsClientLayout: false, needsServerLayout: false, baseDiv: "sprotty-container" });
    container.bind(TYPES.ModelSource).to(LocalModelSource).inSingletonScope();
    container.bind(DescriptorToolPalette).toSelf().inSingletonScope();
    container.bind(TYPES.IUIExtension).toService(DescriptorToolPalette);
    configureModelElement(container, "graph", SGraphImpl, SGraphView);
    configureModelElement(container, "node:generic", SNodeImpl, SelectableNodeView);
    configureModelElement(container, "edge:generic", SEdgeImpl, SelectableEdgeView);
    configureModelElement(container, "edge:reference", SEdgeImpl, PolylineEdgeView);
    configureModelElement(container, "label:edge", SLabelImpl, SLabelView);
    configureModelElement(container, "label", SLabelImpl, CleanLabelView);
    modelSource = container.get<LocalModelSource>(TYPES.ModelSource);
    const paletteExt = container.get(DescriptorToolPalette);
    try {
      await refreshStore();
    } catch (e) {
      if (compact) throw e;
      clearDiagramSkeleton();
      mountPaneState(gPane.querySelector<HTMLElement>(".ax-pane-stage")!, {
        kind: "error",
        failure: {
          title: "Diagram unavailable",
          description: "The product's model could not be loaded into the diagram.",
          detail: (e as Error).message,
          onRetry: () => location.reload(),
        },
      });
      throw e;
    }
    paletteExt.show({ id: "graph", type: "graph" } as unknown as Parameters<typeof paletteExt.show>[0]);
    clearDiagramSkeleton();
  }

  if (hasTextual) {
    const docTypes: DocumentTypeDesc[] = data.integrationModel?.document_types?.length
      ? data.integrationModel.document_types
      : [{ id: "doc_root", entry_production: data.textualModel?.entry_rule || data.abstractModel?.session_class || "Model", is_session_document: true, owner_class: data.abstractModel?.session_class }];

    const kwSet = new Set<string>();
    for (const r of (data.textualModel?.rules ?? []) as TextualRuleDesc[]) {
      for (const el of r.elements ?? []) {
        if (el.kind === "keyword" && el.value && /^[a-zA-Z_]\w*$/.test(el.value)) {
          kwSet.add(el.value);
        }
      }
    }
    const keywords = Array.from(kwSet);

    const rightCol = document.createElement("div");
    rightCol.className = "editor-pane";
    if (textPanePlaceholder) textPanePlaceholder.replaceWith(rightCol);
    else editorHost.appendChild(rightCol);

    const editorsApi: Record<string, EditorApi> = {};
    const projCallbacks: Array<() => Promise<void>> = [];
    let connectedCount = 0;

    for (const dt of docTypes) {
      const dtId = dt.id;
      const ownerCls = dt.owner_class ?? dt.owner_type ?? "";
      const tabName = dt.is_session_document ? "model.dsl" : `${ownerCls.toLowerCase()}.dsl`;

      const tWrap = document.createElement("div");
      tWrap.style.display = "flex";
      tWrap.style.flexDirection = "column";
      tWrap.style.flex = "1";
      tWrap.style.minHeight = "0";
      let clearTextSkeleton = () => {};
      if (compact) {
        tWrap.innerHTML = `
        <div class="tab-bar" style="padding:0 8px;justify-content:space-between;">
          <span class="ide-tab active" style="cursor:default">${escapeHtml(tabName)}</span>
          ${!dt.is_session_document ? `<label style="font-size:11px;color:var(--ink-secondary);display:inline-flex;align-items:center;gap:4px;align-self:center;">Owner: <select id="fragment-owner-select-${escapeHtml(dtId)}" class="ide-select" data-owner-class="${escapeHtml(ownerCls)}"></select></label>` : ""}
        </div>
        <div id="monaco-container-${escapeHtml(dtId)}" style="flex:1;min-height:110px;position:relative;overflow:hidden;"></div>
      `;
        rightCol.appendChild(tWrap);
      } else {
        // Interactive view: Astryx tab strip (and owner Selector); a skeleton until the language server answers
        tWrap.innerHTML = `
        <div class="tab-bar ax-pane-tabbar"></div>
        <div class="ax-pane-stage" id="pane-stage-${escapeHtml(dtId)}" role="tabpanel" aria-label="${escapeHtml(tabName)}">
          <div id="monaco-container-${escapeHtml(dtId)}" style="flex:1;min-height:110px;position:relative;overflow:hidden;"></div>
        </div>
      `;
        rightCol.appendChild(tWrap);
        const tabsEl = tWrap.querySelector<HTMLElement>(".ax-pane-tabbar")!;
        const tabs: PaneTabsModel = { label: tabName, panelId: `pane-stage-${dtId}` };
        if (!dt.is_session_document) {
          const picker = {
            ownerCls,
            value: "",
            options: [] as { value: string; label: string }[],
            render: () =>
              renderPaneTabs(tabsEl, {
                ...tabs,
                owner: {
                  id: `fragment-owner-select-${dtId}`,
                  value: picker.value,
                  options: picker.options,
                  onChange: (v) => {
                    picker.value = v;
                    picker.render();
                    void editorsApi[dtId]?.switchOwner(v);
                  },
                },
              }),
          };
          ownerPickers.set(dtId, picker);
          picker.render();
        } else renderPaneTabs(tabsEl, tabs);
        clearTextSkeleton = mountPaneState(tWrap.querySelector<HTMLElement>(".ax-pane-stage")!, {
          kind: "text",
          label: `Loading ${tabName}`,
        });
      }

      const diagLine = document.createElement("div");
      diagLine.id = `lsp-diagnostics-${dtId}`;
      diagLine.className = "problem-row";
      diagLine.textContent = "";
      diagLine.hidden = true;
      bottomDiags.appendChild(diagLine);

      const langId = `${familyId}-${cfgId}-${dtId}`;
      monaco.languages.register({ id: langId, extensions: [".dsl"] });
      monaco.languages.setMonarchTokensProvider(langId, {
        keywords,
        tokenizer: {
          root: [
            [/"([^"\\]|\\.)*"/, "string"],
            [/->|=>|;|:/, "delimiter"],
            [/\b\d+\b/, "number"],
            [
              /[a-zA-Z_][\w_]*/,
              {
                cases: {
                  "@keywords": "keyword",
                  "@default": "identifier",
                },
              },
            ],
          ],
        },
      });

      let activeOwnerId = "";
      let docUri = `inmemory:///${familyId}/${cfgId}/${dtId}_model.dsl`;
      let model = monaco.editor.createModel("", langId, monaco.Uri.parse(docUri));
      const editor = monaco.editor.create(document.getElementById(`monaco-container-${dtId}`)!, {
        model,
        automaticLayout: true,
        minimap: { enabled: false },
        fontSize: 12,
        lineHeight: compact ? 22 : 21,
        padding: { top: 14, bottom: 10 },
        scrollBeyondLastLine: false,
        renderLineHighlight: "gutter",
        overviewRulerLanes: 0,
        // Hover, suggestion and parameter widgets escape the pane's overflow clipping (Ctrl+Space, problem hovers)
        fixedOverflowWidgets: true,
        hover: { above: false },
        // Proposals come from the product grammar only (no words of the document mixed in)
        wordBasedSuggestions: "off",
      });

      const wsProto = location.protocol === "https:" ? "wss:" : "ws:";
      const ws = new WebSocket(`${wsProto}//${location.host}/lsp?family=${encodeURIComponent(familyId)}&cfg=${encodeURIComponent(cfgId)}&docType=${encodeURIComponent(dtId)}`);
      let reqId = 1;
      let docVersion = 1;
      let suppressProjection = false;
      const pending = new Map<number, (r: unknown) => void>();

      const sendReq = (method: string, params: unknown): Promise<unknown> => {
        const id = reqId++;
        return new Promise((resolve) => {
          pending.set(id, resolve);
          ws.send(JSON.stringify({ jsonrpc: "2.0", id, method, params }));
        });
      };
      const sendNotif = (method: string, params: unknown) => {
        ws.send(JSON.stringify({ jsonrpc: "2.0", method, params }));
      };

      // Content assist (Ctrl+Space and while typing) from the product's Langium language server
      completionProviders.get(langId)?.dispose();
      completionProviders.set(
        langId,
        monaco.languages.registerCompletionItemProvider(langId, {
          triggerCharacters: [".", ":", "(", "\""],
          provideCompletionItems: async (m, position) => {
            if (ws.readyState !== WebSocket.OPEN) return { suggestions: [] };
            const result = (await sendReq("textDocument/completion", {
              textDocument: { uri: m.uri.toString() },
              position: { line: position.lineNumber - 1, character: position.column - 1 },
            })) as LspCompletionList | LspCompletionItem[] | null;
            const items = Array.isArray(result) ? result : result?.items ?? [];
            const word = m.getWordUntilPosition(position);
            const wordRange = new monaco.Range(position.lineNumber, word.startColumn, position.lineNumber, word.endColumn);
            return {
              incomplete: !Array.isArray(result) && Boolean(result?.isIncomplete),
              suggestions: items.map((it) => lspToMonacoCompletion(it, wordRange)),
            };
          },
        })
      );

      const attachModelListener = (m: monaco.editor.ITextModel) => {
        m.onDidChangeContent(() => {
          if (suppressProjection) return;
          userTextEdits++;
          docVersion++;
          sendNotif("textDocument/didChange", {
            textDocument: { uri: m.uri.toString(), version: docVersion },
            contentChanges: [{ text: m.getValue() }],
          });
        });
      };
      attachModelListener(model);

      const switchOwner = async (newOwnerId: string) => {
        activeOwnerId = newOwnerId;
        const newUri = newOwnerId
          ? `inmemory:///${familyId}/${cfgId}/owner_${newOwnerId}.dsl`
          : `inmemory:///${familyId}/${cfgId}/${dtId}_model.dsl`;
        if (newUri === docUri) return;
        docUri = newUri;
        const r = await fetch(`/api/product/${familyId}/${cfgId}/textual-projection?ownerId=${encodeURIComponent(newOwnerId)}`);
        const { text } = await r.json();
        const existingModel = monaco.editor.getModel(monaco.Uri.parse(newUri));
        if (existingModel) {
          model = existingModel;
          editor.setModel(model);
        } else {
          model = monaco.editor.createModel(text, langId, monaco.Uri.parse(newUri));
          attachModelListener(model);
          editor.setModel(model);
          docVersion = 1;
          sendNotif("textDocument/didOpen", {
            textDocument: { uri: newUri, languageId: langId, version: docVersion, text },
          });
        }
      };

      const ownerSel = compact ? (document.getElementById(`fragment-owner-select-${dtId}`) as HTMLSelectElement | null) : null;
      if (ownerSel) {
        ownerSel.addEventListener("change", () => switchOwner(ownerSel.value));
      }
      /** The chosen owner of a fragment document (native select in the compact view, Astryx Selector otherwise). */
      const ownerValue = () =>
        compact
          ? ((document.getElementById(`fragment-owner-select-${dtId}`) as HTMLSelectElement | null)?.value ?? "")
          : (ownerPickers.get(dtId)?.value ?? "");

      projCallbacks.push(async () => {
        if (!dt.is_session_document) {
          const v = ownerValue();
          if (v && !activeOwnerId) {
            await switchOwner(v);
          }
          return;
        }
        // Reproject when the text shows objects the diagram also edits: a rule constructs a class with a
        // node, or a textual reference names objects of such a class (a graphical rename changes its spelling)
        const nodeClasses = new Set(((data.sprottyDescriptor?.nodes ?? []) as SprottyNodeDesc[]).map((n) => n.domain_class));
        const hasOverlappingRule = ((data.textualModel?.rules ?? []) as TextualRuleDesc[]).some(
          (r) => (r.constructs_class && nodeClasses.has(r.constructs_class)) ||
            (r.elements ?? []).some((el) => el.kind === "cross_ref" && !!el.target_class && nodeClasses.has(el.target_class))
        );
        if (!hasOverlappingRule) return;
        if (!textCleanBeforeEdit) return;
        if (userTextEdits !== userTextEditsAtGraphicalEdit) return;
        const r = await fetch(`/api/product/${familyId}/${cfgId}/textual-projection`);
        const { text } = await r.json();
        // Never overwrite a text edit made since the graphical edit began
        if (userTextEdits !== userTextEditsAtGraphicalEdit) return;
        if (text !== model.getValue()) {
          suppressProjection = true;
          model.setValue(text);
          suppressProjection = false;
          docVersion++;
          sendNotif("textDocument/didChange", {
            textDocument: { uri: model.uri.toString(), version: docVersion },
            contentChanges: [{ text }],
          });
        }
      });

      ws.addEventListener("open", async () => {
        await sendReq("initialize", {
          processId: null,
          rootUri: null,
          capabilities: { textDocument: { publishDiagnostics: {}, completion: {} } },
        });
        sendNotif("initialized", {});
        sendNotif("textDocument/didOpen", {
          textDocument: { uri: docUri, languageId: langId, version: docVersion, text: model.getValue() },
        });
        clearTextSkeleton();
        connectedCount++;
        if (connectedCount === docTypes.length) {
          const statusEl = document.getElementById("lsp-status")!;
          statusEl.textContent = "LSP Connected";
          statusEl.classList.add("connected");
        }
      });

      if (!compact) {
        // The language server could not be reached: the pane says so instead of a skeleton forever
        let opened = false;
        ws.addEventListener("open", () => (opened = true));
        const failed = (why: string) => {
          if (opened) return;
          opened = true;
          clearTextSkeleton();
          clearTextSkeleton = mountPaneState(tWrap.querySelector<HTMLElement>(".ax-pane-stage")!, {
            kind: "error",
            failure: {
              title: "Language server unavailable",
              description: `The text editor of ${tabName} needs the workbench's language server.`,
              detail: why,
              onRetry: () => location.reload(),
            },
          });
        };
        ws.addEventListener("error", () => failed("The WebSocket connection to /lsp failed."));
        ws.addEventListener("close", (ev) => failed(`The WebSocket connection to /lsp closed (code ${ev.code}).`));
      }

      ws.addEventListener("message", async (ev) => {
        const msg = JSON.parse(ev.data);
        if (msg.id && pending.has(msg.id)) {
          const fn = pending.get(msg.id)!;
          pending.delete(msg.id);
          fn(msg.result);
        } else if (msg.method === "textDocument/publishDiagnostics") {
          const diags = (msg.params.diagnostics || []) as LspDiagnostic[];
          monaco.editor.setModelMarkers(
            model,
            "langium",
            diags.map((d) => ({
              severity: d.severity === 1 ? monaco.MarkerSeverity.Error : monaco.MarkerSeverity.Warning,
              message: d.message,
              startLineNumber: (d.range?.start?.line ?? 0) + 1,
              startColumn: (d.range?.start?.character ?? 0) + 1,
              endLineNumber: (d.range?.end?.line ?? 0) + 1,
              endColumn: (d.range?.end?.character ?? 0) + 1,
            }))
          );
          const diagEl = document.getElementById(`lsp-diagnostics-${dtId}`)!;
          const badge = document.getElementById("problem-count-badge");
          if (diags.length === 0) {
            diagEl.className = "problem-row diag-bar-ok";
            diagEl.textContent = "";
            diagEl.hidden = true;
            if (badge) badge.textContent = "0";
          } else {
            diagEl.className = "problem-row diag-bar-err";
            diagEl.hidden = false;
            diagEl.textContent = `✕ Diagnostics (${diags.length}): ` + diags.map((d) => d.message).join(" | ");
            if (badge) badge.textContent = String(diags.length);
          }
          await refreshStore();
        }
      });

      editorsApi[dtId] = {
        setText: (txt: string) => model.setValue(txt),
        getText: () => model.getValue(),
        getMarkers: () => monaco.editor.getModelMarkers({ resource: model.uri }),
        switchOwner,
      };
    }

    textCleanFn = () => !monaco.editor.getModelMarkers({}).some((m) => m.severity === monaco.MarkerSeverity.Error);
    syncProjectionFn = async () => {
      await refreshStore();
      for (const cb of projCallbacks) await cb();
    };

    const primaryApi = editorsApi[docTypes[0].id];
    window.__workbench = {
      ...primaryApi,
      editors: editorsApi,
      refreshStore,
    };
  } else {
    bottomDiags.innerHTML = "";
    window.__workbench = { refreshStore };
  }
}

const pm = location.pathname.match(/^\/product\/([^/]+)\/([^/]+)$/);
if (pm) {
  renderProductWorkbench(pm[1], pm[2]);
} else {
  renderEngineeringUI();
}
