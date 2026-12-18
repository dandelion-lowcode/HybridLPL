/**
 * Browser scenario: creation through the generated palette tools (the graphical path).
 *
 * The other scenarios create objects through the editor's quick form (#btn-create-node,
 * #btn-create-edge). This one uses the palette: the node tool asks for the values of its INPUT
 * initializations, the edge tool takes a click on the source node and one on the target node and
 * then asks for the values of its INPUT initializations. Both come from the generated graphical
 * descriptor; nothing here names a domain class or feature except through that descriptor.
 *
 * Browser prompts are answered by a stub that records each question, so the scenario checks which
 * values the tool asked for. Products: the generated editors given as `<family> <configuration>...`.
 * Output: <OUT>/rq1/palette_operations.json (OUT from HLPL_E2E_OUT, as in the other scenarios).
 */
import fs from "node:fs";
import path from "node:path";
import { startWorkbenchServer, getOrCreateSession, resetSession } from "./server.js";
import { RESULTS } from "./paths.js";
import type { SprottyEdgeDesc, SprottyNodeDesc } from "./types.js";

const OUT = process.env.HLPL_E2E_OUT ? path.resolve(process.env.HLPL_E2E_OUT) : RESULTS;

async function waitFor(cond: () => boolean | Promise<boolean>, what: string, timeoutMs = 8000): Promise<void> {
  const start = Date.now();
  for (;;) {
    if (await cond()) return;
    if (Date.now() - start > timeoutMs) throw new Error(`timeout waiting for: ${what}`);
    await new Promise((r) => setTimeout(r, 25));
  }
}

interface Row {
  family: string;
  configuration: string;
  operation: string;
  prompts: string[];
  expected: string;
  observed: string;
  result: "PASS" | "FAIL";
}
const rows: Row[] = [];

/** Native click on a visible point of a drawn node (the palette overlays the diagram's left edge). */
async function clickNode(view: Bun.WebView, id: string) {
  const point = (await view.evaluate(`(() => {
    const g = Array.from(document.querySelectorAll('#sprotty-container g[id]')).find(
      (e) => e.id.endsWith(${JSON.stringify(`_${id}`)}) && e.querySelector(':scope > rect.sprotty-node'));
    const r = g?.querySelector(':scope > rect.sprotty-node')?.getBoundingClientRect();
    if (!g || !r) return null;
    for (let fx = 0.5; fx > 0; fx -= 0.1) {
      const x = r.left + r.width * fx, y = r.top + r.height / 2;
      if (g.contains(document.elementFromPoint(x, y))) return [x, y];
    }
    return null; })()`)) as number[] | null;
  if (!point) throw new Error(`node ${id} not drawn or fully covered`);
  await view.click(point[0], point[1]);
}

async function runProduct(view: Bun.WebView, port: number, family: string, cfg: string) {
  resetSession(family, cfg);
  const sess = () => getOrCreateSession(family, cfg);
  const desc = sess().sprottyDescriptor;
  if (!desc) throw new Error(`${family}/${cfg}: no graphical editor`);
  const nodeTool = (desc.nodes as SprottyNodeDesc[]).find((n) => n.capabilities.create);
  const edgeTool = (desc.edges as SprottyEdgeDesc[]).find((e) => e.capabilities.create);
  if (!nodeTool || !edgeTool) throw new Error(`${family}/${cfg}: no node or edge creation tool`);

  await view.navigate(`http://127.0.0.1:${port}/product/${family}/${cfg}`);
  await waitFor(
    async () => /LSP Connected|Graphical-only/.test(String(await view.evaluate(`document.getElementById('lsp-status')?.textContent ?? ''`))),
    "product ready"
  );
  // Prompt stub: answers from a queue and records each question.
  const answer = async (answers: string[]) =>
    view.evaluate(`(() => { window.__answers = ${JSON.stringify(answers)}; window.__prompts = [];
      window.prompt = (q) => { window.__prompts.push(String(q)); return window.__answers.length ? window.__answers.shift() : null; }; })()`);
  const prompts = async () => (await view.evaluate(`window.__prompts ?? []`)) as string[];

  // Node tool: one prompt per INPUT initialization (the editor asks for the label attribute).
  const names = ["Warming up", "Running"];
  const ids: string[] = [];
  for (const name of names) {
    const before = sess().objects.length;
    await answer([name]);
    await view.click(`[data-pal-node="${nodeTool.id}"]`);
    await waitFor(() => sess().objects.length > before, `node ${name} created`);
    const obj = sess().objects.find((o) => o.className === nodeTool.domain_class && o.attrs[nodeTool.label_attribute ?? ""] === name);
    const asked = await prompts();
    const ok = Boolean(obj) && asked.length === 1;
    rows.push({
      family, configuration: cfg, operation: `palette ${nodeTool.domain_class} tool`, prompts: asked,
      expected: `one ${nodeTool.domain_class} named ${name}`,
      observed: obj ? `${obj.id} ${JSON.stringify(obj.attrs)}` : "not created",
      result: ok ? "PASS" : "FAIL",
    });
    if (obj) ids.push(obj.id);
  }
  if (ids.length !== 2) return;
  await waitFor(
    async () => (await view.evaluate(`document.querySelectorAll('#sprotty-container rect.sprotty-node').length`)) as number >= 2,
    "diagram shows both nodes"
  );

  // Edge tool: palette button, click the source node, click the target node, one prompt per INPUT.
  const inputs = (edgeTool.create_inputs ?? []).map((i) => i.feature);
  const values = inputs.map((f, k) => (k === 0 ? "temp > 20" : `${f} value`));
  const before = sess().objects.length;
  await answer(values);
  await view.click(`[data-pal-edge="${edgeTool.id}"]`);
  for (const id of ids) await clickNode(view, id);
  await waitFor(() => sess().objects.length > before || sess().lastValidationErrors.length > 0, "edge accepted or rejected").catch(
    async (e) => {
      const hint = await view.evaluate(`document.getElementById('palette-ref-hint')?.textContent ?? ''`);
      throw new Error(`${(e as Error).message}; palette hint: ${JSON.stringify(hint)}; prompts: ${JSON.stringify(await prompts())}`);
    }
  );
  const edge = sess().objects.find((o) => o.className === edgeTool.domain_class);
  const asked = await prompts();
  const expectedAttrs = Object.fromEntries(inputs.map((f, k) => [f, values[k]]));
  const refsOk =
    edge?.refs[edgeTool.source_feature] === ids[0] && edge?.refs[edgeTool.target_feature] === ids[1];
  const attrsOk = Boolean(edge) && inputs.every((f) => edge!.attrs[f] === expectedAttrs[f]) &&
    Object.keys(edge!.attrs).every((a) => inputs.includes(a) || a === edgeTool.label_attribute);
  const promptsOk = asked.length === inputs.length && inputs.every((f, k) => asked[k] === `${edgeTool.domain_class}.${f}:`);
  rows.push({
    family, configuration: cfg, operation: `palette ${edgeTool.domain_class} tool`, prompts: asked,
    expected: `${edgeTool.domain_class} ${ids[0]} -> ${ids[1]}; inputs asked: ${inputs.join(", ") || "none"}; attrs ${JSON.stringify(expectedAttrs)}`,
    observed: edge ? `${edge.id} refs ${JSON.stringify(edge.refs)} attrs ${JSON.stringify(edge.attrs)}` : `not created; errors ${JSON.stringify(sess().lastValidationErrors)}`,
    result: refsOk && attrsOk && promptsOk ? "PASS" : "FAIL",
  });

  // Textual projection of the drawn edge: both endpoint names and every input value, without diagnostics.
  const textual = Boolean(await view.evaluate(`typeof window.__workbench?.getText === 'function'`));
  if (textual && edge) {
    const expectTokens = [...names, ...inputs.map((f) => String(expectedAttrs[f]))];
    let text = "";
    const shown = await waitFor(async () => {
      text = String(await view.evaluate(`window.__workbench.getText()`));
      return expectTokens.every((t) => text.includes(t));
    }, "textual projection of the edge").then(() => true, () => false);
    const markers = (await view.evaluate(`window.__workbench.getMarkers().map(x => x.message)`)) as string[];
    rows.push({
      family, configuration: cfg, operation: `textual projection of the palette ${edgeTool.domain_class}`, prompts: [],
      expected: `text names ${expectTokens.map((t) => JSON.stringify(t)).join(", ")}; no diagnostics`,
      observed: `${JSON.stringify(text.trim())}; diagnostics ${JSON.stringify(markers)}`,
      result: shown && markers.length === 0 ? "PASS" : "FAIL",
    });
  }

  // Delete tool: a fresh node, selected by a click, removed by the palette's Delete.
  if ((desc.nodes as SprottyNodeDesc[]).some((n) => n.capabilities.delete)) {
    const before = sess().objects.length;
    await answer(["Idle"]);
    await view.click(`[data-pal-node="${nodeTool.id}"]`);
    await waitFor(() => sess().objects.length > before, "node to delete created");
    const extra = sess().objects.find((o) => o.attrs[nodeTool.label_attribute ?? ""] === "Idle")!;
    await waitFor(
      async () => Boolean(await view.evaluate(`Array.from(document.querySelectorAll('#sprotty-container g[id]')).some((e) => e.id.endsWith(${JSON.stringify(`_${extra.id}`)}))`)),
      "node to delete drawn"
    );
    await clickNode(view, extra.id);
    await view.click(`[data-pal-delete]`);
    const gone = await waitFor(() => !sess().objects.some((o) => o.id === extra.id), "node deleted").then(() => true, () => false);
    rows.push({
      family, configuration: cfg, operation: "palette Delete tool", prompts: [],
      expected: `${extra.id} removed, other objects kept`,
      observed: `${gone ? "removed" : "still present"}; objects ${sess().objects.map((o) => o.id).join(", ")}`,
      result: gone && sess().objects.length === before ? "PASS" : "FAIL",
    });
  }
}

async function productsToRun(): Promise<[string, string][]> {
  const args = process.argv.slice(2);
  if (args.length >= 2) return args.slice(1).map((c) => [args[0], c]);
  throw new Error("usage: bun runtime/run_e2e_palette.ts <family> <configuration>...");
}

async function main() {
  const products = await productsToRun();
  const { server, port } = await startWorkbenchServer(0);
  try {
    await using view = new Bun.WebView({ width: 1280, height: 800 });
    await view.navigate(`http://127.0.0.1:${port}/`);
    for (const [family, cfg] of products) await runProduct(view, port, family, cfg);
  } finally {
    server.closeAllConnections?.();
    server.close();
  }
  fs.mkdirSync(path.join(OUT, "rq1"), { recursive: true });
  fs.writeFileSync(path.join(OUT, "rq1", "palette_operations.json"), JSON.stringify(rows, null, 2));
  for (const r of rows) console.log(r.result, r.configuration, r.operation, JSON.stringify(r.prompts), "|", r.observed);
  const failed = rows.filter((r) => r.result !== "PASS").length;
  console.log(failed ? `E2E_PALETTE_FAILED ${failed}` : "E2E_PALETTE_ALL_PASSED");
  process.exit(failed ? 1 : 0);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
