/**
 * Interactive engineering view (family / configurator page) in the Astryx design system.
 *
 * client.ts keeps the state and the logic (family, tab, configuration, counterexample cache, repair);
 * on every change it builds an `EngineeringModel` and calls `renderEngineering`, which re-renders one
 * persistent React tree. The embedded specialised views keep their own rendering, themed: the React
 * Flow feature diagram (one instance per family, never recreated by a re-render), the read-only
 * Monaco UVL editor and the counterexample object diagram (SVG).
 *
 * The compact view (?compact=1, used for the paper's figures) does not use this file.
 */
import { type ReactNode, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { Theme } from "@astryxdesign/core/theme";
import { neutralTheme } from "@astryxdesign/theme-neutral/built";
import { AppShell } from "@astryxdesign/core/AppShell";
import { TopNav, TopNavHeading } from "@astryxdesign/core/TopNav";
import { Selector } from "@astryxdesign/core/Selector";
import { Button } from "@astryxdesign/core/Button";
import { IconButton } from "@astryxdesign/core/IconButton";
import { Badge } from "@astryxdesign/core/Badge";
import { Tooltip } from "@astryxdesign/core/Tooltip";
import { TabList, Tab } from "@astryxdesign/core/TabList";
import { TreeList, type TreeListItemData } from "@astryxdesign/core/TreeList";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import { Collapsible } from "@astryxdesign/core/Collapsible";
import { Table, useTableSortable, type TableColumn, type TablePlugin } from "@astryxdesign/core/Table";
import { Code } from "@astryxdesign/core/Code";
import { EmptyState } from "@astryxdesign/core/EmptyState";
import { Text } from "@astryxdesign/core/Text";
import { Icon } from "@astryxdesign/core/Icon";
import { hideTip, showTip } from "./overlays.tsx";
import { FeatureGraphView, type FeatureGraphProps, type FmKindDef } from "./featureGraph.tsx";
import { ResizableShell } from "./shell.tsx";
import { Overlays } from "./overlays.tsx";
import { disposeUvlEditor, mountUvlEditor } from "../uvlEditor.ts";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import {
  Busy,
  CounterexampleDiagramSkeleton,
  CounterexampleSkeleton,
  FeatureGraphSkeleton,
  LoadError,
  type LoadFailure,
  RowsSkeleton,
  TreeSkeleton,
} from "./skeletons.tsx";

/* ───────────────────────── model (built by client.ts) ───────────────────────── */

export interface EngTreeNode {
  name: string;
  children: EngTreeNode[];
}
export interface OutcomeCount {
  cls: "none" | "inc" | "uns" | "und" | "ok";
  label: string;
  /** Tooltip text (the former data-tip); empty for none. */
  tip: string;
  n: number;
}
export interface ProblemItem {
  text: string;
  /** Native title: the core's full diagnostic. */
  title: string;
  /** Reference site of an addressability problem: the row selects its counterexample. */
  site?: string;
}
export interface ConfigRow {
  configId: string;
  features: string;
  outcome: string;
  diagnostics: string;
  /** Editor link of a generated product; undefined when blocked. */
  openHref?: string;
}
export interface CounterexampleView {
  key: string;
  site: string;
  index: number;
  total: number;
  showPager: boolean;
  sentence: string;
  conforms: boolean;
  href: string;
  filename: string;
  digest: string;
  svg: () => Promise<string>;
}
export type CounterexampleState =
  | { kind: "message"; text: string }
  | { kind: "loading" }
  | { kind: "error"; text: string; detail?: string; onRetry: () => void }
  | { kind: "view"; view: CounterexampleView };

export interface EngineeringModel {
  families: { id: string; label: string }[];
  familyId: string;
  outcomes: OutcomeCount[];
  onFamily: (id: string) => void;
  onDownloadUvl: () => void;

  tab: "graph" | "source" | "configs";
  onTab: (tab: "graph" | "source" | "configs") => void;
  configCount: number;

  tree: EngTreeNode | null;
  cfg: Record<string, boolean>;
  /** Unselected features whose enabling satisfies a violated derived constraint (shown green). */
  suggested: ReadonlySet<string>;
  onToggleFeature: (name: string) => void;

  graph: FeatureGraphProps | null;
  legend: { kind: string; def: FmKindDef }[];
  constraintsBar: { total: number; violated: number } | null;
  uvl: { text: string; violated: { line: number; message: string }[] } | null;
  configs: { rows: ConfigRow[]; activeId: string; onSelect: (id: string) => void } | null;

  isCompatible: boolean;
  outcomeWord: string;
  action:
    | { kind: "repair"; label: string; onClick: () => void }
    | { kind: "open"; href: string }
    | { kind: "blocked" }
    /** compatible, but no editor bundle was generated for it */
    | { kind: "unavailable" };
  problems: { category: string; items: ProblemItem[] }[];
  problemCount: number;
  configKey: string;
  counterexample: CounterexampleState;
  onShowSite: (site: string) => void;
  onCxStep: (delta: number) => void;
}

/* ───────────────────────── icons (inline SVG, Lucide-like strokes) ───────────────────────── */

function DownloadGlyph(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
      <polyline points="7 10 12 15 17 10" />
      <line x1="12" y1="15" x2="12" y2="3" />
    </svg>
  );
}
function BulbGlyph(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" {...props}>
      <path fill="#fcd34d" d="M12,22q-.83,0-1.41-.59T10,20h4q0,.83-.59,1.41T12,22Zm-4-3v-2h8v2H8Zm.25-3Q6.53,14.98 5.51,13.25T4.5,9.5q0-3.13 2.19-5.31T12,2t5.31,2.19T19.5,9.5q0,2.03-1.01,3.75T15.75,16H8.25Z" />
    </svg>
  );
}
function ErrorGlyph() {
  return (
    <svg className="problem-icon" width="12" height="12" viewBox="0 0 16 16" aria-hidden="true">
      <circle cx="8" cy="8" r="6.4" fill="none" stroke="currentColor" strokeWidth="1.5" />
      <path d="M5.6 5.6l4.8 4.8M10.4 5.6l-4.8 4.8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}
export function BrandMark() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#2563eb" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="3" y="3" width="7" height="7" rx="1.5" fill="#dbeafe" />
      <rect x="14" y="3" width="7" height="7" rx="1.5" />
      <rect x="8.5" y="14" width="7" height="7" rx="1.5" fill="#dcfce7" stroke="#16a34a" />
      <path d="M10 6.5h4M6.5 10v2.5c0 .8.7 1.5 1.5 1.5h1M17.5 10v2.5c0 .8-.7 1.5-1.5 1.5h-1" />
    </svg>
  );
}
export const downloadIcon = <Icon icon={DownloadGlyph} size="sm" />;

/* ───────────────────────── shared pieces ───────────────────────── */

/** Small uppercase panel heading (the former `.sidebar-header`), with optional trailing content. */
export function PanelHeader({ title, end, id }: { title: ReactNode; end?: ReactNode; id?: string }) {
  return (
    <div className="ax-panel-header">
      <Text type="label" size="xsm" color="secondary" weight="semibold" id={id}>{title}</Text>
      {end}
    </div>
  );
}

const OUTCOME_VARIANT: Record<OutcomeCount["cls"], "neutral" | "error" | "warning" | "success" | "info"> = {
  none: "neutral",
  inc: "error",
  uns: "warning",
  und: "info",
  ok: "success",
};

function OutcomeBadges({ outcomes }: { outcomes: OutcomeCount[] }) {
  return (
    <div className="ax-outcomes" role="group" aria-label="Outcomes of the valid configurations">
      {outcomes.map((o) => {
        const chip = (
          <span
            className={`ax-outcome ax-outcome-${o.cls}`}
            data-outcome={o.cls}
            aria-label={`${o.tip || o.label}: ${o.n}`}
            tabIndex={o.tip ? 0 : undefined}
          >
            <Badge variant={OUTCOME_VARIANT[o.cls]} label={<><span className="ax-outcome-label">{o.label}</span> <strong className="ax-outcome-n">{o.n}</strong></>} />
          </span>
        );
        return o.tip ? (
          <Tooltip key={o.cls} content={o.tip} placement="below" delay={0}>
            {chip}
          </Tooltip>
        ) : (
          <span key={o.cls}>{chip}</span>
        );
      })}
    </div>
  );
}

/* ───────────────────────── configurator ───────────────────────── */

const SUGGESTED_TIP = "Enabling it satisfies a violated derived constraint";
/** Configurator branches the user collapsed (kept across re-renders and reloads), as before. */
const COLLAPSED_KEY = "hlpl-ft-collapsed";
function loadCollapsed(): Set<string> {
  try {
    return new Set(JSON.parse(localStorage.getItem(COLLAPSED_KEY) ?? "[]") as string[]);
  } catch {
    return new Set();
  }
}

function Configurator({ model }: { model: EngineeringModel }) {
  const { tree, cfg, suggested, isCompatible, onToggleFeature } = model;
  const host = useRef<HTMLDivElement>(null);
  const collapsed = useRef<Set<string>>(loadCollapsed());

  // TreeList keeps the expansion itself; persist it by watching the rows' aria-expanded
  useEffect(() => {
    const el = host.current;
    if (!el) return;
    const save = () => {
      const now = new Set(collapsed.current);
      el.querySelectorAll<HTMLElement>('[role="treeitem"][aria-expanded]').forEach((row) => {
        const id = row.dataset.treeId;
        if (!id) return;
        if (row.getAttribute("aria-expanded") === "false") now.add(id);
        else now.delete(id);
      });
      collapsed.current = now;
      localStorage.setItem(COLLAPSED_KEY, JSON.stringify([...now]));
    };
    const mo = new MutationObserver((records) => {
      if (records.some((r) => r.attributeName === "aria-expanded" && (r.target as HTMLElement).getAttribute("role") === "treeitem")) save();
    });
    mo.observe(el, { subtree: true, attributes: true, attributeFilter: ["aria-expanded"] });
    return () => mo.disconnect();
  }, []);

  const items = useMemo(() => {
    const toItem = (n: EngTreeNode): TreeListItemData => {
      const checked = Boolean(cfg[n.name]);
      const isSuggested = !isCompatible && !checked && suggested.has(n.name);
      const cls = ["ft-name", n.children.length ? "is-group" : "", isSuggested ? "is-suggested" : !checked ? "is-unselected" : ""]
        .filter(Boolean)
        .join(" ");
      return {
        id: n.name,
        label: isSuggested ? (
          <Tooltip content={SUGGESTED_TIP} placement="end">
            <span className={cls} data-tip={SUGGESTED_TIP}>{n.name}</span>
          </Tooltip>
        ) : (
          <span className={cls}>{n.name}</span>
        ),
        startContent: (
          <CheckboxInput
            label={n.name}
            isLabelHidden
            size="sm"
            value={checked}
            onChange={() => onToggleFeature(n.name)}
          />
        ),
        onClick: () => onToggleFeature(n.name),
        isExpanded: n.children.length ? !collapsed.current.has(n.name) : undefined,
        className: `ft-tree-row${isSuggested ? " is-suggested" : ""}`,
        children: n.children.length ? n.children.map(toItem) : undefined,
      };
    };
    return tree ? [toItem(tree)] : [];
  }, [tree, cfg, suggested, isCompatible, onToggleFeature]);

  return (
    <aside className="ide-left ax-left" aria-label="Feature configurator">
      <PanelHeader title="Configurator" id="ax-configurator-heading" />
      <div
        className="sidebar-body ax-tree"
        ref={host}
        onFocus={(e) => {
          // Keyboard focus is on the row (TreeList's roving focus): show the name's tooltip at the row
          const row = (e.target as HTMLElement).closest<HTMLElement>('[role="treeitem"]');
          const tipped = row?.querySelector<HTMLElement>(':scope > div [data-tip]');
          if (row && tipped && e.target === row) showTip(tipped.dataset.tip!, tipped, "end");
          else hideTip();
        }}
        onBlur={hideTip}
      >
        {tree ? (
          <TreeList items={items} density="compact" aria-label="Feature model" />
        ) : (
          <EmptyState title="No UVL tree available" isCompact />
        )}
      </div>
    </aside>
  );
}

/* ───────────────────────── center views ───────────────────────── */

function UvlEditorView({ text, violated }: { text: string; violated: { line: number; message: string }[] }) {
  const host = useRef<HTMLDivElement>(null);
  const violatedKey = JSON.stringify(violated);
  useLayoutEffect(() => {
    if (host.current) mountUvlEditor(host.current, text, violated);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text, violatedKey]);
  useEffect(() => () => disposeUvlEditor(), []);
  return <div id="uvl-editor-host" className="uvl-editor-host" ref={host} />;
}

type SortKey = "configId" | "features" | "outcome" | "diagnostics" | "editor";
type SortState = { sortKey: SortKey; direction: "ascending" | "descending" }[];
interface TableRowData extends Record<string, unknown> {
  id: string;
  order: number;
  row: ConfigRow;
}
/** Outcome order of the sort: compatible first (the initial sort), then the other outcomes. */
const OUTCOME_RANK: Record<string, number> = { COMPATIBLE: 0, UNDETERMINED: 1, UNSUPPORTED: 2, INCOMPATIBLE: 3 };
const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });
function compareRows(a: TableRowData, b: TableRowData, key: SortKey): number {
  switch (key) {
    case "outcome":
      return (OUTCOME_RANK[a.row.outcome] ?? 9) - (OUTCOME_RANK[b.row.outcome] ?? 9) || collator.compare(a.row.outcome, b.row.outcome);
    case "editor":
      return Number(!a.row.openHref) - Number(!b.row.openHref);
    case "configId":
      return collator.compare(a.row.configId, b.row.configId);
    case "features":
      return collator.compare(a.row.features, b.row.features);
    case "diagnostics":
      return collator.compare(a.row.diagnostics, b.row.diagnostics);
  }
}

/** Configurations table: Astryx Table with sortable headers (initially compatible first) and row selection. */
function ConfigurationsTable({ rows, activeId, onSelect }: NonNullable<EngineeringModel["configs"]>) {
  const [sort, setSort] = useState<SortState>([{ sortKey: "outcome", direction: "ascending" }]);
  const sortPlugin = useTableSortable<TableRowData, SortKey>({ sort, onSortChange: setSort, allowUnsortedState: false });
  const data = useMemo(() => {
    const base = rows.map((row, order): TableRowData => ({ id: row.configId, order, row }));
    const s = sort[0];
    if (!s) return base;
    const dir = s.direction === "ascending" ? 1 : -1;
    // Stable: ties keep the manifest's order
    return [...base].sort((a, b) => dir * compareRows(a, b, s.sortKey) || a.order - b.order);
  }, [rows, sort]);

  const selectPlugin = useMemo<TablePlugin<TableRowData>>(
    () => ({
      rowModel: "flat",
      transformBodyRow: (props, item) => ({
        ...props,
        htmlProps: {
          ...props.htmlProps,
          onClick: () => onSelect(item.id),
          "aria-selected": item.id === activeId,
          className: [props.htmlProps.className, "ax-config-row", item.id === activeId ? "row-active" : ""].filter(Boolean).join(" "),
          ...({ "data-select-cfg": item.id } as Record<string, string>),
        },
      }),
    }),
    [activeId, onSelect],
  );

  const columns = useMemo<TableColumn<TableRowData>[]>(
    () => [
      { key: "configId", header: "Config", sortable: true, width: { type: "pixel", value: 120 }, renderCell: (r) => <Code>{r.row.configId}</Code> },
      { key: "features", header: "Selected features", sortable: true, renderCell: (r) => r.row.features || "—" },
      {
        key: "outcome",
        header: "Outcome",
        sortable: true,
        width: { type: "pixel", value: 150 },
        renderCell: (r) => <Badge variant={r.row.outcome === "COMPATIBLE" ? "success" : "error"} label={r.row.outcome} />,
      },
      { key: "diagnostics", header: "Diagnostics", sortable: true, renderCell: (r) => r.row.diagnostics },
      {
        key: "editor",
        header: "Editor",
        sortable: true,
        width: { type: "pixel", value: 100 },
        renderCell: (r) =>
          r.row.openHref ? (
            <Button label="Open" variant="primary" size="sm" href={r.row.openHref} />
          ) : (
            <Text color="secondary">Blocked</Text>
          ),
      },
    ],
    [],
  );

  return (
    <div className="ax-table-wrap">
      <Table<TableRowData>
        data={data}
        columns={columns}
        idKey="id"
        density="compact"
        hasHover
        plugins={{ sort: sortPlugin, select: selectPlugin }}
        emptyState={<EmptyState title="No configurations" isCompact />}
      />
    </div>
  );
}

function GraphView({ model }: { model: EngineeringModel }) {
  const g = model.graph!;
  return (
    <>
      <div className="fg-wrap">
        {model.legend.length > 0 && (
          <div className="fg-legend" aria-label="Kinds of language definitions">
            {model.legend.map(({ kind, def }) => (
              <div key={kind} className="fg-legend-row" data-kind={kind}>
                <svg width="9" height="9" viewBox="0 0 24 24" aria-hidden="true">
                  <rect width="24" height="24" rx="2.5" fill={def.color} />
                  <path transform="translate(2 2) scale(0.8333)" fill="#ffffff" d={def.path} />
                </svg>
                {def.title}
              </div>
            ))}
          </div>
        )}
        <div id="fm-flow-host" className="fm-flow-host">
          <FeatureGraphView key={g.familyId} {...g} />
        </div>
      </div>
      {model.constraintsBar && (
        <div className="fg-constraints ax-constraints">
          <Text type="label" size="xsm" color="secondary" weight="semibold">Derived constraints</Text>
          <Button
            size="sm"
            variant="ghost"
            data-tab="source"
            label={`${model.constraintsBar.violated ? `${model.constraintsBar.violated} violated, ` : ""}${model.constraintsBar.total - model.constraintsBar.violated} satisfied: show the UVL & Constraints tab`}
            tooltip="Show the derived constraints on the UVL & Constraints tab"
            onClick={() => model.onTab("source")}
          >
            {model.constraintsBar.violated > 0 && (
              <>
                <span className="fg-c-err">{model.constraintsBar.violated} violated</span>&nbsp;·&nbsp;
              </>
            )}
            <span className="fg-c-ok">{model.constraintsBar.total - model.constraintsBar.violated} satisfied</span>&nbsp;›
          </Button>
        </div>
      )}
    </>
  );
}

function Center({ model }: { model: EngineeringModel }) {
  return (
    <div className="ide-center ax-center" role="region" aria-label="Engineering views">
      <div className="ax-tabbar">
        <TabList role="tablist" aria-label="Engineering views" value={model.tab} onChange={(v) => model.onTab(v as EngineeringModel["tab"])} size="sm" hasDivider>
          <Tab value="graph" label="Feature Graph" panelId="ax-center-panel" />
          <Tab value="source" label="UVL & Constraints" panelId="ax-center-panel" />
          <Tab value="configs" label={`Configurations (${model.configCount})`} panelId="ax-center-panel" />
        </TabList>
      </div>
      <div className="center-viewport" id="ax-center-panel" role="tabpanel">
        {model.tab === "graph" && model.graph && <GraphView model={model} />}
        {model.tab === "source" && model.uvl && <UvlEditorView text={model.uvl.text} violated={model.uvl.violated} />}
        {model.tab === "configs" && model.configs && <ConfigurationsTable {...model.configs} />}
      </div>
    </div>
  );
}

/* ───────────────────────── compatibility panel ───────────────────────── */

function CounterexampleDiagram({ view }: { view: CounterexampleView }) {
  const [svg, setSvg] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let live = true;
    setSvg(null);
    setFailed(false);
    view.svg().then(
      (s) => live && setSvg(s),
      () => live && setFailed(true),
    );
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [view.key]);
  return (
    <div className="cx-diagram-box" aria-live="polite">
      {failed ? (
        <span className="ax-cx-layout-failed">Counterexample layout unavailable.</span>
      ) : svg === null ? (
        <Busy label="Laying out counterexample">
          <CounterexampleDiagramSkeleton />
        </Busy>
      ) : (
        <div dangerouslySetInnerHTML={{ __html: svg }} style={{ display: "contents" }} />
      )}
    </div>
  );
}

function Counterexample({ model }: { model: EngineeringModel }) {
  const st = model.counterexample;
  if (st.kind === "loading") return <CounterexampleSkeleton />;
  if (st.kind === "error") {
    return (
      <LoadError
        isCompact
        failure={{ title: "Counterexample unavailable", description: st.text, detail: st.detail, onRetry: st.onRetry }}
      />
    );
  }
  if (st.kind === "message") {
    return (
      <div className="cx-neutral ax-cx-message">
        <span>{st.text}</span>
      </div>
    );
  }
  const v = st.view;
  return (
    <div className="cx-section" data-cx-digest={v.digest} data-cx-site={v.site}>
      {v.showPager && (
        <div className="cx-top">
          <span className="cx-site">{v.site}</span>
          <span className="cx-nav">
            <IconButton
              id="btn-cx-prev"
              label="Previous counterexample"
              size="sm"
              variant="ghost"
              icon={<Icon icon="chevronLeft" size="sm" />}
              isDisabled={v.index === 0}
              onClick={() => model.onCxStep(-1)}
            />
            <span>
              {v.index + 1} of {v.total}
            </span>
            <IconButton
              id="btn-cx-next"
              label="Next counterexample"
              size="sm"
              variant="ghost"
              icon={<Icon icon="chevronRight" size="sm" />}
              isDisabled={v.index >= v.total - 1}
              onClick={() => model.onCxStep(1)}
            />
          </span>
        </div>
      )}
      <CounterexampleDiagram view={v} />
      <p className="cx-explain">{v.sentence}</p>
      <div className="cx-foot">
        {!v.conforms && <span className="cx-status err">✕ does not conform to the abstract syntax</span>}
        <Button
          id="btn-cx-export"
          label="Download counterexample"
          size="sm"
          icon={downloadIcon}
          href={v.href}
          {...({ download: v.filename } as Record<string, string>)}
        />
      </div>
    </div>
  );
}

function ProblemRow({ item, shown, onShowSite }: { item: ProblemItem; shown: boolean; onShowSite: (site: string) => void }) {
  const interactive = item.site !== undefined;
  return (
    <Tooltip content={item.title} placement="start" maxWidth={340}>
    <div
      className={`problem-row${shown ? " is-shown" : ""}`}
      data-cx-site={item.site}
      role={interactive ? "button" : undefined}
      tabIndex={0}
      aria-pressed={interactive ? shown : undefined}
      onClick={interactive ? () => onShowSite(item.site!) : undefined}
      onKeyDown={
        interactive
          ? (e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onShowSite(item.site!);
              }
            }
          : undefined
      }
    >
      <ErrorGlyph />
      <span className="problem-text">{item.text}</span>
    </div>
    </Tooltip>
  );
}

function Compatibility({ model }: { model: EngineeringModel }) {
  const shownSite = model.counterexample.kind === "view" ? model.counterexample.view.site : undefined;
  const a = model.action;
  return (
    <aside className="ide-right ax-right" aria-label="Compatibility summary">
      <PanelHeader
        title="Compatibility"
        end={
          <span className={`compat-status ${model.isCompatible ? "ok" : "err"}`}>
            <Badge variant={model.isCompatible ? "success" : "error"} label={`${model.isCompatible ? "✓" : "✕"} ${model.outcomeWord}`} />
          </span>
        }
      />
      <div className="props-section ax-action">
        {a.kind === "repair" ? (
          <Button id="btn-card-repair" variant="primary" size="sm" label={`Enable ${a.label}`} tooltip={`Enable ${a.label}`} icon={<Icon icon={BulbGlyph} size="sm" />} onClick={a.onClick} width="100%" />
        ) : a.kind === "open" ? (
          <Button variant="primary" size="sm" label="Open synchronized editor" href={a.href} width="100%" />
        ) : a.kind === "unavailable" ? (
          <Button size="sm" label="No editor generated for this configuration" isDisabled width="100%" />
        ) : (
          <Button size="sm" label="Resolve errors to generate editor" isDisabled width="100%" />
        )}
      </div>
      {model.problemCount > 0 && (
        <section className="problems-section" aria-label="Problems">
          <PanelHeader title={<>Problems <Badge label={String(model.problemCount)} /></>} />
          <div className="problems-list" key={model.configKey}>
            {model.problems.map((g) => (
              <Collapsible
                key={g.category}
                className="problem-group"
                data-category={g.category}
                chevronPosition="start"
                trigger={
                  <span className="ax-group-trigger">
                    <span className="problem-group-name">{g.category}</span>
                    <Badge label={String(g.items.length)} />
                  </span>
                }
              >
                {g.items.map((p, i) => (
                  <ProblemRow key={i} item={p} shown={p.site !== undefined && p.site === shownSite} onShowSite={model.onShowSite} />
                ))}
              </Collapsible>
            ))}
          </div>
        </section>
      )}
      <PanelHeader title="Counterexample" />
      <div id="cx-panel-body">
        <Counterexample model={model} />
      </div>
    </aside>
  );
}

/* ───────────────────────── page ───────────────────────── */

export function WorkbenchTopNav({ start, end }: { start?: ReactNode; end?: ReactNode }) {
  return (
    <TopNav
      label="Workspace navigation"
      heading={<TopNavHeading logo={<BrandMark />} heading="HybridLPL" headingHref="/" />}
      startContent={start}
      endContent={end}
    />
  );
}

function EngineeringPage({ model }: { model: EngineeringModel }) {
  return (
    <AppShell
      variant="surface"
      topNav={
        <WorkbenchTopNav
          start={
            <div className="ax-family-bar">
              <Selector
                id="fam-selector"
                label="Language family"
                isLabelHidden
                size="sm"
                width={220}
                value={model.familyId}
                options={model.families.map((f) => ({ value: f.id, label: f.label }))}
                onChange={(v) => v && model.onFamily(v)}
              />
              <OutcomeBadges outcomes={model.outcomes} />
            </div>
          }
          end={<Button id="btn-download-uvl" size="sm" label="Download augmented UVL" icon={downloadIcon} onClick={model.onDownloadUvl} />}
        />
      }
    >
      <EngineeringBody model={model} />
    </AppShell>
  );
}

function EngineeringBody({ model }: { model: EngineeringModel }) {
  return (
    <ResizableShell
      layoutId="engineering"
      left={<Configurator model={model} />}
      center={<Center model={model} />}
      right={<Compatibility model={model} />}
      leftLabel="Resize configurator"
      rightLabel="Resize compatibility panel"
    />
  );
}

/* ───────────────────────── loading and failure ───────────────────────── */

/** The engineering view before the families arrive: the same panels, with skeletons. */
function EngineeringLoadingPage() {
  return (
    <AppShell
      variant="surface"
      topNav={
        <WorkbenchTopNav
          start={
            <div className="ax-family-bar" aria-hidden="true">
              <Skeleton width={220} height={28} radius={2} />
              <span className="ax-outcomes">
                {[74, 92, 88, 104, 92].map((w, i) => (
                  <Skeleton key={i} width={w} height={20} radius="rounded" index={i} />
                ))}
              </span>
            </div>
          }
          end={<Skeleton width={196} height={28} radius={2} />}
        />
      }
    >
      <Busy label="Loading workspace" className="ax-busy-page">
        <ResizableShell
          layoutId="engineering"
          left={
            <aside className="ide-left ax-left" aria-label="Feature configurator">
              <PanelHeader title="Configurator" />
              <div className="sidebar-body ax-tree">
                <TreeSkeleton />
              </div>
            </aside>
          }
          center={
            <div className="ide-center ax-center">
              <div className="ax-tabbar ax-sk-tabs" aria-hidden="true">
                <Skeleton width={92} height={12} radius={2} />
                <Skeleton width={112} height={12} radius={2} index={1} />
                <Skeleton width={116} height={12} radius={2} index={2} />
              </div>
              <div className="center-viewport">
                <div className="fg-wrap">
                  <FeatureGraphSkeleton />
                </div>
              </div>
            </div>
          }
          right={
            <aside className="ide-right ax-right" aria-label="Compatibility summary">
              <PanelHeader title="Compatibility" end={<Skeleton width={88} height={20} radius="rounded" />} />
              <div className="props-section ax-action">
                <Skeleton width="100%" height={28} radius={2} />
              </div>
              <PanelHeader title="Problems" />
              <div className="ax-sk-problems">
                <RowsSkeleton widths={["38%", "92%", "80%", "44%", "88%"]} icon />
              </div>
              <PanelHeader title="Counterexample" />
              <div className="ax-sk-cx-host">
                <CounterexampleSkeleton label="Loading counterexample" />
              </div>
            </aside>
          }
          leftLabel="Resize configurator"
          rightLabel="Resize compatibility panel"
        />
      </Busy>
    </AppShell>
  );
}

/** A page-wide failure under the top navigation. */
export function FailurePage({ failure, start }: { failure: LoadFailure; start?: ReactNode }) {
  return (
    <AppShell variant="surface" topNav={<WorkbenchTopNav start={start} />}>
      <main className="ax-failure-page">
        <LoadError failure={failure} />
      </main>
    </AppShell>
  );
}

let root: Root | null = null;

/** Renders `page` (with the shared overlays and the Astryx theme) into the page's one React root. */
export function renderPage(appEl: HTMLElement, page: ReactNode): void {
  if (!root) {
    appEl.textContent = "";
    appEl.classList.add("ax-root");
    root = createRoot(appEl);
  }
  root.render(
    <Theme theme={neutralTheme} mode="light">
      {page}
      <Overlays />
    </Theme>,
  );
}

/** Renders (or re-renders) the interactive engineering view into `appEl`. */
export function renderEngineering(appEl: HTMLElement, model: EngineeringModel): void {
  renderPage(appEl, <EngineeringPage model={model} />);
}
export function renderEngineeringLoading(appEl: HTMLElement): void {
  renderPage(appEl, <EngineeringLoadingPage />);
}
export function renderEngineeringError(appEl: HTMLElement, failure: LoadFailure): void {
  renderPage(appEl, <FailurePage failure={failure} />);
}
