/**
 * Feature-model diagram with React Flow, laid out by ELK (mrtree), in FODA notation:
 * mandatory (filled) / optional (hollow) circles, alternative (hollow) / or (filled) group arcs,
 * and the requires edges of violated derived constraints routed below the tree.
 *
 * Interactions: click a feature to toggle it (same action as the configurator tree), collapse or
 * expand a subtree with its button, pan / zoom / fit with the controls. Rendered inside the
 * workbench's React tree (runtime/react/engineering.tsx), so one React Flow instance survives the
 * workbench's re-renders: see FeatureGraph for when it lays out and fits.
 */
import "@xyflow/react/dist/style.css";
import ELK, { type ElkNode } from "elkjs/lib/elk.bundled.js";
import { Button } from "@astryxdesign/core/Button";
import { IconButton } from "@astryxdesign/core/IconButton";
import { ButtonGroup } from "@astryxdesign/core/ButtonGroup";
import { Icon } from "@astryxdesign/core/Icon";
import { Tooltip } from "@astryxdesign/core/Tooltip";
import { hideTip, showTip } from "./overlays.tsx";
import { FeatureGraphSkeleton } from "./skeletons.tsx";
import { memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Background,
  BackgroundVariant,
  BaseEdge,
  Panel,
  type Edge,
  type EdgeProps,
  Handle,
  MarkerType,
  type Node,
  type NodeProps,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Viewport,
  ViewportPortal,
} from "@xyflow/react";

export interface FmTree {
  name: string;
  relation: "root" | "mandatory" | "optional" | "alternative" | "or";
  children: FmTree[];
}
export interface FmKind {
  kind: string;
  modules: { module: string; condition: string }[];
}
export interface FmKindDef {
  color: string;
  title: string;
  path: string;
}
export interface FeatureGraphProps {
  /** Distinguishes families, so that collapse state and viewport are remembered per family. */
  familyId: string;
  root: FmTree;
  cfg: Record<string, boolean>;
  isCompatible: boolean;
  involved: ReadonlySet<string>;
  toEnable: ReadonlySet<string>;
  kinds: Record<string, FmKind[]>;
  kindDefs: Record<string, FmKindDef>;
  requires: { from: string; to: string; formula: string }[];
  onToggle: (feature: string) => void;
  /** Double-click (or Shift+Enter) on a feature: show its definitions. */
  onOpenDefinitions?: (feature: string) => void;
}

const elk = new ELK();
/** Fit with a fixed margin, so badges and edge nodes never touch the panel border. */
const FIT = { padding: { x: "36px", y: "48px" }, maxZoom: 1.6 } as const;
const ICON = 14;
const ICON_GAP = 2.5;

type FeatureData = {
  name: string;
  abstract: boolean;
  selected: boolean;
  involved: boolean;
  suggested: boolean;
  kinds: (FmKind & FmKindDef)[];
  collapsed: boolean;
  hidden: number;
  onToggle: (name: string) => void;
  onCollapse: (name: string) => void;
  onOpen?: (name: string) => void;
};
type FeatureNode = Node<FeatureData, "feature">;
type TreeEdgeData = { relation: FmTree["relation"] };
type TreeEdge = Edge<TreeEdgeData, "tree">;
type RequiresEdgeData = { lowY: number; formula: string; from: string; to: string };
type RequiresEdge = Edge<RequiresEdgeData, "requires">;

/** Node size: wide enough for the name and its kind icons. */
function sizeOf(name: string, nKinds: number): { width: number; height: number } {
  const text = Math.round(name.length * 7.2 + 34);
  const icons = nKinds ? nKinds * (ICON + ICON_GAP) - ICON_GAP + 24 : 0;
  return { width: Math.max(72, text, icons), height: nKinds ? 48 : 30 };
}

/** How long a click waits for a second one before it toggles the feature. */
const DOUBLE_CLICK_MS = 230;

const SUGGESTED_TIP = "Enabling it satisfies a violated derived constraint";

/** A kind icon with its Astryx tooltip (definition kind and the modules that provide it). */
function KindIcon({ k }: { k: FmKind & FmKindDef }) {
  const text = `${k.title}: ${k.modules.map((m) => `${m.module} (${m.condition})`).join(", ")}`;
  return (
    <Tooltip content={text} placement="below">
      <span className="fm-kind" tabIndex={0} role="img" aria-label={text}>
        <svg width={ICON} height={ICON} viewBox="0 0 24 24" aria-hidden="true">
          <rect width="24" height="24" rx="2.5" fill={k.color} />
          <path transform="translate(2 2) scale(0.8333)" fill="#ffffff" d={k.path} />
        </svg>
      </span>
    </Tooltip>
  );
}

const FeatureNodeView = memo(function FeatureNodeView({ data }: NodeProps<FeatureNode>) {
  const cls = [
    "fm-node",
    data.abstract ? "is-abstract" : "",
    data.selected ? "is-selected" : "",
    data.involved ? "is-involved" : "",
    data.suggested ? "is-suggested" : "",
  ].filter(Boolean).join(" ");
  const body = (
    <div
      className={cls}
      role="button"
      tabIndex={0}
      aria-pressed={data.selected}
      aria-description={[data.suggested ? SUGGESTED_TIP : "", data.onOpen ? "Double-click or press Shift+Enter to see its definitions" : ""].filter(Boolean).join(". ") || undefined}
      onKeyDown={(e) => {
        if (e.key === "Enter" && e.shiftKey && data.onOpen) {
          e.preventDefault();
          data.onOpen(data.name);
          return;
        }
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          data.onToggle(data.name);
        }
      }}
    >
      <Handle type="target" position={Position.Top} id="top" className="fm-handle" isConnectable={false} />
      <div className="fm-node-head">
        <span className="fm-node-name">{data.name}</span>
        {data.abstract && (
          <Button
            size="sm"
            variant="secondary"
            className="fm-collapse-ax nodrag nopan"
            label={data.collapsed ? `Expand ${data.name}` : `Collapse ${data.name}`}
            tooltip={data.collapsed ? `Expand (${data.hidden} hidden)` : "Collapse"}
            onClick={(e) => {
              e.stopPropagation();
              data.onCollapse(data.name);
            }}
          >
            {data.collapsed ? `+${data.hidden}` : "−"}
          </Button>
        )}
      </div>
      {data.kinds.length > 0 && (
        <div className="fm-kinds">
          {data.kinds.map((k) => (
            <KindIcon key={k.kind} k={k} />
          ))}
        </div>
      )}
      {data.suggested && <span className="fm-badge" aria-hidden="true">+</span>}
      <Handle type="source" position={Position.Bottom} id="bottom" className="fm-handle" isConnectable={false} />
      <Handle type="target" position={Position.Bottom} id="bottom-in" className="fm-handle" isConnectable={false} />
    </div>
  );
  return data.suggested ? (
    <Tooltip content={SUGGESTED_TIP} placement="above">
      {body}
    </Tooltip>
  ) : (
    body
  );
});

/** Parent-to-child line, ending in the FODA mandatory/optional circle. */
function TreeEdgeView({ sourceX, sourceY, targetX, targetY, data }: EdgeProps<TreeEdge>) {
  const rel = data?.relation;
  const circle = rel === "mandatory" || rel === "optional";
  const r = 4;
  const endY = circle ? targetY - r : targetY;
  return (
    <>
      <BaseEdge path={`M ${sourceX} ${sourceY} L ${targetX} ${endY}`} style={{ stroke: "#475569", strokeWidth: 1.2 }} />
      {circle && (
        <circle cx={targetX} cy={targetY - r} r={r} fill={rel === "mandatory" ? "#1e293b" : "#ffffff"} stroke="#1e293b" strokeWidth={1.2} />
      )}
    </>
  );
}

/**
 * Requires edge of a violated derived constraint, as in the former SVG diagram: down from the source,
 * across below the whole tree at its own depth (wider spans lower, so nested spans never cross),
 * and up into the target. The formula is its Astryx tooltip (hover or keyboard focus); nothing is
 * drawn over the diagram.
 */
function RequiresEdgeView({ sourceX, sourceY, targetX, targetY, data, markerEnd }: EdgeProps<RequiresEdge>) {
  const low = data!.lowY;
  const r = 6;
  const dir = Math.sign(targetX - sourceX) || 1;
  const text = `${data!.from} requires ${data!.to}: ${data!.formula}`;
  const d = `M ${sourceX} ${sourceY} V ${low - r} Q ${sourceX} ${low} ${sourceX + dir * r} ${low} H ${targetX - dir * r} Q ${targetX} ${low} ${targetX} ${low - r} V ${targetY + 2}`;
  return (
    <g
      className="fm-requires"
      tabIndex={0}
      role="img"
      aria-label={text}
      onMouseEnter={(e) => showTip(text, { x: e.clientX, y: e.clientY })}
      onMouseMove={(e) => showTip(text, { x: e.clientX, y: e.clientY })}
      onMouseLeave={hideTip}
      onFocus={(e) => showTip(text, e.currentTarget)}
      onBlur={hideTip}
    >
      <path d={d} className="fm-requires-hit" />
      <path d={d} className="fm-requires-path" markerEnd={markerEnd} />
    </g>
  );
}

const nodeTypes = { feature: FeatureNodeView };
const edgeTypes = { tree: TreeEdgeView, requires: RequiresEdgeView };

/** ELK positions of the visible tree: recomputed only when the tree's structure changes. */
interface Layout {
  key: string;
  visible: { node: FmTree; parent?: FmTree; hidden: number }[];
  pos: Map<string, { x: number; y: number }>;
  sizes: Map<string, { width: number; height: number }>;
}

interface Laid {
  nodes: FeatureNode[];
  edges: Edge[];
  arcs: { d: string; filled: boolean }[];
}

/** Visible subtree (collapsed nodes hide their descendants) and the count of hidden descendants. */
function visibleTree(root: FmTree, collapsed: ReadonlySet<string>) {
  const visible: { node: FmTree; parent?: FmTree; hidden: number }[] = [];
  const count = (n: FmTree): number => n.children.reduce((s, c) => s + 1 + count(c), 0);
  const walk = (n: FmTree, parent?: FmTree) => {
    const isCollapsed = collapsed.has(n.name) && n.children.length > 0;
    visible.push({ node: n, parent, hidden: isCollapsed ? count(n) : 0 });
    if (!isCollapsed) n.children.forEach((c) => walk(c, n));
  };
  walk(root);
  return visible;
}

function kindsOf(props: Pick<FeatureGraphProps, "kinds" | "kindDefs">, name: string) {
  return (props.kinds[name] ?? []).filter((k) => props.kindDefs[k.kind]).map((k) => ({ ...k, ...props.kindDefs[k.kind] }));
}

/** What the layout depends on: the visible tree (names, relations, parents) and the node sizes. */
function structureKey(props: FeatureGraphProps, collapsed: ReadonlySet<string>): string {
  return visibleTree(props.root, collapsed)
    .map((v) => `${v.parent?.name ?? ""}>${v.node.name}:${v.node.relation}:${v.hidden}:${kindsOf(props, v.node.name).length}`)
    .join("|");
}

async function layoutTree(props: FeatureGraphProps, collapsed: ReadonlySet<string>, key: string): Promise<Layout> {
  const visible = visibleTree(props.root, collapsed);
  const sizes = new Map(visible.map((v) => [v.node.name, sizeOf(v.node.name, kindsOf(props, v.node.name).length)]));
  const graph: ElkNode = {
    id: "root",
    layoutOptions: {
      "elk.algorithm": "mrtree",
      "elk.direction": "DOWN",
      "elk.spacing.nodeNode": "22",
      "elk.mrtree.spacing.nodeNodeBetweenLayers": "46",
      "elk.mrtree.weighting": "CONSTRAINT",
    },
    children: visible.map((v) => ({ id: v.node.name, ...sizes.get(v.node.name)! })),
    edges: visible
      .filter((v) => v.parent)
      .map((v) => ({ id: `t:${v.parent!.name}->${v.node.name}`, sources: [v.parent!.name], targets: [v.node.name] })),
  };
  const out = await elk.layout(graph);
  const pos = new Map((out.children ?? []).map((c) => [c.id, { x: c.x ?? 0, y: c.y ?? 0 }]));
  return { key, visible, pos, sizes };
}

/** Nodes, edges and group arcs from a layout and the current configuration (no relayout). */
function buildGraph(layout: Layout, props: FeatureGraphProps, handlers: Pick<FeatureData, "onToggle" | "onCollapse" | "onOpen">): Laid {
  const { visible, pos, sizes } = layout;
  const names = new Set(visible.map((v) => v.node.name));
  const nodes: FeatureNode[] = visible.map((v) => {
    const name = v.node.name;
    const selected = Boolean(props.cfg[name]);
    return {
      id: name,
      type: "feature",
      position: pos.get(name)!,
      ...sizes.get(name)!,
      draggable: false,
      connectable: false,
      data: {
        name,
        abstract: v.node.children.length > 0,
        selected,
        involved: !props.isCompatible && selected && props.involved.has(name),
        suggested: !props.isCompatible && !selected && props.toEnable.has(name),
        kinds: kindsOf(props, name),
        collapsed: v.hidden > 0,
        hidden: v.hidden,
        ...handlers,
      },
    };
  });

  const edges: Edge[] = visible
    .filter((v) => v.parent)
    .map((v): TreeEdge => ({
      id: `t:${v.parent!.name}->${v.node.name}`,
      type: "tree",
      source: v.parent!.name,
      target: v.node.name,
      sourceHandle: "bottom",
      targetHandle: "top",
      selectable: false,
      data: { relation: v.node.relation },
    }));
  // Requires edges below the tree; wider spans run lower
  const treeBottom = Math.max(...visible.map((v) => pos.get(v.node.name)!.y + sizes.get(v.node.name)!.height));
  const centerX = (n: string) => pos.get(n)!.x + sizes.get(n)!.width / 2;
  const requires = props.requires
    .filter((a) => names.has(a.from) && names.has(a.to))
    .map((a) => ({ ...a, span: Math.abs(centerX(a.from) - centerX(a.to)) }))
    .sort((x, y) => x.span - y.span);
  for (const [i, a] of requires.entries()) {
    edges.push({
      id: `r:${i}:${a.from}->${a.to}`,
      type: "requires",
      source: a.from,
      target: a.to,
      sourceHandle: "bottom",
      targetHandle: "bottom-in",
      markerEnd: { type: MarkerType.ArrowClosed, color: "#b45309", width: 14, height: 14 },
      selectable: false,
      data: { lowY: treeBottom + 16 + i * 14, formula: a.formula, from: a.from, to: a.to },
    } satisfies RequiresEdge);
  }

  // Group arcs (alternative: hollow, or: filled) below each parent, spanning its first to last group child
  const arcs: Laid["arcs"] = [];
  for (const v of visible) {
    const n = v.node;
    if (!n.children.length || !pos.has(n.name)) continue;
    const p = pos.get(n.name)!;
    const ps = sizes.get(n.name)!;
    const px = p.x + ps.width / 2;
    const py = p.y + ps.height;
    for (const [rel, filled] of [["alternative", false], ["or", true]] as const) {
      const kids = n.children.filter((c) => c.relation === rel && pos.has(c.name));
      if (kids.length < 2) continue;
      const centerTop = (c: FmTree) => ({ x: pos.get(c.name)!.x + sizes.get(c.name)!.width / 2, y: pos.get(c.name)!.y });
      const xs = kids.map(centerTop).sort((a, b) => a.x - b.x);
      const [first, last] = [xs[0], xs[xs.length - 1]];
      const r = 18;
      const a1 = Math.atan2(first.y - py, first.x - px);
      const a2 = Math.atan2(last.y - py, last.x - px);
      const p1 = { x: px + r * Math.cos(a1), y: py + r * Math.sin(a1) };
      const p2 = { x: px + r * Math.cos(a2), y: py + r * Math.sin(a2) };
      arcs.push({ d: `M ${px} ${py} L ${p1.x} ${p1.y} A ${r} ${r} 0 0 0 ${p2.x} ${p2.y} Z`, filled });
    }
  }

  return { nodes, edges, arcs };
}

/** Viewport and collapse state per family, kept across workbench re-renders and tab switches. */
const memory = new Map<string, { viewport?: Viewport; key?: string; userMoved?: boolean; collapsed: Set<string> }>();
function memoryOf(familyId: string) {
  let m = memory.get(familyId);
  if (!m) {
    const saved = localStorage.getItem(`hlpl-fm-collapsed-${familyId}`);
    m = { collapsed: new Set(saved ? (JSON.parse(saved) as string[]) : []) };
    memory.set(familyId, m);
  }
  return m;
}

/**
 * The diagram. One instance lives as long as the family and the Feature Graph tab stay: a change of the
 * configuration only restyles the nodes and redraws the requires edges; ELK runs again only when the
 * visible tree changes (expand / collapse). The viewport is fitted until the user pans or zooms (by
 * wheel, drag or the +/− controls); from then on it is kept, and an expand / collapse keeps the
 * clicked node at the same place on screen. The "Fit view" control refits explicitly.
 */
export function FeatureGraph(props: FeatureGraphProps) {
  const mem = memoryOf(props.familyId);
  const [collapsed, setCollapsed] = useState<Set<string>>(() => new Set(mem.collapsed));
  const [layout, setLayout] = useState<Layout | null>(null);
  const flow = useReactFlow();
  /** Set while our own fit / viewport change runs, so that it does not count as a user move. */
  const programmatic = useRef(0);
  const pendingToggle = useRef<number | null>(null);
  useEffect(() => () => {
    if (pendingToggle.current !== null) window.clearTimeout(pendingToggle.current);
  }, []);
  /** The node whose expand / collapse button was clicked, with its position before the relayout. */
  const anchor = useRef<{ name: string; x: number; y: number } | null>(null);
  const layoutRef = useRef<Layout | null>(null);
  layoutRef.current = layout;

  const runProgrammatic = useCallback(async (f: () => Promise<unknown>) => {
    programmatic.current++;
    try {
      await f();
    } finally {
      requestAnimationFrame(() => {
        programmatic.current--;
      });
    }
  }, []);
  const fit = useCallback(() => runProgrammatic(() => flow.fitView(FIT)), [flow, runProgrammatic]);

  const onCollapse = useCallback((name: string) => {
    const p = layoutRef.current?.pos.get(name);
    anchor.current = p ? { name, ...p } : null;
    setCollapsed((prev) => {
      const next = new Set(prev);
      if (!next.delete(name)) next.add(name);
      mem.collapsed = next;
      localStorage.setItem(`hlpl-fm-collapsed-${props.familyId}`, JSON.stringify([...next]));
      return next;
    });
  }, [mem, props.familyId]);

  // ELK only when the structure changes
  const key = structureKey(props, collapsed);
  const propsRef = useRef(props);
  propsRef.current = props;
  useEffect(() => {
    let cancelled = false;
    void layoutTree(propsRef.current, collapsed, key).then((l) => {
      if (cancelled) return;
      // Keep the clicked node where it was on screen (same zoom) if the user has positioned the view
      const a = anchor.current;
      anchor.current = null;
      const np = a ? l.pos.get(a.name) : undefined;
      if (mem.userMoved && a && np) {
        const vp = flow.getViewport();
        const next = { x: vp.x - (np.x - a.x) * vp.zoom, y: vp.y - (np.y - a.y) * vp.zoom, zoom: vp.zoom };
        mem.viewport = next;
        void runProgrammatic(() => flow.setViewport(next));
      }
      setLayout(l);
    });
    return () => {
      cancelled = true;
    };
  }, [key, collapsed, flow, mem, runProgrammatic]);

  const laid = useMemo(
    () => (layout ? buildGraph(layout, props, { onToggle: props.onToggle, onCollapse, onOpen: props.onOpenDefinitions }) : null),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [layout, props.cfg, props.isCompatible, props.involved, props.toEnable, props.requires, props.kinds, props.kindDefs, props.onToggle, props.onOpenDefinitions, onCollapse],
  );

  // Fit when the visible tree changed and the user has not positioned the view; restore the user's
  // viewport when the diagram is shown again. The nodes carry their sizes, so the fit needs no
  // measuring: it runs on the frame after React Flow received the nodes.
  const fittedKey = useRef<string | null>(null);
  /** False until the first layout is shown: a skeleton of the tree covers the empty canvas. */
  const [shown, setShown] = useState(false);
  useEffect(() => {
    if (!layout || fittedKey.current === layout.key) return;
    const raf = requestAnimationFrame(() => {
      const first = fittedKey.current === null;
      fittedKey.current = layout.key;
      if (mem.userMoved && mem.viewport && (!first || mem.key === layout.key)) {
        if (first) void runProgrammatic(() => flow.setViewport(mem.viewport!));
      } else {
        mem.userMoved = false;
        void fit();
      }
      mem.key = layout.key;
      setShown(true);
    });
    return () => cancelAnimationFrame(raf);
  }, [layout, flow, mem, fit, runProgrammatic]);

  // Refit when the panel is resized, unless the user has panned or zoomed
  const [wrap, setWrap] = useState<HTMLDivElement | null>(null);
  useEffect(() => {
    if (!wrap) return;
    const ro = new ResizeObserver(() => {
      if (!mem.userMoved && fittedKey.current !== null) void fit();
    });
    ro.observe(wrap);
    return () => ro.disconnect();
  }, [wrap, mem, fit]);

  const arcs = useMemo(
    () =>
      laid ? (
        <ViewportPortal>
          <svg className="fm-arcs" style={{ position: "absolute", overflow: "visible", left: 0, top: 0 }}>
            {laid.arcs.map((a, i) => (
              <path key={i} d={a.d} fill={a.filled ? "#334155" : "#ffffff"} stroke="#334155" strokeWidth={1.2} />
            ))}
          </svg>
        </ViewportPortal>
      ) : null,
    [laid],
  );

  return (
    <div ref={setWrap} className="fm-flow-wrap" aria-busy={shown ? undefined : true}>
    {!shown && (
      <div className="fm-sk-overlay">
        <FeatureGraphSkeleton />
      </div>
    )}
    <ReactFlow
      className="fm-flow"
      nodes={laid?.nodes ?? []}
      edges={laid?.edges ?? []}
      nodeTypes={nodeTypes}
      edgeTypes={edgeTypes}
      nodesDraggable={false}
      nodesConnectable={false}
      elementsSelectable={false}
      minZoom={0.2}
      maxZoom={2.5}
      proOptions={{ hideAttribution: true }}
      onMoveEnd={(_event, vp) => {
        // Any pan or zoom that is not our own fit pins the viewport (wheel, drag, +/− controls)
        if (programmatic.current === 0) {
          mem.viewport = vp;
          mem.userMoved = true;
        } else if (mem.userMoved) {
          mem.viewport = vp;
        }
      }}
      // A single click toggles the feature, a double click opens its definitions: with a definitions
      // handler the toggle waits out the double-click interval, so a double click never toggles
      zoomOnDoubleClick={false}
      onNodeClick={(event, node) => {
        if (!props.onOpenDefinitions) {
          props.onToggle(node.id);
          return;
        }
        if (event.detail > 1) return;
        if (pendingToggle.current !== null) window.clearTimeout(pendingToggle.current);
        pendingToggle.current = window.setTimeout(() => {
          pendingToggle.current = null;
          props.onToggle(node.id);
        }, DOUBLE_CLICK_MS);
      }}
      onNodeDoubleClick={(_, node) => {
        if (pendingToggle.current !== null) {
          window.clearTimeout(pendingToggle.current);
          pendingToggle.current = null;
        }
        props.onOpenDefinitions?.(node.id);
      }}
    >
      <Background variant={BackgroundVariant.Dots} />
      {arcs}
      <Panel position="bottom-left" className="fm-controls">
        <ButtonGroup label="Diagram view controls" orientation="vertical" size="sm" elevation="low">
        <IconButton size="sm" variant="secondary" label="Zoom In" tooltip="Zoom In" icon={<Icon icon={PlusGlyph} size="sm" />} onClick={() => void flow.zoomIn({ duration: 120 })} />
        <IconButton size="sm" variant="secondary" label="Zoom Out" tooltip="Zoom Out" icon={<Icon icon={MinusGlyph} size="sm" />} onClick={() => void flow.zoomOut({ duration: 120 })} />
        <IconButton size="sm" variant="secondary" label="Fit View" tooltip="Fit View" icon={<Icon icon={FitViewGlyph} size="sm" />} onClick={() => { mem.userMoved = false; void fit(); }} />
        </ButtonGroup>
      </Panel>
    </ReactFlow>
    </div>
  );
}

function PlusGlyph(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" aria-hidden="true" {...props}>
      <path d="M12 5v14M5 12h14" />
    </svg>
  );
}
function MinusGlyph(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" aria-hidden="true" {...props}>
      <path d="M5 12h14" />
    </svg>
  );
}
function FitViewGlyph(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M8 3H5a2 2 0 0 0-2 2v3M21 8V5a2 2 0 0 0-2-2h-3M3 16v3a2 2 0 0 0 2 2h3M16 21h3a2 2 0 0 0 2-2v-3" />
    </svg>
  );
}

/** The diagram with its React Flow store; keyed by family by its users so a family switch refits. */
export function FeatureGraphView(props: FeatureGraphProps) {
  return (
    <ReactFlowProvider>
      <FeatureGraph {...props} />
    </ReactFlowProvider>
  );
}
