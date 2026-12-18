/**
 * Class diagram of an Ecore metamodel (its XMI), drawn in the style of the counterexample object
 * diagram (black ink on white boxes, ELK layered layout with orthogonal routes):
 *
 * - EClass: name in bold; abstract classes in italics with «abstract», interfaces with «interface»;
 *   an attribute compartment (`/name : Type [l..u] = default {id, readOnly}`, `/` for derived) and an
 *   operation compartment (`name(p : T [l..u]) : R [l..u]`);
 * - EEnum: «enumeration» with its literals; EDataType: «datatype» with its instance class;
 * - generalization: line to the supertype with a hollow triangle at the supertype;
 * - reference: open arrow at the target, labelled `name [l..u]` near the target; containment adds
 *   a filled diamond at the container; an eOpposite pair is one line with a label at each end and no
 *   arrowheads (a diamond at the container end if one side is a containment);
 * - classifiers of other files (supertypes, reference targets) as dashed boxes naming their file.
 * Multiplicities: [1], [0..1], [0..*], [1..*], [l..u]; upper -1 is *, -2 is ? (unspecified).
 */
import { useEffect, useMemo, useState } from "react";
import ELK, { type ElkExtendedEdge, type ElkNode } from "elkjs/lib/elk.bundled.js";
import { Banner } from "@astryxdesign/core/Banner";
import { Skeleton } from "@astryxdesign/core/Skeleton";

/* ───────── model ───────── */

interface TypeRef {
  name: string;
  /** id of a classifier of this file, if local */
  local?: string;
  /** file or package URI of a classifier of another file */
  external?: string;
  builtin?: boolean;
  generic?: boolean;
}

interface MmAttribute {
  name: string;
  type: TypeRef | null;
  lower: number;
  upper: number;
  id: boolean;
  derived: boolean;
  readOnly: boolean;
  transient: boolean;
  defaultValue?: string;
}

interface MmReference {
  name: string;
  type: TypeRef | null;
  lower: number;
  upper: number;
  containment: boolean;
  derived: boolean;
  readOnly: boolean;
  /** "Class/feature" path of the opposite, if any */
  opposite?: string;
}

interface MmOperation {
  name: string;
  type: TypeRef | null;
  lower: number;
  upper: number;
  params: { name: string; type: TypeRef | null; lower: number; upper: number }[];
}

interface MmClassifier {
  id: string; // package path + name, e.g. "core/State"
  name: string;
  pkg: string;
  kind: "class" | "enum" | "datatype";
  abstract: boolean;
  interface: boolean;
  superTypes: TypeRef[];
  attributes: MmAttribute[];
  references: MmReference[];
  operations: MmOperation[];
  literals: { name: string; value?: string }[];
  instanceClass?: string;
}

export interface Metamodel {
  packages: string[];
  classifiers: MmClassifier[];
}

const XSI = "http://www.w3.org/2001/XMLSchema-instance";
const ECORE_NS_URI = "http://www.eclipse.org/emf/2002/Ecore";

function xsiType(el: Element): string {
  return (el.getAttributeNS(XSI, "type") || el.getAttribute("xsi:type") || "").replace(/^.*:/, "");
}

function childrenNamed(el: Element, name: string): Element[] {
  return Array.from(el.children).filter((c) => c.localName === name);
}

function num(el: Element, attr: string, dflt: number): number {
  const v = el.getAttribute(attr);
  return v === null || v === "" ? dflt : Number(v);
}

function bool(el: Element, attr: string, dflt = false): boolean {
  const v = el.getAttribute(attr);
  return v === null ? dflt : v === "true";
}

/** Parses an Ecore type reference such as `#//State`, `#//core/State`, `base.ecore#//State`,
 * `ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString`. */
function parseRef(raw: string | null): TypeRef | null {
  if (!raw) return null;
  const token = raw.trim().split(/\s+/).pop()!;
  const hash = token.indexOf("#");
  const file = hash >= 0 ? token.slice(0, hash) : "";
  const frag = (hash >= 0 ? token.slice(hash + 1) : token).replace(/^\/\//, "").replace(/^\//, "");
  const name = frag.split("/").pop() || frag;
  if (file === ECORE_NS_URI || file.endsWith("Ecore.ecore") || file === "http://www.eclipse.org/emf/2002/Ecore") {
    return { name, builtin: true };
  }
  if (!file) return { name, local: frag };
  return { name, external: file };
}

function typeOf(el: Element): TypeRef | null {
  const direct = parseRef(el.getAttribute("eType"));
  if (direct) return direct;
  const g = childrenNamed(el, "eGenericType")[0];
  if (!g) return null;
  const r = parseRef(g.getAttribute("eClassifier"));
  if (r && childrenNamed(g, "eTypeArguments").length) r.generic = true;
  return r;
}

/** Parses Ecore XMI (one EPackage, or an xmi:XMI holding several) with its subpackages. */
export function parseEcore(xmi: string): Metamodel {
  const doc = new DOMParser().parseFromString(xmi, "application/xml");
  const err = doc.getElementsByTagName("parsererror")[0];
  if (err) throw new Error(`The XMI is not well-formed: ${err.textContent?.trim().split("\n")[0] ?? ""}`);
  const root = doc.documentElement;
  const tops = root.localName === "EPackage" ? [root] : Array.from(root.children).filter((c) => c.localName === "EPackage");
  if (!tops.length) throw new Error("No EPackage in this file");
  const mm: Metamodel = { packages: [], classifiers: [] };

  const visit = (pkgEl: Element, path: string[]) => {
    const pkgName = pkgEl.getAttribute("name") ?? "";
    mm.packages.push([...path, pkgName].join("."));
    for (const c of childrenNamed(pkgEl, "eClassifiers")) {
      const t = xsiType(c);
      const name = c.getAttribute("name") ?? "?";
      // URI fragment of a classifier: `//Name` in the top package, `//sub/Name` in a subpackage
      const id = [...path.slice(1), ...(path.length ? [pkgName] : []), name].join("/");
      const cls: MmClassifier = {
        id,
        name,
        pkg: [...path, pkgName].join("."),
        kind: t === "EEnum" ? "enum" : t === "EDataType" ? "datatype" : "class",
        abstract: bool(c, "abstract"),
        interface: bool(c, "interface"),
        superTypes: [
          ...(c.getAttribute("eSuperTypes") ?? "").split(/\s+/).filter(Boolean).map((s) => parseRef(s)!),
          ...childrenNamed(c, "eGenericSuperTypes").map((g) => parseRef(g.getAttribute("eClassifier"))).filter((r): r is TypeRef => !!r),
        ],
        attributes: [],
        references: [],
        operations: [],
        literals: [],
        instanceClass: c.getAttribute("instanceClassName") ?? c.getAttribute("instanceTypeName") ?? undefined,
      };
      for (const f of childrenNamed(c, "eStructuralFeatures")) {
        const ft = xsiType(f);
        const common = {
          name: f.getAttribute("name") ?? "?",
          type: typeOf(f),
          lower: num(f, "lowerBound", 0),
          upper: num(f, "upperBound", 1),
          derived: bool(f, "derived"),
          readOnly: f.getAttribute("changeable") === "false",
        };
        if (ft === "EReference") {
          const opp = f.getAttribute("eOpposite");
          cls.references.push({
            ...common,
            containment: bool(f, "containment"),
            opposite: opp ? opp.split("#").pop()!.replace(/^\/\//, "") : undefined,
          });
        } else {
          cls.attributes.push({
            ...common,
            id: bool(f, "iD"),
            transient: bool(f, "transient"),
            defaultValue: f.getAttribute("defaultValueLiteral") ?? undefined,
          });
        }
      }
      for (const o of childrenNamed(c, "eOperations")) {
        cls.operations.push({
          name: o.getAttribute("name") ?? "?",
          type: typeOf(o),
          lower: num(o, "lowerBound", 0),
          upper: num(o, "upperBound", 1),
          params: childrenNamed(o, "eParameters").map((p) => ({
            name: p.getAttribute("name") ?? "?",
            type: typeOf(p),
            lower: num(p, "lowerBound", 0),
            upper: num(p, "upperBound", 1),
          })),
        });
      }
      for (const l of childrenNamed(c, "eLiterals")) {
        cls.literals.push({ name: l.getAttribute("name") ?? "?", value: l.getAttribute("value") ?? undefined });
      }
      mm.classifiers.push(cls);
    }
    for (const sub of childrenNamed(pkgEl, "eSubpackages")) visit(sub, [...path, pkgName]);
  };
  for (const t of tops) visit(t, []);
  return mm;
}

/* ───────── text ───────── */

export function multiplicity(lower: number, upper: number): string {
  const u = upper === -1 ? "*" : upper === -2 ? "?" : String(upper);
  if (String(lower) === u) return `[${u}]`;
  return `[${lower}..${u}]`;
}

function typeText(t: TypeRef | null): string {
  if (!t) return "";
  return t.generic ? `${t.name}<…>` : t.name;
}

function attributeText(a: MmAttribute): string {
  const mods = [a.id && "id", a.readOnly && "readOnly", a.transient && "transient"].filter(Boolean);
  return `${a.derived ? "/" : ""}${a.name} : ${typeText(a.type)} ${multiplicity(a.lower, a.upper)}${
    a.defaultValue !== undefined ? ` = ${a.defaultValue}` : ""
  }${mods.length ? ` {${mods.join(", ")}}` : ""}`;
}

function operationText(o: MmOperation): string {
  const params = o.params.map((p) => `${p.name} : ${typeText(p.type)}${p.upper !== 1 || p.lower !== 1 ? ` ${multiplicity(p.lower, p.upper)}` : ""}`);
  return `${o.name}(${params.join(", ")})${o.type ? ` : ${typeText(o.type)} ${multiplicity(o.lower, o.upper)}` : ""}`;
}

function referenceLabel(r: MmReference): string {
  const mods = [r.readOnly && "readOnly"].filter(Boolean);
  return `${r.derived ? "/" : ""}${r.name} ${multiplicity(r.lower, r.upper)}${mods.length ? ` {${mods.join(", ")}}` : ""}`;
}

/* ───────── layout ───────── */

const INK = "#000000";
const MUTED = "#52525b";
const ROW_H = 17;
const NAME_H = 22;
const STEREO_H = 13;
const PAD_X = 8;
const FONT = 12;
const SMALL = 10.5;

interface Box {
  id: string;
  cls?: MmClassifier;
  external?: { name: string; file: string };
  x: number;
  y: number;
  w: number;
  h: number;
  stereotype?: string;
  rows: { text: string; underline?: boolean }[][]; // compartments
}

interface Link {
  id: string;
  kind: "generalization" | "reference" | "opposite";
  points: { x: number; y: number }[];
  /** diamond at the start (source) / end (target) point */
  diamondStart: boolean;
  diamondEnd: boolean;
  arrowEnd: boolean;
  labels: { text: string; x: number; y: number; w: number; h: number }[];
}

interface Laid {
  boxes: Box[];
  links: Link[];
  width: number;
  height: number;
  font: string;
}

const elk = new ELK();

function stereotypeOf(c: MmClassifier): string | undefined {
  if (c.kind === "enum") return "«enumeration»";
  if (c.kind === "datatype") return "«datatype»";
  if (c.interface) return "«interface»";
  if (c.abstract) return "«abstract»";
  return undefined;
}

async function layoutMetamodel(mm: Metamodel): Promise<Laid> {
  await document.fonts.ready;
  const font = getComputedStyle(document.body).fontFamily;
  const ctx = document.createElement("canvas").getContext("2d")!;
  const measure = (text: string, size = FONT, weight = 400, italic = false) => {
    ctx.font = `${italic ? "italic " : ""}${weight} ${size}px ${font}`;
    return Math.ceil(ctx.measureText(text).width);
  };

  const byId = new Map(mm.classifiers.map((c) => [c.id, c]));
  const byName = new Map<string, MmClassifier[]>();
  for (const c of mm.classifiers) byName.set(c.name, [...(byName.get(c.name) ?? []), c]);
  const resolve = (t: TypeRef | null): string | null => {
    if (!t || t.builtin) return null;
    if (t.local) {
      if (byId.has(t.local)) return t.local;
      const same = byName.get(t.name);
      return same?.length === 1 ? same[0].id : null;
    }
    return t.external ? `ext:${t.external}#${t.name}` : null;
  };

  const boxes = new Map<string, Box>();
  for (const c of mm.classifiers) {
    const compartments: { text: string }[][] = [];
    if (c.kind === "class") {
      // References drawn as edges are not repeated in the attribute compartment; references to
      // classifiers that cannot be drawn (unresolved) are listed there
      const unresolvedRefs = c.references.filter((r) => !resolve(r.type));
      compartments.push([
        ...c.attributes.map((a) => ({ text: attributeText(a) })),
        ...unresolvedRefs.map((r) => ({ text: `${r.containment ? "◆ " : ""}${referenceLabel(r).replace(" [", ` : ${typeText(r.type)} [`)}` })),
      ]);
      if (c.operations.length) compartments.push(c.operations.map((o) => ({ text: operationText(o) })));
    } else if (c.kind === "enum") {
      compartments.push(c.literals.map((l) => ({ text: l.value !== undefined && l.value !== "" ? `${l.name} = ${l.value}` : l.name })));
    } else if (c.instanceClass) {
      compartments.push([{ text: c.instanceClass }]);
    }
    // Classifiers of subpackages name their package (relative to the top package)
    const subPkg = c.pkg.split(".").slice(1).join(".");
    const stereotype = [stereotypeOf(c), subPkg ? `in ${subPkg}` : ""].filter(Boolean).join("  ") || undefined;
    const nameW = measure(c.name, FONT + 0.5, 600, c.abstract || c.interface);
    const w = Math.max(
      90,
      nameW + 2 * PAD_X + 4,
      stereotype ? measure(stereotype, SMALL) + 2 * PAD_X : 0,
      ...compartments.flat().map((r) => measure(r.text) + 2 * PAD_X),
    );
    const head = NAME_H + (stereotype ? STEREO_H : 0);
    const h = head + compartments.reduce((n, rows) => n + Math.max(rows.length, 0) * ROW_H + (rows.length ? 6 : 6), 0);
    boxes.set(c.id, { id: c.id, cls: c, x: 0, y: 0, w, h: Math.max(h, head + 8), stereotype, rows: compartments });
  }
  const ensureExternal = (id: string, t: TypeRef) => {
    if (boxes.has(id)) return;
    const file = t.external!;
    const sub = `from ${file.split("/").pop()}`;
    boxes.set(id, {
      id,
      external: { name: t.name, file },
      x: 0,
      y: 0,
      w: Math.max(90, measure(t.name, FONT + 0.5, 600) + 2 * PAD_X + 4, measure(sub, SMALL) + 2 * PAD_X),
      h: NAME_H + STEREO_H + 4,
      rows: [],
    });
  };

  // Edges
  type EdgeSpec = { id: string; kind: Link["kind"]; source: string; target: string; diamondStart: boolean; diamondEnd: boolean; arrowEnd: boolean; head?: string; tail?: string };
  const specs: EdgeSpec[] = [];
  const seenOpp = new Set<string>();
  for (const c of mm.classifiers) {
    for (const st of c.superTypes) {
      const sid = resolve(st);
      if (!sid) continue;
      if (sid.startsWith("ext:")) ensureExternal(sid, st);
      // Supertype above its subtypes: the edge runs from the supertype down to the subtype
      specs.push({ id: `g:${c.id}->${sid}`, kind: "generalization", source: sid, target: c.id, diamondStart: false, diamondEnd: false, arrowEnd: false });
    }
    for (const r of c.references) {
      const tid = resolve(r.type);
      if (!tid) continue;
      if (tid.startsWith("ext:")) ensureExternal(tid, r.type!);
      if (r.opposite) {
        const key = [`${c.id}/${r.name}`, r.opposite].sort().join("|");
        if (seenOpp.has(key)) continue;
        seenOpp.add(key);
        const [oc, of] = [r.opposite.slice(0, r.opposite.lastIndexOf("/")), r.opposite.slice(r.opposite.lastIndexOf("/") + 1)];
        const other = byId.get(oc)?.references.find((x) => x.name === of) ?? byName.get(oc.split("/").pop()!)?.[0]?.references.find((x) => x.name === of);
        specs.push({
          id: `o:${key}`,
          kind: "opposite",
          source: c.id,
          target: tid,
          diamondStart: r.containment,
          diamondEnd: Boolean(other?.containment),
          arrowEnd: false,
          head: referenceLabel(r),
          tail: other ? referenceLabel(other) : undefined,
        });
      } else {
        specs.push({
          id: `r:${c.id}.${r.name}`,
          kind: "reference",
          source: c.id,
          target: tid,
          diamondStart: r.containment,
          diamondEnd: false,
          arrowEnd: true,
          head: referenceLabel(r),
        });
      }
    }
  }

  const label = (text: string, placement: "HEAD" | "TAIL" | "CENTER") => ({
    text,
    width: measure(text, SMALL) + 4,
    height: 14,
    layoutOptions: { "elk.edgeLabels.placement": placement },
  });
  const graph: ElkNode = {
    id: "metamodel",
    layoutOptions: {
      "elk.algorithm": "layered",
      "elk.direction": "DOWN",
      "elk.edgeRouting": "ORTHOGONAL",
      "elk.padding": "[top=10,left=10,bottom=10,right=10]",
      "elk.spacing.nodeNode": "36",
      "elk.layered.spacing.nodeNodeBetweenLayers": "44",
      "elk.spacing.edgeNode": "14",
      "elk.spacing.edgeEdge": "10",
      "elk.spacing.edgeLabel": "3",
      "elk.layered.edgeLabels.sideSelection": "SMART_DOWN",
      "elk.layered.spacing.edgeNodeBetweenLayers": "14",
      "elk.layered.spacing.edgeEdgeBetweenLayers": "10",
      "elk.layered.mergeEdges": "false",
      "elk.layered.considerModelOrder.strategy": "NODES_AND_EDGES",
      "elk.separateConnectedComponents": "true",
      "elk.spacing.componentComponent": "28",
      "elk.aspectRatio": "1.8",
    },
    children: [...boxes.values()].map((b) => ({ id: b.id, width: b.w, height: b.h })),
    edges: specs.map((s): ElkExtendedEdge => ({
      id: s.id,
      sources: [s.source],
      targets: [s.target],
      // A one-way reference is labelled at its middle (ELK reserves room for it, so labels never
      // pile up at a class that many references reach); an opposite pair names each end there
      labels: s.kind === "opposite"
        ? [...(s.head ? [label(s.head, "HEAD")] : []), ...(s.tail ? [label(s.tail, "TAIL")] : [])]
        : s.head ? [label(s.head, "CENTER")] : [],
    })),
  };
  const out = await elk.layout(graph);
  for (const n of out.children ?? []) {
    const b = boxes.get(n.id)!;
    b.x = n.x ?? 0;
    b.y = n.y ?? 0;
  }
  const specById = new Map(specs.map((s) => [s.id, s]));
  const links: Link[] = (out.edges ?? []).map((e) => {
    const s = specById.get(e.id)!;
    const points = (e.sections ?? []).flatMap((sec, i) => [
      ...(i === 0 ? [sec.startPoint] : []),
      ...(sec.bendPoints ?? []),
      sec.endPoint,
    ]);
    return {
      id: s.id,
      kind: s.kind,
      points,
      diamondStart: s.diamondStart,
      diamondEnd: s.diamondEnd,
      arrowEnd: s.arrowEnd,
      labels: (e.labels ?? []).map((l) => ({ text: l.text ?? "", x: l.x ?? 0, y: l.y ?? 0, w: l.width ?? 0, h: l.height ?? 0 })),
    };
  });
  return { boxes: [...boxes.values()], links, width: Math.ceil(out.width ?? 0), height: Math.ceil(out.height ?? 0), font };
}

/* ───────── view ───────── */

function BoxView({ b }: { b: Box }) {
  const c = b.cls;
  const italic = Boolean(c && (c.abstract || c.interface));
  const stereo = b.external ? `from ${b.external.file.split("/").pop()}` : b.stereotype;
  const nameY = b.y + (stereo ? STEREO_H : 0) + 16;
  let y = b.y + NAME_H + (stereo ? STEREO_H : 0);
  const compartments = b.rows.map((rows, ci) => {
    const top = y;
    const els = (
      <g key={ci}>
        <path d={`M ${b.x} ${top} H ${b.x + b.w}`} stroke={INK} strokeWidth={1} />
        {rows.map((r, i) => (
          <text key={i} x={b.x + PAD_X} y={top + 3 + i * ROW_H + 12.5} fontSize={FONT} fill={INK}>
            {r.text}
          </text>
        ))}
      </g>
    );
    y += rows.length * ROW_H + 6;
    return els;
  });
  return (
    <g data-mm-classifier={c?.name ?? b.external?.name} data-mm-kind={c ? (c.kind === "class" ? (c.interface ? "interface" : c.abstract ? "abstract" : "class") : c.kind) : "external"}>
      <rect
        x={b.x}
        y={b.y}
        width={b.w}
        height={b.h}
        rx={3}
        fill="#ffffff"
        stroke={b.external ? MUTED : INK}
        strokeWidth={b.external ? 1 : 1.3}
        strokeDasharray={b.external ? "3 2.5" : undefined}
      />
      {stereo && (
        <text x={b.x + b.w / 2} y={b.y + 13} textAnchor="middle" fontSize={SMALL} fill={b.external ? MUTED : INK}>
          {stereo}
        </text>
      )}
      <text
        x={b.x + b.w / 2}
        y={nameY}
        textAnchor="middle"
        fontSize={FONT + 0.5}
        fontWeight={600}
        fontStyle={italic ? "italic" : undefined}
        fill={b.external ? MUTED : INK}
      >
        {c?.name ?? b.external?.name}
      </text>
      {compartments}
    </g>
  );
}

function LinkView({ l }: { l: Link }) {
  if (l.points.length < 2) return null;
  const d = l.points.map((p, i) => `${i ? "L" : "M"} ${p.x} ${p.y}`).join(" ");
  const markerStart = l.kind === "generalization" ? "url(#mm-generalization)" : l.diamondStart ? "url(#mm-composition-start)" : undefined;
  const markerEnd = l.diamondEnd ? "url(#mm-composition-end)" : l.arrowEnd ? "url(#mm-navigable)" : undefined;
  return (
    <g data-mm-link={l.kind} data-mm-containment={l.diamondStart || l.diamondEnd ? "true" : undefined}>
      <path d={d} fill="none" stroke={INK} strokeWidth={1.1} markerStart={markerStart} markerEnd={markerEnd} />
      {l.labels.map((lb, i) => (
        <text
          key={i}
          x={lb.x + lb.w / 2}
          y={lb.y + 11}
          textAnchor="middle"
          fontSize={SMALL}
          fill={INK}
          stroke="#ffffff"
          strokeWidth={4}
          paintOrder="stroke"
        >
          {lb.text}
        </text>
      ))}
    </g>
  );
}

export function MetamodelDiagram({ xmi, name }: { xmi: string; name: string }) {
  const parsed = useMemo(() => {
    try {
      return { mm: parseEcore(xmi), error: null as string | null };
    } catch (e) {
      return { mm: null, error: String((e as Error)?.message ?? e) };
    }
  }, [xmi]);
  const [laid, setLaid] = useState<Laid | null>(null);
  const [error, setError] = useState<string | null>(parsed.error);
  useEffect(() => {
    if (!parsed.mm) return;
    let live = true;
    setLaid(null);
    layoutMetamodel(parsed.mm).then(
      (l) => live && setLaid(l),
      (e) => live && setError(String(e?.message ?? e)),
    );
    return () => {
      live = false;
    };
  }, [parsed]);

  if (error) return <Banner status="error" title="This metamodel could not be drawn" description={error} />;
  if (!laid)
    return (
      <div className="mm-diagram mm-loading" aria-busy="true" aria-label={`Drawing ${name}`}>
        <Skeleton width={150} height={70} />
        <Skeleton width={120} height={54} />
        <Skeleton width={140} height={62} />
      </div>
    );
  const nClasses = parsed.mm!.classifiers.length;
  return (
    <div className="mm-diagram">
      <svg
        className="mm-svg"
        width={laid.width}
        height={laid.height}
        viewBox={`0 0 ${laid.width} ${laid.height}`}
        role="img"
        aria-label={`Class diagram of ${name}: ${nClasses} classifier${nClasses === 1 ? "" : "s"}`}
        style={{ fontFamily: laid.font }}
      >
        <defs>
          <marker id="mm-navigable" viewBox="0 0 10 10" refX="9.5" refY="5" markerWidth="9" markerHeight="9" markerUnits="userSpaceOnUse" orient="auto">
            <path d="M 0 1 L 9.5 5 L 0 9" fill="none" stroke={INK} strokeWidth={1.2} />
          </marker>
          {/* marker-start with auto-start-reverse: +x points into the supertype/container box */}
          <marker id="mm-generalization" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="12" markerHeight="12" markerUnits="userSpaceOnUse" orient="auto-start-reverse">
            <path d="M 1 1 L 11 6 L 1 11 z" fill="#ffffff" stroke={INK} strokeWidth={1.1} />
          </marker>
          <marker id="mm-composition-start" viewBox="0 0 14 10" refX="13.5" refY="5" markerWidth="13" markerHeight="9" markerUnits="userSpaceOnUse" orient="auto-start-reverse">
            <path d="M 0.5 5 L 7 1 L 13.5 5 L 7 9 z" fill={INK} />
          </marker>
          <marker id="mm-composition-end" viewBox="0 0 14 10" refX="13.5" refY="5" markerWidth="13" markerHeight="9" markerUnits="userSpaceOnUse" orient="auto">
            <path d="M 0.5 5 L 7 1 L 13.5 5 L 7 9 z" fill={INK} />
          </marker>
        </defs>
        {laid.links.map((l) => (
          <LinkView key={l.id} l={l} />
        ))}
        {laid.boxes.map((b) => (
          <BoxView key={b.id} b={b} />
        ))}
      </svg>
    </div>
  );
}
