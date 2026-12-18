/**
 * Loading and failure states of the interactive workbench, in Astryx (Skeleton, EmptyState, Banner).
 *
 * Every skeleton mirrors the layout of what replaces it (same panels, same sizes: the resizable
 * shell reads the same persisted widths), so nothing jumps when the content arrives. The busy
 * region carries aria-busy and an accessible label; the individual Skeletons are hidden from
 * assistive technology (Astryx's default). The pulse stops under prefers-reduced-motion
 * (workbench.css).
 *
 * The compact view (?compact=1, used for the paper's figures) does not use this file.
 */
import type { CSSProperties, ReactNode } from "react";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { EmptyState } from "@astryxdesign/core/EmptyState";
import { Button } from "@astryxdesign/core/Button";
import { Icon } from "@astryxdesign/core/Icon";

/* ───────────────────────── building blocks ───────────────────────── */

/** A busy region: aria-busy, a label for assistive technology, and the visual placeholder. */
export function Busy({ label, children, className, style }: { label: string; children: ReactNode; className?: string; style?: CSSProperties }) {
  return (
    <div className={`ax-busy${className ? ` ${className}` : ""}`} style={style} aria-busy="true" aria-label={label} role="status">
      <span className="ax-visually-hidden">{label}…</span>
      {children}
    </div>
  );
}

/** Configurator tree: checkbox + name rows at the TreeList's compact row height and indents. */
const TREE_ROWS: [number, number][] = [
  [0, 92], [1, 64], [2, 96], [2, 118], [2, 56], [1, 70], [2, 74], [3, 120], [3, 84], [2, 60], [3, 108], [3, 96], [3, 124],
];
export function TreeSkeleton({ rows = TREE_ROWS.length }: { rows?: number }) {
  return (
    <div className="ax-sk-tree">
      {TREE_ROWS.slice(0, rows).map(([depth, w], i) => (
        <div key={i} className="ax-sk-tree-row" style={{ paddingLeft: 8 + depth * 14 }}>
          <Skeleton width={12} height={12} radius={1} index={i} />
          <Skeleton width={16} height={16} radius={1} index={i} />
          <Skeleton width={w} height={11} radius={2} index={i} />
        </div>
      ))}
    </div>
  );
}

/** Rows of text (problem rows, list items). */
export function RowsSkeleton({ widths, icon = false, gap = 10 }: { widths: (number | string)[]; icon?: boolean; gap?: number }) {
  return (
    <div className="ax-sk-rows" style={{ gap }}>
      {widths.map((w, i) => (
        <div key={i} className="ax-sk-row">
          {icon && <Skeleton width={12} height={12} radius="rounded" index={i} />}
          <Skeleton width={w} height={11} radius={2} index={i} />
        </div>
      ))}
    </div>
  );
}

/** A small tree of feature-shaped boxes with their connectors (feature graph, Sprotty diagram). */
interface SkNode { x: number; y: number; w: number; h: number }
function NodeDiagram({ nodes, links, width, height, label }: { nodes: SkNode[]; links: [number, number][]; width: number; height: number; label?: string }) {
  return (
    <div className="ax-sk-diagram" style={{ width, height }} aria-label={label}>
      <svg className="ax-sk-links" width={width} height={height} aria-hidden="true">
        {links.map(([a, b], i) => {
          const p = nodes[a];
          const c = nodes[b];
          const x1 = p.x + p.w / 2;
          const y1 = p.y + p.h;
          const x2 = c.x + c.w / 2;
          const y2 = c.y;
          const my = (y1 + y2) / 2;
          return <path key={i} d={`M${x1},${y1} C${x1},${my} ${x2},${my} ${x2},${y2}`} />;
        })}
      </svg>
      {nodes.map((n, i) => (
        <div key={i} className="ax-sk-node" style={{ left: n.x, top: n.y, width: n.w, height: n.h }}>
          <Skeleton width="100%" height="100%" radius={3} index={i} />
        </div>
      ))}
    </div>
  );
}

const FEATURE_TREE: SkNode[] = [
  { x: 250, y: 10, w: 130, h: 50 },
  { x: 120, y: 100, w: 90, h: 34 },
  { x: 420, y: 100, w: 100, h: 34 },
  { x: 0, y: 176, w: 120, h: 50 },
  { x: 140, y: 176, w: 120, h: 40 },
  { x: 290, y: 176, w: 96, h: 50 },
  { x: 410, y: 176, w: 100, h: 50 },
  { x: 530, y: 176, w: 110, h: 50 },
  { x: 380, y: 262, w: 120, h: 50 },
  { x: 530, y: 262, w: 110, h: 50 },
];
const FEATURE_LINKS: [number, number][] = [[0, 1], [0, 2], [1, 3], [1, 4], [1, 5], [2, 6], [2, 7], [6, 8], [7, 9]];

/** Feature graph before the first ELK layout and fit. */
export function FeatureGraphSkeleton() {
  return (
    <Busy label="Laying out feature model" className="ax-sk-graph">
      <NodeDiagram nodes={FEATURE_TREE} links={FEATURE_LINKS} width={640} height={312} />
    </Busy>
  );
}

const DIAGRAM: SkNode[] = [
  { x: 0, y: 0, w: 150, h: 54 },
  { x: 230, y: 0, w: 150, h: 54 },
  { x: 110, y: 130, w: 160, h: 54 },
];
/** Sprotty diagram pane: palette column + a few node rectangles with connectors. */
export function DiagramSkeleton() {
  return (
    <Busy label="Loading diagram" className="ax-sk-pane ax-sk-diagram-pane">
      <div className="ax-sk-palette">
        <Skeleton width={52} height={9} radius={2} />
        {[44, 60, 50].map((w, i) => (
          <div key={i} className="ax-sk-row">
            <Skeleton width={13} height={13} radius={1} index={i} />
            <Skeleton width={w} height={11} radius={2} index={i} />
          </div>
        ))}
      </div>
      <div className="ax-sk-diagram-stage">
        <svg className="ax-sk-links" width={380} height={184} aria-hidden="true">
          <path d="M150,27 L230,27" />
          <path d="M75,54 C75,100 160,100 170,130" />
          <path d="M305,54 C305,100 230,100 220,130" />
        </svg>
        {DIAGRAM.map((n, i) => (
          <div key={i} className="ax-sk-node" style={{ left: n.x, top: n.y, width: n.w, height: n.h }}>
            <Skeleton width="100%" height="100%" radius={3} index={i} />
          </div>
        ))}
      </div>
    </Busy>
  );
}

const CODE_LINES = [62, 38, 0, 74, 46, 58, 0, 66, 30, 52, 44, 0, 70, 36];
/** Text editor pane: a line-number gutter and code lines of varied widths. */
export function TextEditorSkeleton({ label = "Loading text editor" }: { label?: string }) {
  return (
    <Busy label={label} className="ax-sk-pane ax-sk-editor">
      {CODE_LINES.map((w, i) => (
        <div key={i} className="ax-sk-code-line">
          <span className="ax-sk-gutter">
            <Skeleton width={i + 1 >= 10 ? 14 : 8} height={9} radius={2} index={i} />
          </span>
          {w > 0 && <Skeleton width={`${w}%`} height={10} radius={2} index={i} />}
        </div>
      ))}
    </Busy>
  );
}

/** "Selected Element": field label + input rows. */
export function InspectorSkeleton() {
  return (
    <Busy label="Loading selected element" className="ax-sk-inspector">
      {[18, 40, 54, 64].map((lw, i) => (
        <div key={i} className="ax-sk-field">
          <Skeleton width={lw} height={10} radius={2} index={i} />
          <Skeleton width="100%" height={28} radius={2} index={i} />
        </div>
      ))}
    </Busy>
  );
}

/** Counterexample: two or three object boxes with links, the sentence and the download button. */
export function CounterexampleSkeleton({ label = "Validating counterexample" }: { label?: string }) {
  return (
    <Busy label={label} className="ax-sk-cx">
      <CounterexampleDiagramSkeleton />
      <RowsSkeleton widths={["88%", "54%"]} gap={6} />
      <div className="ax-sk-cx-foot">
        <Skeleton width={180} height={28} radius={2} />
      </div>
    </Busy>
  );
}
/** The object diagram of a counterexample while ELK lays it out. */
export function CounterexampleDiagramSkeleton() {
  return (
    <div className="ax-sk-cx-diagram" aria-hidden="true">
      <svg className="ax-sk-links" width={240} height={96}>
        <path d="M84,18 L150,18" />
        <path d="M84,30 L150,30" />
      </svg>
      <div className="ax-sk-node" style={{ left: 0, top: 0, width: 84, height: 44 }}><Skeleton width="100%" height="100%" radius={1} /></div>
      <div className="ax-sk-node" style={{ left: 150, top: 0, width: 84, height: 44 }}><Skeleton width="100%" height="100%" radius={1} index={1} /></div>
      <div className="ax-sk-node" style={{ left: 0, top: 64, width: 120, height: 26 }}><Skeleton width="100%" height="100%" radius={1} index={2} /></div>
    </div>
  );
}

/** A row of button-sized skeletons (toolbar). */
export function ToolbarSkeleton() {
  const groups = [[112, 96, 64], [72, 96, 64], [124, 72, 72, 64, 60], [72, 60]];
  return (
    <div className="ax-sk-toolbar" aria-hidden="true">
      {groups.map((g, gi) => (
        <span key={gi} className="ax-sk-tool-group">
          {g.map((w, i) => (
            <Skeleton key={i} width={w} height={28} radius={2} index={gi + i} />
          ))}
        </span>
      ))}
    </div>
  );
}

/* ───────────────────────── failure state ───────────────────────── */

export interface LoadFailure {
  title: string;
  /** What failed, in one sentence. */
  description: string;
  /** The server's error text (or the network error), shown verbatim. */
  detail?: string;
  back?: { label: string; href: string };
  onRetry?: () => void;
}

/** A failure in place of the content that could not load: title, cause, the server's text, actions. */
export function LoadError({ failure, isCompact = false }: { failure: LoadFailure; isCompact?: boolean }) {
  const size = isCompact ? "sm" : "md";
  return (
    <div className={`ax-load-error${isCompact ? " is-compact" : ""}`} role="alert">
      <EmptyState
        isCompact={isCompact}
        headingLevel={2}
        icon={<Icon icon="error" size={isCompact ? "md" : "lg"} color="error" />}
        title={failure.title}
        description={failure.description}
      />
      {failure.detail && (
        <div className="ax-load-error-detail">
          <span className="ax-load-error-detail-label">Server response</span>
          <code>{failure.detail}</code>
        </div>
      )}
      {(failure.back || failure.onRetry) && (
        <div className="ax-load-error-actions">
          {failure.back && <Button variant="primary" size={size} label={failure.back.label} href={failure.back.href} />}
          {failure.onRetry && <Button size={size} label="Retry" onClick={failure.onRetry} />}
        </div>
      )}
    </div>
  );
}
