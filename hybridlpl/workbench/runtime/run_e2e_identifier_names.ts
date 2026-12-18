/**
 * Browser check of the IdentifierNames refinement of the running example (migration of the running example
 * to `restrict State.name to ID`; not part of the RQ1 operation matrix in run_e2e_v12.ts).
 *
 *  1. IdentifierNames (overlapping): an identifier name is created; renaming it in the diagram to a
 *     non-identifier is rejected (label-editing input and lexical-domain validation); model unchanged.
 *  2. Unrestricted names with QuotedReferences (cfg_fc98a9e4): names with spaces are created and renamed;
 *     quoted textual references resolve both transition endpoints to their identities (repair).
 *  3. Unrestricted names without QuotedReferences (unquoted_mismatch, an incompatible product generated
 *     with --allow-invalid): a state named with a space cannot be referenced by the ID terminal; the text
 *     is not committed (the lexical mismatch the analysis reports for both endpoints).
 * Writes results/logs/identifier_names_e2e.json.
 */
import fs from "node:fs";
import path from "node:path";
import { startWorkbenchServer, getOrCreateSession, resetSession } from "./server.js";
import { RESULTS } from "./paths.js";

// HLPL_E2E_OUT redirects the log (trial runs must not overwrite the evidence package).
const LOGS = process.env.HLPL_E2E_OUT ? path.join(path.resolve(process.env.HLPL_E2E_OUT), "logs") : path.join(RESULTS, "logs");
const rows: { product: string; check: string; observed: string; result: string }[] = [];

async function waitFor(cond: () => boolean | Promise<boolean>, what: string, timeoutMs = 8000): Promise<void> {
  const start = Date.now();
  for (;;) {
    if (await cond()) return;
    if (Date.now() - start > timeoutMs) throw new Error(`timeout waiting for: ${what}`);
    await new Promise((r) => setTimeout(r, 25));
  }
}

class Editor {
  constructor(public view: Bun.WebView, public port: number, public family: string, public cfg: string) {}
  get sess() {
    return getOrCreateSession(this.family, this.cfg);
  }
  byName(name: string) {
    return this.sess.objects.find((o) => o.className === "State" && o.attrs.name === name);
  }
  snapshot() {
    return JSON.stringify(this.sess.objects);
  }
  async open(textual: boolean) {
    resetSession(this.family, this.cfg);
    await this.view.navigate(`http://127.0.0.1:${this.port}/product/${this.family}/${this.cfg}`);
    await waitFor(
      async () => (await this.view.evaluate(`document.getElementById('lsp-status')?.textContent`)) === (textual ? "LSP Connected" : "Graphical-only"),
      "product ready"
    );
  }
  async set(id: string, v: string) {
    await this.view.evaluate(`document.getElementById(${JSON.stringify(id)}).value = ${JSON.stringify(v)}`);
  }
  async summary(): Promise<string> {
    return (await this.view.evaluate(`document.getElementById('semantic-summary')?.textContent ?? ''`)) as string;
  }
  async markers(): Promise<string[]> {
    return (await this.view.evaluate(`window.__workbench.getMarkers().map(x => x.message)`)) as string[];
  }
  async createNode(name: string) {
    const before = this.sess.objects.length;
    await this.set("create-node-name", name);
    await this.view.click("#btn-create-node");
    await waitFor(() => this.sess.objects.length > before || this.sess.lastValidationErrors.length > 0, `node ${name}`);
  }
  async rename(id: string, name: string) {
    this.sess.lastValidationErrors = [];
    await this.set("rename-node-id", id);
    await this.set("rename-node-name", name);
    await this.view.click("#btn-rename-node");
    await waitFor(
      () => this.sess.objects.find((o) => o.id === id)?.attrs.name === name || this.sess.lastValidationErrors.length > 0,
      `rename to ${name}`
    );
  }
  async setText(t: string) {
    await this.view.evaluate(`window.__workbench.setText(${JSON.stringify(t)})`);
  }
}

async function check(ed: Editor, name: string, fn: () => Promise<{ observed: string; ok: boolean }>) {
  let row;
  try {
    const r = await fn();
    row = { product: `${ed.family}/${ed.cfg}`, check: name, observed: r.observed, result: r.ok ? "PASS" : "FAIL" };
  } catch (e) {
    row = { product: `${ed.family}/${ed.cfg}`, check: name, observed: `error: ${(e as Error).message}`, result: "FAIL" };
  }
  rows.push(row);
  console.log(`${row.result} ${row.product}: ${name}`);
}

async function main() {
  const { server, port } = await startWorkbenchServer(0);
  try {
    await using view = new Bun.WebView({ width: 1280, height: 800 });
    await view.navigate(`http://127.0.0.1:${port}/`);

    {
      const ed = new Editor(view, port, "statemachine_hier", "overlapping");
      await ed.open(true);
      await check(ed, "identifier name created", async () => {
        await ed.createNode("Idle");
        return { observed: JSON.stringify(ed.byName("Idle")?.attrs ?? null), ok: !!ed.byName("Idle") };
      });
      await check(ed, "rename to a non-identifier rejected; model unchanged", async () => {
        const idle = ed.byName("Idle")!;
        const before = ed.snapshot();
        await ed.rename(idle.id, "Alice Smith");
        await waitFor(async () => (await ed.summary()).includes("VALIDATION REJECTED"), "rejection shown");
        const shown = (await ed.summary()).replace(/\s+/g, " ").trim();
        return { observed: shown, ok: before === ed.snapshot() && /lexical|ID|identifier/i.test(shown) };
      });
      await check(ed, "rename to another identifier accepted, same identity", async () => {
        const idle = ed.byName("Idle")!;
        await ed.rename(idle.id, "Ready");
        return { observed: JSON.stringify(ed.byName("Ready")), ok: ed.byName("Ready")?.id === idle.id };
      });
    }

    {
      const ed = new Editor(view, port, "statemachine_hier", "cfg_fc98a9e4");
      await ed.open(true);
      await check(ed, "unrestricted names created and renamed", async () => {
        await ed.createNode("Alice Smith");
        await ed.createNode("Bob");
        const bob = ed.byName("Bob")!;
        await ed.rename(bob.id, "Bob Jones");
        return { observed: ed.sess.objects.map((o) => String(o.attrs.name)).join(", "), ok: ed.byName("Bob Jones")?.id === bob.id };
      });
      await check(ed, "quoted references resolve both endpoints (QuotedReferences repair)", async () => {
        const [a, b] = [ed.byName("Alice Smith")!, ed.byName("Bob Jones")!];
        await ed.setText('state "Alice Smith"\nstate "Bob Jones"\ntransition "Alice Smith" -> "Bob Jones";\n');
        await waitFor(() => ed.sess.objects.some((o) => o.className === "Transition"), "transition committed");
        const t = ed.sess.objects.find((o) => o.className === "Transition")!;
        return { observed: JSON.stringify(t.refs), ok: t.refs.source === a.id && t.refs.target === b.id };
      });
    }

    {
      const ed = new Editor(view, port, "statemachine_hier", "unquoted_mismatch");
      await ed.open(true);
      await check(ed, "unrestricted name accepted graphically", async () => {
        await ed.createNode("Alice Smith");
        await ed.createNode("Bob");
        return { observed: ed.sess.objects.map((o) => String(o.attrs.name)).join(", "), ok: !!ed.byName("Alice Smith") };
      });
      for (const [endpoint, text] of [
        ["source", "transition Alice Smith -> Bob;\n"],
        ["target", "transition Bob -> Alice Smith;\n"],
      ]) {
        await check(ed, `${endpoint}: ID reference cannot address 'Alice Smith'; nothing committed`, async () => {
          const before = ed.snapshot();
          await ed.setText(text);
          await waitFor(async () => (await ed.markers()).length > 0, "error marker");
          return { observed: (await ed.markers()).join("; "), ok: before === ed.snapshot() };
        });
      }
      await check(ed, "quoted reference is not part of this product's syntax", async () => {
        const before = ed.snapshot();
        await ed.setText('transition "Alice Smith" -> Bob;\n');
        await waitFor(async () => (await ed.markers()).length > 0, "error marker");
        return { observed: (await ed.markers()).join("; "), ok: before === ed.snapshot() };
      });
    }
  } finally {
    server.closeAllConnections?.();
    server.close();
  }
  fs.mkdirSync(LOGS, { recursive: true });
  fs.writeFileSync(path.join(LOGS, "identifier_names_e2e.json"), JSON.stringify(rows, null, 2));
  const failed = rows.filter((r) => r.result !== "PASS").length;
  console.log(failed ? `IDENTIFIER_NAMES_E2E_FAILED ${failed}` : `IDENTIFIER_NAMES_E2E_PASSED ${rows.length}`);
  process.exit(failed ? 1 : 0);
}

await main();
