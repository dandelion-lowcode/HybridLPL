/**
 * Phase 5 browser evidence: supported cross-notation editing operations of generated hybrid editors.
 *
 * Every operation is performed through the generated editor in a real WebView: graphical operations
 * use the editor's controls, textual operations edit the Monaco text. The authoritative semantic
 * model (the Ecore session store) is inspected afterwards. Waits poll explicit conditions; there are
 * no fixed sleeps. One row is recorded per operation in editor_operations.csv / .json.
 */
import fs from "node:fs";
import path from "node:path";
import { startWorkbenchServer, getOrCreateSession, resetSession, type SemanticObject } from "./server.js";
import { RESULTS } from "./paths.js";

// HLPL_E2E_OUT redirects every output (trial runs must not overwrite the evidence package).
const OUT = process.env.HLPL_E2E_OUT ? path.resolve(process.env.HLPL_E2E_OUT) : RESULTS;
const SHOTS = path.join(OUT, "screenshots");
const RQ1 = path.join(OUT, "rq1");

interface Row {
  language_product: string;
  configuration: string;
  operation: string;
  source_notation: string;
  target_notation: string;
  expected_semantic_change: string;
  observed_semantic_change: string;
  identity_preserved: string;
  unrelated_information_preserved: string;
  view_updated: string;
  result: string;
}
const rows: Row[] = [];
let failures = 0;

async function waitFor(cond: () => boolean | Promise<boolean>, what: string, timeoutMs = 8000): Promise<void> {
  const start = Date.now();
  for (;;) {
    if (await cond()) return;
    if (Date.now() - start > timeoutMs) throw new Error(`timeout waiting for: ${what}`);
    await new Promise((r) => setTimeout(r, 25));
  }
}

class Editor {
  constructor(
    public view: Bun.WebView,
    public port: number,
    public family: string,
    public cfg: string
  ) {}
  get sess() {
    return getOrCreateSession(this.family, this.cfg);
  }
  objs(): SemanticObject[] {
    return JSON.parse(JSON.stringify(this.sess.objects));
  }
  byName(cls: string, name: string) {
    return this.sess.objects.find((o) => o.className === cls && o.attrs.name === name);
  }
  async open(textual: boolean) {
    resetSession(this.family, this.cfg);
    await this.view.navigate(`http://127.0.0.1:${this.port}/product/${this.family}/${this.cfg}`);
    await waitFor(
      async () => (await this.view.evaluate(`document.getElementById('lsp-status')?.textContent`)) === (textual ? "LSP Connected" : "Graphical-only"),
      "product ready"
    );
  }
  async setValue(id: string, v: string) {
    await this.view.evaluate(`document.getElementById(${JSON.stringify(id)}).value = ${JSON.stringify(v)}`);
  }
  async summary(): Promise<string> {
    return (await this.view.evaluate(`document.getElementById('semantic-summary')?.textContent ?? ''`)) as string;
  }
  async text(): Promise<string> {
    return (await this.view.evaluate(`window.__workbench.getText()`)) as string;
  }
  async markers(): Promise<string[]> {
    const m = (await this.view.evaluate(`window.__workbench.getMarkers().map(x => x.message)`)) as string[];
    return m;
  }
  async diagramHas(name: string, id: string): Promise<boolean> {
    return (await this.view.evaluate(`(document.getElementById('sprotty-container')?.textContent ?? '').includes(${JSON.stringify(`${name} (${id})`)})`)) as boolean;
  }
  /** True once the diagram shows (or, with present=false, no longer shows) the object. */
  async diagramShows(name: string, id: string, present = true): Promise<boolean> {
    try {
      await waitFor(async () => (await this.diagramHas(name, id)) === present, `diagram ${present ? "shows" : "hides"} ${name}`, 4000);
      return true;
    } catch {
      return false;
    }
  }
  /** True once the semantic summary shown in the editor contains the text. */
  async summaryShows(text: string): Promise<boolean> {
    try {
      await waitFor(async () => (await this.summary()).includes(text), `summary shows ${text}`, 4000);
      return true;
    } catch {
      return false;
    }
  }
  async createNode(name: string) {
    const before = this.sess.objects.length;
    await this.setValue("create-node-name", name);
    await this.view.click("#btn-create-node");
    await this.settleGraphical(before, name);
  }
  async createEdge(src: string, tgt: string, label = "") {
    const before = this.sess.objects.length;
    await this.setValue("edge-source-id", src);
    await this.setValue("edge-target-id", tgt);
    await this.setValue("edge-label-val", label);
    await this.view.click("#btn-create-edge");
    await waitFor(() => this.sess.objects.length > before, "edge created");
  }
  async rename(id: string, name: string) {
    await this.setValue("rename-node-id", id);
    await this.setValue("rename-node-name", name);
    await this.view.click("#btn-rename-node");
    await waitFor(() => this.sess.objects.find((o) => o.id === id)?.attrs.name === name, "renamed");
  }
  async deleteObject(id: string) {
    await this.setValue("delete-object-id", id);
    await this.view.click("#btn-delete-object");
  }
  async settleGraphical(before: number, name: string) {
    await waitFor(() => this.sess.objects.length > before || this.sess.lastValidationErrors.length > 0, `node ${name} accepted or rejected`);
  }
  async setText(t: string) {
    await this.view.evaluate(`window.__workbench.setText(${JSON.stringify(t)})`);
  }
  async lspSettled() {
    // diagnostics are published after every document change; wait until the log shows one for the current text
    const n = this.sess.lspLog.length;
    await waitFor(() => this.sess.lspLog.length > n, "language server processed the edit");
  }
}

/** The generated text puts a space before ';'; compare without it. */
const norm = (t: string) => t.replace(/\s+;/g, ";");
/** The grammar lists all states before all transitions. */
function withState(text: string, name: string): string {
  const lines = text.split("\n");
  const last = lines.map((l) => l.startsWith("state ")).lastIndexOf(true);
  lines.splice(last + 1, 0, `state ${name}`);
  return lines.join("\n");
}

function same<T>(a: T, b: T) {
  return JSON.stringify(a) === JSON.stringify(b);
}

async function step(
  ed: Editor,
  op: string,
  src: string,
  tgt: string,
  expected: string,
  fn: () => Promise<{ observed: string; identity?: boolean; unrelated?: boolean; view?: boolean }>
) {
  let r: Row;
  try {
    const out = await fn();
    const ok = out.identity !== false && out.unrelated !== false && out.view !== false;
    r = {
      language_product: ed.family,
      configuration: ed.cfg,
      operation: op,
      source_notation: src,
      target_notation: tgt,
      expected_semantic_change: expected,
      observed_semantic_change: out.observed,
      identity_preserved: out.identity === undefined ? "n/a" : String(out.identity),
      unrelated_information_preserved: out.unrelated === undefined ? "n/a" : String(out.unrelated),
      view_updated: out.view === undefined ? "n/a" : String(out.view),
      result: ok ? "PASS" : "FAIL",
    };
  } catch (e) {
    r = {
      language_product: ed.family,
      configuration: ed.cfg,
      operation: op,
      source_notation: src,
      target_notation: tgt,
      expected_semantic_change: expected,
      observed_semantic_change: `error: ${(e as Error).message}`,
      identity_preserved: "false",
      unrelated_information_preserved: "false",
      view_updated: "false",
      result: "FAIL",
    };
  }
  if (r.result !== "PASS") failures++;
  rows.push(r);
  console.log(`${r.result} ${ed.family}/${ed.cfg}: ${op}`);
}

function unsupported(ed: Editor, op: string, src: string, tgt: string, reason: string) {
  rows.push({
    language_product: ed.family, configuration: ed.cfg, operation: op, source_notation: src, target_notation: tgt,
    expected_semantic_change: "not offered", observed_semantic_change: reason, identity_preserved: "n/a",
    unrelated_information_preserved: "n/a", view_updated: "n/a", result: "UNSUPPORTED_BY_DESIGN",
  }); // fmt: skip
  console.log(`UNSUPPORTED_BY_DESIGN ${ed.family}/${ed.cfg}: ${op}`);
}

/** Screenshot once the diagram shows every named object of the committed model. */
async function shot(ed: Editor, name: string) {
  for (const o of ed.sess.objects) {
    if (o.attrs.name !== undefined && !(await ed.diagramShows(String(o.attrs.name), o.id))) {
      throw new Error(`diagram does not show ${o.id}`);
    }
  }
  fs.mkdirSync(SHOTS, { recursive: true });
  await Bun.write(path.join(SHOTS, name), await ed.view.screenshot({ format: "png" }));
}

async function main() {
  const { server, port } = await startWorkbenchServer(0);
  try {
    await using view = new Bun.WebView({ width: 1280, height: 800 });
    await view.navigate(`http://127.0.0.1:${port}/`);

    // ------------------------------------------------------------------------------------------
    // 1. Complementary product: graphical states, textual transitions
    // ------------------------------------------------------------------------------------------
    {
      const ed = new Editor(view, port, "statemachine_hier", "complementary");
      await ed.open(true);
      await step(ed, "create states", "graphical", "textual", "two states; textual reference resolves to their identity", async () => {
        await ed.createNode("Idle");
        await ed.createNode("Running");
        const [a, b] = [ed.byName("State", "Idle")!, ed.byName("State", "Running")!];
        await ed.setText("transition Idle -> Running;\n");
        await waitFor(() => ed.sess.objects.some((o) => o.className === "Transition"), "transition committed");
        const t = ed.sess.objects.find((o) => o.className === "Transition")!;
        return {
          observed: `transition ${t.id} refs ${JSON.stringify(t.refs)}`,
          identity: t.refs.source === a.id && t.refs.target === b.id && ed.byName("State", "Idle")!.id === a.id,
          view: await ed.diagramShows("Idle", a.id),
        };
      });
      await shot(ed, "complementary_product.png");
    }

    // ------------------------------------------------------------------------------------------
    // 2. Overlapping product: the full operation matrix
    // ------------------------------------------------------------------------------------------
    {
      const ed = new Editor(view, port, "statemachine_hier", "overlapping");
      await ed.open(true);
      let s1 = "", s2 = "", t1 = "";

      await step(ed, "object creation", "graphical", "textual", "State Idle exists and is shown in the text", async () => {
        await ed.createNode("Idle");
        s1 = ed.byName("State", "Idle")!.id;
        await waitFor(async () => (await ed.text()).includes("state Idle"), "text shows state Idle");
        return { observed: `state ${s1}`, view: (await ed.text()).includes("state Idle") && (await ed.diagramShows("Idle", s1)) };
      });
      await step(ed, "object creation (second state, edge)", "graphical", "textual", "State Running and a transition between the states", async () => {
        await ed.createNode("Running");
        s2 = ed.byName("State", "Running")!.id;
        await ed.createEdge(s1, s2);
        t1 = ed.sess.objects.find((o) => o.className === "Transition")!.id;
        await waitFor(async () => norm(await ed.text()).includes("transition Idle -> Running;"), "text shows the transition");
        return { observed: `transition ${t1}`, view: true };
      });
      await shot(ed, "overlapping_product.png");
      await shot(ed, "edit_before.png");

      await step(ed, "attribute modification", "graphical", "textual", "rename Idle to Ready keeps identities and references", async () => {
        const before = ed.objs();
        await ed.rename(s1, "Ready");
        await waitFor(async () => (await ed.text()).includes("state Ready"), "text shows Ready");
        const t = ed.sess.objects.find((o) => o.id === t1)!;
        return {
          observed: `state ${s1} renamed; transition ${t1} refs ${JSON.stringify(t.refs)}`,
          identity: ed.sess.objects.length === before.length && t.refs.source === s1 && ed.sess.objects.every((o) => before.some((b) => b.id === o.id)),
          unrelated: same(ed.sess.objects.find((o) => o.id === s2)!.attrs, { name: "Running" }),
          view: norm(await ed.text()).includes("transition Ready -> Running;"),
        };
      });
      await shot(ed, "edit_after.png");

      await step(ed, "object creation", "textual", "graphical", "a new state appears in the model and the diagram; existing identities unchanged", async () => {
        const before = ed.objs();
        await ed.setText(withState(await ed.text(), "Done"));
        await waitFor(() => !!ed.byName("State", "Done"), "state Done committed");
        const done = ed.byName("State", "Done")!;
        await waitFor(() => ed.diagramHas("Done", done.id), "diagram shows Done");
        return {
          observed: `state ${done.id}`,
          identity: before.every((b) => same(b, ed.sess.objects.find((o) => o.id === b.id))),
          view: await ed.diagramShows("Done", done.id),
        };
      });
      await step(ed, "attribute modification", "textual", "graphical", "rename Running to Active keeps the object and its transition", async () => {
        const text = (await ed.text()).replaceAll("Running", "Active");
        await ed.setText(text);
        await waitFor(() => ed.sess.objects.find((o) => o.id === s2)?.attrs.name === "Active", "renamed in model");
        const t = ed.sess.objects.find((o) => o.id === t1)!;
        return { observed: `state ${s2} is Active`, identity: t.refs.target === s2 && !!ed.byName("State", "Active"), view: await ed.diagramShows("Active", s2) };
      });
      await step(ed, "reference modification", "textual", "graphical", "retarget the transition; same transition identity", async () => {
        const text = (await ed.text()).replace(/transition .*;/, "transition Active -> Ready;");
        await ed.setText(text);
        await waitFor(() => ed.sess.objects.find((o) => o.id === t1)?.refs.source === s2, "retargeted");
        const t = ed.sess.objects.find((o) => o.id === t1)!;
        return { observed: `transition ${t1} refs ${JSON.stringify(t.refs)}`, identity: t.refs.target === s1 && ed.sess.objects.filter((o) => o.className === "Transition").length === 1 };
      });
      unsupported(ed, "reference modification", "graphical", "textual", "no edit tool for transition endpoints is declared by the language (only create and delete)");

      await step(ed, "object deletion (referenced object rejected)", "graphical", "textual", "deleting a referenced state is rejected without changing the model", async () => {
        const before = ed.objs();
        const text = await ed.text();
        await ed.deleteObject(s1);
        await waitFor(async () => (await ed.summary()).includes("VALIDATION REJECTED"), "rejection shown");
        return {
          observed: ed.sess.lastValidationErrors.join("; "),
          identity: same(before, ed.sess.objects),
          unrelated: (await ed.text()) === text,
        };
      });
      await step(ed, "object deletion", "graphical", "textual", "deleting the transition removes only it; its line leaves the text", async () => {
        const before = ed.objs().filter((o) => o.id !== t1);
        await ed.deleteObject(t1);
        await waitFor(() => !ed.sess.objects.some((o) => o.id === t1), "transition deleted");
        await waitFor(async () => !(await ed.text()).includes("transition"), "text no longer shows it");
        return { observed: `transition ${t1} deleted`, identity: before.every((b) => same(b, ed.sess.objects.find((o) => o.id === b.id))), view: true };
      });
      await step(ed, "object deletion", "textual", "graphical", "removing a state line deletes exactly that state", async () => {
        const done = ed.byName("State", "Done")!;
        const others = ed.objs().filter((o) => o.id !== done.id);
        await ed.setText((await ed.text()).replace(/state Done\n?/, ""));
        await waitFor(() => !ed.byName("State", "Done"), "Done removed");
        return { observed: `state ${done.id} removed`, identity: others.every((b) => same(b, ed.sess.objects.find((o) => o.id === b.id))), view: (await ed.diagramShows("Done", done.id, false)) };
      });

      // atomicity and recovery
      const snapshot = ed.objs();
      await step(ed, "invalid edit: duplicate key", "textual", "graphical", "rejected; committed model unchanged", async () => {
        await ed.setText(withState(await ed.text(), "Ready"));
        await waitFor(() => ed.sess.lastValidationErrors.length > 0 || ed.sess.lspLog.some((e) => e.event === "semantic_validation_rejected_textual"), "rejection recorded");
        return { observed: ed.sess.lastValidationErrors.join("; "), identity: same(snapshot, ed.sess.objects) };
      });
      await step(ed, "invalid edit: syntax error", "textual", "graphical", "marker shown; committed model unchanged", async () => {
        await ed.setText("state\n");
        await waitFor(async () => (await ed.markers()).length > 0, "error marker");
        return { observed: (await ed.markers())[0] ?? "", identity: same(snapshot, ed.sess.objects) };
      });
      await step(ed, "invalid edit: unresolved reference", "textual", "graphical", "marker shown; committed model unchanged", async () => {
        await ed.setText("state Ready\nstate Active\ntransition Nope -> Ready;\n");
        await waitFor(async () => (await ed.markers()).some((m) => m.includes("resolve")), "unresolved marker");
        return { observed: (await ed.markers()).join("; "), identity: same(snapshot, ed.sess.objects) };
      });
      await step(ed, "recovery after invalid text", "textual", "graphical", "a valid text is committed again", async () => {
        await ed.setText("state Ready\nstate Active\ntransition Active -> Ready;\n");
        await waitFor(() => ed.sess.objects.some((o) => o.className === "Transition"), "valid text committed");
        return { observed: "transition committed", identity: ed.sess.objects.filter((o) => o.className === "State").length === 2 };
      });
      await step(ed, "reference to an object declared in the same edit", "textual", "graphical", "the new state and the transition to it are committed together; the transition targets the new object", async () => {
        const before = ed.objs();
        await ed.setText("state Ready\nstate Active\nstate Fresh\ntransition Active -> Ready;\ntransition Ready -> Fresh;\n");
        await waitFor(() => !!ed.byName("State", "Fresh") && ed.sess.objects.filter((o) => o.className === "Transition").length === 2, "new state and transition committed");
        const fresh = ed.byName("State", "Fresh")!;
        const t = ed.sess.objects.find((o) => o.className === "Transition" && o.refs.target === fresh.id);
        return {
          observed: `state ${fresh.id}; transition ${t?.id} refs ${JSON.stringify(t?.refs)}`,
          identity: !!t && before.filter((o) => o.className === "State").every((b) => ed.sess.objects.some((o) => o.id === b.id)),
          view: await ed.diagramShows("Fresh", fresh.id),
        };
      });
      await step(ed, "invalid edit: lexical value", "graphical", "textual", "a name that is not an identifier is rejected without change", async () => {
        const before = ed.objs();
        await ed.setValue("create-node-name", "Alice Smith");
        await ed.view.click("#btn-create-node");
        await waitFor(async () => (await ed.summary()).includes("VALIDATION REJECTED"), "rejection shown");
        return { observed: ed.sess.lastValidationErrors.join("; "), identity: same(before, ed.sess.objects) };
      });
    }

    // ------------------------------------------------------------------------------------------
    // 3. Information outside the edited notation / represented-but-deleted values
    // ------------------------------------------------------------------------------------------
    {
      const ed = new Editor(view, port, "statemachine_labels", "overlapping");
      await ed.open(true);
      let a = "", b = "";
      await step(ed, "object creation with optional attribute", "textual", "graphical", "state with label is created", async () => {
        await ed.setText('state Idle as "Initial"\nstate Running as "Busy"\n');
        await waitFor(() => ed.sess.objects.length === 2 && ed.byName("State", "Running")?.attrs.label === "Busy", "states committed");
        a = ed.byName("State", "Idle")!.id;
        b = ed.byName("State", "Running")!.id;
        return { observed: JSON.stringify(ed.sess.objects.map((o) => o.attrs)), view: await ed.diagramShows("Idle", a) };
      });
      await step(ed, "attribute modification (not represented by the edited notation)", "graphical", "textual", "renaming in the diagram keeps the label", async () => {
        await ed.rename(a, "Start");
        await waitFor(async () => (await ed.text()).includes('state Start as "Initial"'), "text keeps the label");
        return { observed: JSON.stringify(ed.sess.objects.find((o) => o.id === a)!.attrs), identity: ed.sess.objects.find((o) => o.id === a)?.attrs.name === "Start", unrelated: ed.sess.objects.find((o) => o.id === a)!.attrs.label === "Initial" };
      });
      await step(ed, "editing one document line leaves other objects untouched", "textual", "graphical", "label of Running is preserved while Start is edited", async () => {
        await ed.setText('state Start\nstate Running as "Busy"\n');
        await waitFor(() => ed.sess.objects.find((o) => o.id === a)?.attrs.label === undefined, "label removed");
        return { observed: JSON.stringify(ed.objs().map((o) => o.attrs)), identity: ed.sess.objects.find((o) => o.id === b)?.attrs.label === "Busy" && ed.sess.objects.length === 2, unrelated: ed.sess.objects.find((o) => o.id === b)!.attrs.label === "Busy" };
      });
      await step(ed, "represented optional attribute deleted", "textual", "graphical", "the removed label is not kept as a stale value", async () => {
        const s = ed.sess.objects.find((o) => o.id === a)!;
        return { observed: JSON.stringify(s.attrs), identity: s.id === a, unrelated: !("label" in s.attrs) };
      });
    }

    // ------------------------------------------------------------------------------------------
    // 4. Domain extension: a graphical-only attribute survives textual edits of the states
    // ------------------------------------------------------------------------------------------
    {
      const ed = new Editor(view, port, "statemachine_guarded", "hybrid_guard");
      await ed.open(true);
      let a = "", b = "", t = "";
      await step(ed, "object creation (guarded transition)", "graphical", "textual", "states shown in the text; the transition carries its guard", async () => {
        await ed.createNode("Idle");
        await ed.createNode("Running");
        a = ed.byName("State", "Idle")!.id;
        b = ed.byName("State", "Running")!.id;
        await ed.createEdge(a, b, "load > 3");
        t = ed.sess.objects.find((o) => o.className === "Transition")!.id;
        await waitFor(async () => (await ed.text()).includes("state Running"), "text shows states");
        return { observed: JSON.stringify(ed.sess.objects.find((o) => o.id === t)!.attrs), view: await ed.summaryShows("load > 3") };
      });
      await shot(ed, "guarded_product.png");
      await step(ed, "attribute modification", "textual", "graphical", "renaming a state in the text keeps the guarded transition and its guard", async () => {
        await ed.setText((await ed.text()).replaceAll("Idle", "Waiting"));
        await waitFor(() => ed.sess.objects.find((o) => o.id === a)?.attrs.name === "Waiting", "renamed");
        const tr = ed.sess.objects.find((o) => o.id === t)!;
        return { observed: JSON.stringify(tr), identity: tr.refs.source === a && tr.refs.target === b, unrelated: tr.attrs.guard === "load > 3" };
      });
      await step(ed, "object deletion (referenced state, textual)", "textual", "graphical", "removing a referenced state line is rejected; nothing is lost", async () => {
        const before = ed.objs();
        await ed.setText((await ed.text()).replace(/state Running\n?/, ""));
        await waitFor(() => ed.sess.lastValidationErrors.length > 0 || ed.sess.lspLog.some((e) => e.event === "semantic_validation_rejected_textual"), "rejection recorded");
        return { observed: ed.sess.lastValidationErrors.join("; "), identity: same(before, ed.sess.objects), unrelated: before.find((o) => o.id === t)!.attrs.guard === "load > 3" };
      });
    }

    // ------------------------------------------------------------------------------------------
    // 5. Reference resolution fidelity (product with no name uniqueness, quoted references)
    // ------------------------------------------------------------------------------------------
    {
      const ed = new Editor(view, port, "statemachine_no_unique", "ambiguity");
      await ed.open(true);
      let aId = "";
      await step(ed, "unresolved reference", "textual", "graphical", "reported as unresolved; no transition committed", async () => {
        await ed.createNode("A");
        await ed.createNode("B");
        aId = ed.byName("State", "A")!.id;
        await ed.setText('transition "Z" -> "B";\n');
        await waitFor(async () => (await ed.markers()).some((m) => m.includes("resolve")), "unresolved marker");
        return { observed: (await ed.markers()).join("; "), identity: !ed.sess.objects.some((o) => o.className === "Transition") };
      });
      await step(ed, "uniquely resolved reference", "textual", "graphical", "the transition identifies exactly the named states", async () => {
        await ed.setText('transition "A" -> "B";\n');
        await waitFor(() => ed.sess.objects.some((o) => o.className === "Transition"), "committed");
        const tr = ed.sess.objects.find((o) => o.className === "Transition")!;
        return { observed: JSON.stringify(tr.refs), identity: tr.refs.source === aId && tr.refs.target === ed.byName("State", "B")!.id };
      });
      await step(ed, "ambiguous reference", "textual", "graphical", "reported as ambiguous; never resolved to the first match; model unchanged", async () => {
        await ed.createNode("A"); // a second state with the same name (no uniqueness invariant in this language)
        const before = ed.objs();
        await ed.setText('transition "A" -> "B";\ntransition "B" -> "A";\n');
        await waitFor(async () => (await ed.markers()).some((m) => m.includes("Ambiguous")), "ambiguity reported");
        return { observed: (await ed.markers()).join("; "), identity: same(before, ed.sess.objects) };
      });
      await step(ed, "names with spaces, quotes and escapes", "graphical", "textual", "rendered with quoting and escaping and parsed back to the same object", async () => {
        resetSession(ed.family, ed.cfg);
        await ed.open(true);
        await ed.createNode('say "hi" \\ there');
        await ed.createNode("Alice Smith");
        const q = ed.byName("State", 'say "hi" \\ there')!;
        const s = ed.byName("State", "Alice Smith")!;
        await ed.setText('transition "say \\"hi\\" \\\\ there" -> "Alice Smith";\n');
        await waitFor(() => ed.sess.objects.some((o) => o.className === "Transition"), "committed");
        const tr = ed.sess.objects.find((o) => o.className === "Transition")!;
        return { observed: JSON.stringify(tr.refs), identity: tr.refs.source === q.id && tr.refs.target === s.id };
      });
    }
  } finally {
    server.closeAllConnections?.();
    server.close();
  }

  fs.mkdirSync(RQ1, { recursive: true });
  const cols = Object.keys(rows[0]) as (keyof Row)[];
  const esc = (v: string) => `"${v.replaceAll('"', '""').replaceAll("\n", " ")}"`;
  fs.writeFileSync(path.join(RQ1, "editor_operations.csv"), [cols.join(","), ...rows.map((r) => cols.map((c) => esc(r[c])).join(","))].join("\n") + "\n");
  fs.writeFileSync(path.join(RQ1, "editor_operations.json"), JSON.stringify(rows, null, 2));
  const counts = rows.reduce<Record<string, number>>((m, r) => ((m[r.result] = (m[r.result] ?? 0) + 1), m), {});
  console.log("RESULT_COUNTS", JSON.stringify(counts));
  if (failures > 0) {
    console.log(`E2E_V12_FAILED ${failures}`);
    process.exit(1);
  }
  console.log("E2E_V12_ALL_PASSED");
  process.exit(0);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
