/**
 * Interactive product editor chrome in the Astryx design system: top navigation (family, product
 * features, link back to the configurator), the toolbar of quick edit forms, the resizable body and
 * the "Selected Element" inspector.
 *
 * client.ts keeps all editing logic. It renders this chrome once (`renderProduct`, synchronous, so the
 * vanilla code finds `#editor-host`, `#bottom-diags`, `#problem-count-badge` and `#lsp-status` right
 * after the call), fills the editor host with the Sprotty diagram and the Monaco editors itself, and
 * updates the inspector with `setInspector` after every store refresh. The ids and the text of the
 * vanilla UI are kept (the browser end-to-end tests drive them).
 *
 * The compact view (?compact=1, used for the paper's figures) does not use this file.
 */
import { type ComponentType, memo, type ReactNode, type SVGProps, useEffect, useState, useSyncExternalStore } from "react";
import { flushSync } from "react-dom";
import { createRoot, type Root } from "react-dom/client";
import { Theme } from "@astryxdesign/core/theme";
import { neutralTheme } from "@astryxdesign/theme-neutral/built";
import { TabList, Tab } from "@astryxdesign/core/TabList";
import { Icon } from "@astryxdesign/core/Icon";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { AppShell } from "@astryxdesign/core/AppShell";
import { Toolbar } from "@astryxdesign/core/Toolbar";
import { Selector } from "@astryxdesign/core/Selector";
import { TextInput } from "@astryxdesign/core/TextInput";
import { NumberInput } from "@astryxdesign/core/NumberInput";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import { Button } from "@astryxdesign/core/Button";
import { Badge } from "@astryxdesign/core/Badge";
import { Banner } from "@astryxdesign/core/Banner";
import { Token } from "@astryxdesign/core/Token";
import { Divider } from "@astryxdesign/core/Divider";
import { EmptyState } from "@astryxdesign/core/EmptyState";
import { Text } from "@astryxdesign/core/Text";
import { Field } from "@astryxdesign/core/Field";
import { ResizableShell } from "./shell.tsx";
import { FailurePage, PanelHeader, renderPage, WorkbenchTopNav } from "./engineering.tsx";
import { Busy, DiagramSkeleton, InspectorSkeleton, type LoadFailure, LoadError, TextEditorSkeleton, ToolbarSkeleton } from "./skeletons.tsx";

/* ───────────────────────── models (built by client.ts) ───────────────────────── */

export interface ToolbarModel {
  nodeTypes: { value: string; label: string }[];
  canRename: boolean;
  edgeTypes: { value: string; label: string }[];
  refTools: { value: string; label: string }[];
  canConnect: boolean;
  canDisconnect: boolean;
  canDelete: boolean;
  createNode: (nodeTypeId: string, name: string) => void;
  rename: (id: string, name: string) => void;
  createEdge: (edgeTypeId: string, sourceId: string, targetId: string, label: string) => void;
  connect: (mappingId: string, sourceId: string, targetId: string) => void;
  disconnect: (mappingId: string, sourceId: string, targetId: string) => void;
  deleteObject: (id: string) => void;
}

export interface ProductChrome {
  familyLabel: string;
  isOverride: boolean;
  features: string[];
  configuratorHref: string;
  /** Quick edit forms; null for a textual-only product. */
  toolbar: ToolbarModel | null;
  editorClass: string;
  lspStatusText: string;
}

export interface InspectorAttr {
  fieldId: string;
  name: string;
  type: string;
  value: string | number | boolean | undefined;
  editable: boolean;
  edited: boolean;
}
export type InspectorRef =
  | {
      kind: "single";
      fieldId: string;
      name: string;
      current?: string;
      options: { value: string; label: string }[];
      canConnect: boolean;
    }
  | {
      kind: "many";
      fieldId: string;
      name: string;
      mult: string;
      chips: { id: string; name: string }[];
      canDisconnect: boolean;
      addable: { value: string; label: string }[];
      canConnect: boolean;
    };
export interface InspectorModel {
  alerts: string[];
  object?: {
    id: string;
    attrs: InspectorAttr[];
    refs: InspectorRef[];
    referencedBy: { label: string; objId: string; text: string }[];
  };
  storeJson: string;
  onSelect: (id: string) => void;
  /** Commits a label edit (rename) if the value is non-empty and changed. */
  onCommit: (attr: string, value: string) => void;
  onConnect: (refName: string, targetId: string) => void;
  onDisconnect: (refName: string, targetId: string) => void;
}

/* ───────────────────────── toolbar ───────────────────────── */

/** The value of a quick-form input, read from the DOM like the vanilla ribbon (tests set it directly). */
const inputValue = (id: string) => (document.getElementById(id) as HTMLInputElement | null)?.value ?? "";

function QuickInput({ id, label, width }: { id: string; label: string; width: number }) {
  const [value, setValue] = useState("");
  return (
    <TextInput id={id} label={label} isLabelHidden placeholder={label} value={value} onChange={setValue} width={width} />
  );
}

const ProductToolbar = memo(function ProductToolbar({ model }: { model: ToolbarModel }) {
  const [nodeType, setNodeType] = useState(model.nodeTypes[0]?.value ?? "");
  const [edgeType, setEdgeType] = useState(model.edgeTypes[0]?.value ?? "");
  const [refTool, setRefTool] = useState(model.refTools[0]?.value ?? "");
  const groups: ReactNode[] = [];
  if (model.nodeTypes.length) {
    groups.push(
      <span className="ax-tool-group" key="node">
        <Selector id="create-node-type" label="Node type" isLabelHidden width={112} value={nodeType} options={model.nodeTypes} onChange={(v) => v && setNodeType(v)} />
        <QuickInput id="create-node-name" label="Name" width={96} />
        <Button id="btn-create-node" variant="primary" label="+ Node" onClick={() => model.createNode(nodeType, inputValue("create-node-name"))} />
      </span>,
    );
  }
  if (model.canRename) {
    groups.push(
      <span className="ax-tool-group" key="rename">
        <QuickInput id="rename-node-id" label="ID" width={72} />
        <QuickInput id="rename-node-name" label="New name" width={96} />
        <Button id="btn-rename-node" label="Rename" onClick={() => model.rename(inputValue("rename-node-id"), inputValue("rename-node-name"))} />
      </span>,
    );
  }
  if (model.edgeTypes.length) {
    groups.push(
      <span className="ax-tool-group" key="edge">
        <Selector id="create-edge-type" label="Edge type" isLabelHidden width={124} value={edgeType} options={model.edgeTypes} onChange={(v) => v && setEdgeType(v)} />
        <QuickInput id="edge-source-id" label="Source" width={72} />
        <QuickInput id="edge-target-id" label="Target" width={72} />
        <QuickInput id="edge-label-val" label="Attr" width={64} />
        <Button
          id="btn-create-edge"
          label="+ Edge"
          onClick={() => model.createEdge(edgeType, inputValue("edge-source-id"), inputValue("edge-target-id"), inputValue("edge-label-val"))}
        />
      </span>,
    );
  }
  if (model.refTools.length) {
    groups.push(
      <span className="ax-tool-group" key="ref">
        <Selector id="refedge-type" label="Reference" isLabelHidden width={150} value={refTool} options={model.refTools} onChange={(v) => v && setRefTool(v)} />
        <QuickInput id="refedge-source-id" label="Owner" width={72} />
        <QuickInput id="refedge-target-id" label="Target" width={72} />
        {model.canConnect && (
          <Button id="btn-connect-reference" label="Connect" onClick={() => model.connect(refTool, inputValue("refedge-source-id"), inputValue("refedge-target-id"))} />
        )}
        {model.canDisconnect && (
          <Button id="btn-disconnect-reference" label="Disconnect" onClick={() => model.disconnect(refTool, inputValue("refedge-source-id"), inputValue("refedge-target-id"))} />
        )}
      </span>,
    );
  }
  if (model.canDelete) {
    groups.push(
      <span className="ax-tool-group" key="delete">
        <QuickInput id="delete-object-id" label="ID" width={72} />
        <Button id="btn-delete-object" variant="destructive" label="Delete" onClick={() => model.deleteObject(inputValue("delete-object-id"))} />
      </span>,
    );
  }
  const withDividers: ReactNode[] = [];
  groups.forEach((g, i) => {
    if (i > 0) withDividers.push(<Divider key={`d${i}`} orientation="vertical" />);
    withDividers.push(g);
  });
  return (
    <div className="ax-toolbar">
      <Toolbar label="Workbench toolbar" size="sm" gap={2} dividers={["bottom"]} startContent={<>{withDividers}</>} />
    </div>
  );
});

/* ───────────────────────── inspector ───────────────────────── */

function AttrField({ attr, onCommit }: { attr: InspectorAttr; onCommit: InspectorModel["onCommit"] }) {
  const initial = attr.value === undefined ? "" : String(attr.value);
  const [text, setText] = useState(initial);
  useEffect(() => setText(initial), [initial]);
  const cls = `prop-field${attr.edited ? " prop-edited" : ""}`;
  if (attr.type === "Boolean") {
    return (
      <div className={cls}>
        <CheckboxInput label={attr.name} value={Boolean(attr.value)} isDisabled={!attr.editable} size="sm" />
      </div>
    );
  }
  if (attr.type === "Int") {
    return (
      <div className={cls}>
        <NumberInput
          id={attr.fieldId}
          label={attr.name}
          size="sm"
          value={attr.value === undefined || attr.value === "" ? null : Number(attr.value)}
          isReadOnly={!attr.editable}
          onChange={(v) => onCommit(attr.name, String(v))}
        />
      </div>
    );
  }
  return (
    <div className={cls}>
      <TextInput
        id={attr.fieldId}
        label={attr.name}
        size="sm"
        value={text}
        isReadOnly={!attr.editable}
        onChange={setText}
        onEnter={() => (document.getElementById(attr.fieldId) as HTMLInputElement | null)?.blur()}
        {...({ onBlur: () => attr.editable && onCommit(attr.name, text) } as Record<string, unknown>)}
        status={attr.edited ? { type: "success" } : undefined}
      />
    </div>
  );
}

function RefField({ r, model }: { r: InspectorRef; model: InspectorModel }) {
  const [adding, setAdding] = useState<string | null>(null);
  if (r.kind === "single") {
    return (
      <div className="prop-field">
        <Selector
          id={r.fieldId}
          label={r.name}
          size="sm"
          value={r.current}
          placeholder=" "
          options={r.options}
          isDisabled={!r.canConnect}
          onChange={(v) => v && model.onConnect(r.name, v)}
        />
      </div>
    );
  }
  const addValue = adding && r.addable.some((o) => o.value === adding) ? adding : r.addable[0]?.value;
  return (
    <div className="prop-field">
      <Field label={`${r.name} [${r.mult}]`} inputID={`${r.fieldId}-list`}>
        <div className="ref-chips ax-ref-chips" id={`${r.fieldId}-list`} data-ref-name={r.name}>
          {r.chips.length ? (
            r.chips.map((c) => (
              <span key={c.id} data-ref-target={c.id}>
                <Token
                  size="sm"
                  color="blue"
                  label={c.name}
                  onClick={() => model.onSelect(c.id)}
                  onRemove={r.canDisconnect ? () => model.onDisconnect(r.name, c.id) : undefined}
                />
              </span>
            ))
          ) : (
            <Text color="secondary" size="sm">none</Text>
          )}
        </div>
      </Field>
      {r.canConnect && r.addable.length > 0 && addValue && (
        <div className="ref-add-row">
          <Selector id={r.fieldId} label={`Add ${r.name}`} isLabelHidden size="sm" value={addValue} options={r.addable} onChange={(v) => v && setAdding(v)} />
          <Button size="sm" label="Add" onClick={() => model.onConnect(r.name, addValue)} />
        </div>
      )}
    </div>
  );
}

function Inspector({ model }: { model: InspectorModel | null }) {
  if (!model) return <InspectorSkeleton />;
  const o = model.object;
  return (
    <>
      {model.alerts.length > 0 && (
        <div className="props-section ax-alerts">
          {model.alerts.map((a, i) => {
            const [title, ...rest] = a.split(": ");
            return <Banner key={i} status="error" title={`${title}:`} description={rest.join(": ")} collapsible={false} />;
          })}
        </div>
      )}
      {o ? (
        <div className="props-section ax-props" key={o.id}>
          <div className="prop-field">
            <TextInput id={`prop-id-${o.id}`} label="ID" size="sm" value={o.id} isReadOnly />
          </div>
          {o.attrs.map((a) => (
            <AttrField key={a.fieldId} attr={a} onCommit={model.onCommit} />
          ))}
          {o.refs.map((r) => (
            <RefField key={r.fieldId} r={r} model={model} />
          ))}
          {o.referencedBy.length > 0 && (
            <>
              <Divider label="Referenced by" />
              {o.referencedBy.map((rel, i) => (
                <div className="prop-field ax-rel" key={i}>
                  <Text type="label" size="xsm" color="secondary">{rel.label}</Text>
                  <Button size="sm" variant="secondary" label={rel.text} onClick={() => model.onSelect(rel.objId)} width="100%" />
                </div>
              ))}
            </>
          )}
        </div>
      ) : (
        <div className="props-section">
          <EmptyState isCompact title="No element selected" description="Select an element in the diagram to edit its properties." />
        </div>
      )}
      <span hidden>{model.storeJson}</span>
    </>
  );
}

/* ───────────────────────── page ───────────────────────── */

let inspector: InspectorModel | null = null;
const listeners = new Set<() => void>();
/** Shows the inspector for the latest store state. */
export function setInspector(model: InspectorModel): void {
  inspector = model;
  listeners.forEach((l) => l());
}
function useInspector() {
  return useSyncExternalStore(
    (l) => {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    () => inspector,
  );
}

function InspectorPanel() {
  const model = useInspector();
  return (
    <aside className="ide-right ax-right" aria-label="Selected element properties">
      <PanelHeader title="Selected Element" />
      <div id="semantic-summary" className="ax-inspector">
        <Inspector model={model} />
      </div>
    </aside>
  );
}

/** Editor host and Problems bar: React renders them once; the vanilla editor code owns their content. */
const EditorCenter = memo(function EditorCenter({ editorClass, lspStatusText }: { editorClass: string; lspStatusText: string }) {
  return (
    <div className="ide-center ax-center" role="region" aria-label="Editors">
      <div id="editor-host" className={editorClass} />
      <section className="ide-bottom editor-bottom" aria-label="Diagnostics panel">
        <div className="bottom-heading">
          <Text type="label" size="xsm" color="secondary" weight="semibold">Problems</Text>{" "}
          <Badge variant="error" label={<span id="problem-count-badge">0</span>} />
          <span id="lsp-status" hidden>{lspStatusText}</span>
        </div>
        <div id="bottom-diags" className="bottom-content" />
      </section>
    </div>
  );
});

function ProductPage({ chrome }: { chrome: ProductChrome }) {
  return (
    <AppShell
      variant="surface"
      topNav={
        <WorkbenchTopNav
          start={
            <span className="ax-breadcrumb">
              <span aria-hidden="true" className="ax-crumb-sep">/</span>
              <Text weight="semibold">{chrome.familyLabel}</Text>
              {chrome.isOverride && <Badge variant="warning" label="Experimental override" />}
            </span>
          }
          end={
            <span className="ax-product-end">
              <span className="product-chips ax-chips" aria-label="Product features">
                {chrome.features.map((f) => (
                  <Token key={f} size="sm" color="blue" label={f} />
                ))}
              </span>
              <Button size="sm" variant="ghost" label="Configurator" href={chrome.configuratorHref} />
            </span>
          }
        />
      }
    >
      <div className="ax-product-body">
        {chrome.toolbar ? (
          <ProductToolbar model={chrome.toolbar} />
        ) : (
          <div className="ax-toolbar">
            <Toolbar label="Workbench toolbar" size="sm" dividers={["bottom"]} startContent={<Text color="secondary">Textual-only synchronized product</Text>} />
          </div>
        )}
        <ResizableShell
          layoutId="product"
          center={<EditorCenter editorClass={chrome.editorClass} lspStatusText={chrome.lspStatusText} />}
          right={<InspectorPanel />}
          rightLabel="Resize properties panel"
        />
      </div>
    </AppShell>
  );
}

/** Renders the product editor chrome synchronously into `appEl`. */
export function renderProduct(appEl: HTMLElement, chrome: ProductChrome): void {
  flushSync(() => renderPage(appEl, <ProductPage chrome={chrome} />));
}

/* ───────────────────────── loading and failure ───────────────────────── */

/** The product editor before its definition arrives: the same chrome and panes, with skeletons. */
function ProductLoadingPage() {
  return (
    <AppShell
      variant="surface"
      topNav={
        <WorkbenchTopNav
          start={
            <span className="ax-breadcrumb" aria-hidden="true">
              <span className="ax-crumb-sep">/</span>
              <Skeleton width={128} height={14} radius={2} />
            </span>
          }
          end={
            <span className="ax-product-end" aria-hidden="true">
              <span className="ax-chips">
                {[64, 84, 96, 72].map((w, i) => (
                  <Skeleton key={i} width={w} height={20} radius={2} index={i} />
                ))}
              </span>
              <Skeleton width={96} height={28} radius={2} />
            </span>
          }
        />
      }
    >
      <Busy label="Loading product editor" className="ax-product-body">
        <div className="ax-toolbar ax-sk-toolbar-wrap">
          <ToolbarSkeleton />
        </div>
        <ResizableShell
          layoutId="product"
          center={
            <div className="ide-center ax-center">
              <div className="editor-split ax-sk-editors">
                <div className="editor-pane">
                  <PaneTabsSkeleton />
                  <div className="ax-pane-stage">
                    <DiagramSkeleton />
                  </div>
                </div>
                <div className="editor-pane">
                  <PaneTabsSkeleton />
                  <div className="ax-pane-stage">
                    <TextEditorSkeleton />
                  </div>
                </div>
              </div>
              <section className="ide-bottom editor-bottom">
                <div className="bottom-heading">
                  <Text type="label" size="xsm" color="secondary" weight="semibold">Problems</Text>
                </div>
              </section>
            </div>
          }
          right={
            <aside className="ide-right ax-right" aria-label="Selected element properties">
              <PanelHeader title="Selected Element" />
              <div className="ax-inspector">
                <InspectorSkeleton />
              </div>
            </aside>
          }
          rightLabel="Resize properties panel"
        />
      </Busy>
    </AppShell>
  );
}
function PaneTabsSkeleton() {
  return (
    <div className="tab-bar ax-sk-pane-tabs" aria-hidden="true">
      <Skeleton width={64} height={12} radius={2} />
    </div>
  );
}

export function renderProductLoading(appEl: HTMLElement): void {
  flushSync(() => renderPage(appEl, <ProductLoadingPage />));
}
/** The product editor could not be opened: a page-wide failure with the way back. */
export function renderProductError(appEl: HTMLElement, failure: LoadFailure, familyLabel?: string): void {
  renderPage(
    appEl,
    <FailurePage
      failure={failure}
      start={
        familyLabel ? (
          <span className="ax-breadcrumb">
            <span aria-hidden="true" className="ax-crumb-sep">/</span>
            <Text weight="semibold">{familyLabel}</Text>
          </span>
        ) : undefined
      }
    />,
  );
}

/* ───────────────────────── editor panes (mounted by client.ts into its pane elements) ───────────────────────── */

const paneRoots = new WeakMap<Element, Root>();
/** Renders `node` (themed) into a vanilla element owned by client.ts, reusing the element's root. */
function renderInto(el: Element, node: ReactNode): Root {
  let r = paneRoots.get(el);
  if (!r) {
    r = createRoot(el);
    paneRoots.set(el, r);
  }
  flushSync(() =>
    r!.render(
      <Theme theme={neutralTheme} mode="light">
        {node}
      </Theme>,
    ),
  );
  return r;
}

/**
 * Covers a pane's stage with its skeleton (diagram or text editor) or, after a failure, with the
 * failure; returns the function that removes it once the content is shown.
 */
export function mountPaneState(
  stage: HTMLElement,
  state: { kind: "diagram" | "text"; label?: string } | { kind: "error"; failure: LoadFailure },
): () => void {
  stage.querySelector(":scope > .ax-pane-state")?.remove();
  const el = document.createElement("div");
  el.className = "ax-pane-state";
  stage.appendChild(el);
  const r = renderInto(
    el,
    state.kind === "error" ? (
      <LoadError isCompact failure={state.failure} />
    ) : state.kind === "diagram" ? (
      <DiagramSkeleton />
    ) : (
      <TextEditorSkeleton label={state.label} />
    ),
  );
  return () => {
    r.unmount();
    paneRoots.delete(el);
    el.remove();
  };
}

export interface PaneTabsModel {
  label: string;
  /** Id of the pane's stage (the tab panel). */
  panelId: string;
  /** Owner picker of a fragment document (owners of the document's class). */
  owner?: {
    id: string;
    value: string;
    options: { value: string; label: string }[];
    onChange: (ownerId: string) => void;
  };
}
/** The tab strip of an editor pane (Astryx TabList, plus the owner Selector of a fragment document). */
export function renderPaneTabs(el: HTMLElement, model: PaneTabsModel): void {
  renderInto(
    el,
    <>
      <div className="ax-pane-tabs">
        <TabList role="tablist" aria-label={`${model.label} pane`} value="only" onChange={() => {}} size="sm">
          <Tab value="only" label={model.label} panelId={model.panelId} />
        </TabList>
      </div>
      {model.owner && (
        <span className="ax-pane-end">
          <Text type="label" size="sm" color="secondary" aria-hidden="true">Owner</Text>
          <Selector
            id={model.owner.id}
            label="Owner"
            isLabelHidden
            size="sm"
            width={200}
            value={model.owner.value || undefined}
            placeholder="No owner"
            options={model.owner.options}
            isDisabled={!model.owner.options.length}
            onChange={(v) => v && model.owner!.onChange(v)}
          />
        </span>
      )}
    </>,
  );
}

/* ───────────────────────── Sprotty tool palette ───────────────────────── */

export interface PaletteModel {
  nodes: { id: string; cls: string }[];
  edges: { id: string; cls: string }[];
  refTools: { tool: "connect" | "disconnect"; mappingId: string; reference: string; tip: string }[];
  canDelete: boolean;
  onNode: (id: string, cls: string) => void;
  onEdge: (id: string, cls: string) => void;
  onRefTool: (tool: "connect" | "disconnect", mappingId: string) => void;
  onDelete: () => void;
}

const glyph = (draw: ReactNode, stroke: string, extra: SVGProps<SVGSVGElement> = {}): ComponentType<SVGProps<SVGSVGElement>> =>
  function PaletteGlyph(props: SVGProps<SVGSVGElement>) {
    return (
      <svg viewBox="0 0 16 16" fill="none" stroke={stroke} strokeWidth={1.6} aria-hidden="true" {...extra} {...props}>
        {draw}
      </svg>
    );
  };
const NodeGlyph = glyph(<rect x="1.5" y="3.5" width="13" height="9" rx="2.5" fill="#dbeafe" />, "#2563eb");
const EdgeGlyph = glyph(<path d="M2 12L13 4M9 3.5h4.5V8" />, "#334155");
const ConnectGlyph = glyph(<path d="M2 12L13 4" />, "#334155", { strokeDasharray: "2.5 2" });
const DisconnectGlyph = glyph(<path d="M2 12L13 4" />, "#dc2626", { strokeDasharray: "2.5 2" });
const DeleteGlyph = glyph(<path d="M4 4l8 8M12 4l-8 8" />, "#dc2626");

function Palette({ model }: { model: PaletteModel }) {
  const btn = (key: string, label: string, icon: ComponentType<SVGProps<SVGSVGElement>>, onClick: () => void, data: Record<string, string>, tooltip?: string) => (
    <Button
      key={key}
      className="palette-tool ax-palette-btn"
      size="sm"
      variant="ghost"
      label={label}
      icon={<Icon icon={icon} size="sm" />}
      tooltip={tooltip}
      onClick={onClick}
      {...data}
    />
  );
  return (
    <div className="ax-palette" role="toolbar" aria-orientation="vertical" aria-label="Diagram palette">
      <div className="palette-head">
        <Text type="label" size="xsm" color="secondary" weight="semibold">Palette</Text>
      </div>
      {model.nodes.map((n) => btn(`n:${n.id}`, n.cls, NodeGlyph, () => model.onNode(n.id, n.cls), { "data-pal-node": n.id, "data-pal-cls": n.cls }, `New ${n.cls}: asks for its name`))}
      {model.edges.map((e) =>
        btn(`e:${e.id}`, e.cls, EdgeGlyph, () => model.onEdge(e.id, e.cls), { "data-pal-edge": e.id, "data-pal-cls": e.cls }, `${e.cls}: click the source node, then the target node`),
      )}
      {model.refTools.map((r) =>
        btn(
          `r:${r.tool}:${r.mappingId}`,
          r.tool === "connect" ? r.reference : `− ${r.reference}`,
          r.tool === "connect" ? ConnectGlyph : DisconnectGlyph,
          () => model.onRefTool(r.tool, r.mappingId),
          { "data-pal-ref-tool": r.tool, "data-pal-ref-mapping": r.mappingId },
          r.tip,
        ),
      )}
      <div className="palette-hint" id="palette-ref-hint" role="status" aria-live="polite" hidden />
      {model.canDelete && btn("delete", "Delete", DeleteGlyph, model.onDelete, { "data-pal-delete": "1" }, "Delete the selected element")}
    </div>
  );
}

/** Renders the palette (Astryx buttons and tooltips) into the Sprotty UI extension's container. */
export function renderPalette(el: HTMLElement, model: PaletteModel): void {
  renderInto(el, <Palette model={model} />);
}
