/** Capture both panels of the paper's tool-support figure on the running example (sm_example).
 *
 * (a) Diagnosis and repair: cfg_562db297 (unrestricted names, guards, graphical transitions without
 *     GuardInput, textual transitions) violates initialization and addressability; the panel shows the
 *     violated derived constraints and the validated lexical counterexample; the repair enables
 *     GuardInput and QuotedReferences and yields the compatible cfg_9fcaec6d.
 * (b) Editor of cfg_9fcaec6d: two states created with the palette's State tool, a transition drawn
 *     with its Transition tool (source click, target click, guard asked by the tool), the textual
 *     projection with quoted references, and the transition's properties.
 *
 * Run with `bun run figure10` (which first runs the prerequisite
 * `uv run python -m scripts.workbench_family_export sm_example --generate cfg_9fcaec6d cfg_f47e4943`).
 * Writes PNG/PDF captures, callout positions, and browser checks to
 * results/screenshots/figure10/ (or to $HLPL_E2E_OUT), and copies the two panels to the
 * paper's figures/ folder when it exists next to the repository (fig7_engineering.pdf, fig7_editor.pdf).
 */
import assert from "node:assert/strict";
import path from "node:path";
import fs from "node:fs";
import { chromium, type Page } from "playwright";
import { startWorkbenchServer, getOrCreateSession, resetSession } from "./server.js";
import { REPO, RESULTS } from "./paths.js";

const out = process.env.HLPL_E2E_OUT ?? path.join(RESULTS, "screenshots/figure10");
const paperFigures = path.join(REPO, "../figures");
const PANELS: Record<string, string> = { engineering: "fig7_engineering.pdf", editor: "fig7_editor.pdf" };
fs.mkdirSync(out, { recursive: true });
const FAMILY = "sm_example";
const BEFORE = "cfg_562db297";
const AFTER = "cfg_9fcaec6d";
const service = await startWorkbenchServer();
const browser = await chromium.launch({ headless: true });
const checks: Record<string, unknown> = {};

async function savePdf(page: Page, name: string) {
  const viewport = page.viewportSize()!;
  await page.screenshot({ path: path.join(out, `${name}.png`), fullPage: false });
  await page.emulateMedia({ media: "screen" });
  await page.pdf({
    path: path.join(out, `${name}.pdf`), width: `${viewport.width}px`, height: `${viewport.height}px`,
    printBackground: true, margin: { top: 0, bottom: 0, left: 0, right: 0 },
  });
}

async function waitUntil(cond: () => boolean, what: string, timeoutMs = 10000) {
  const start = Date.now();
  while (!cond()) {
    if (Date.now() - start > timeoutMs) throw new Error(`timeout waiting for: ${what}`);
    await new Promise((r) => setTimeout(r, 25));
  }
}

try {
  const base = `http://127.0.0.1:${service.port}`;
  const errors: string[] = [];

  // (a) Diagnosis and repair
  {
    const page = await browser.newPage({ viewport: { width: 1100, height: 720 }, deviceScaleFactor: 2 });
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(`${base}/?compact=1&family=${FAMILY}&config=${BEFORE}`, { waitUntil: "domcontentloaded" });
    await page.locator(".cx-svg[data-layout-engine=story]").waitFor();
    await page.evaluate(() => document.fonts.ready);
    const contentBottom = await page.evaluate(() => Math.max(...Array.from(
      document.querySelectorAll("#btn-cx-export, .problem-row")
    ).map((el) => el.getBoundingClientRect().bottom)));
    await page.setViewportSize({ width: 1100, height: Math.ceil(contentBottom + 12) });
    const response = await page.request.get(`${base}/api/counterexamples/${FAMILY}/${BEFORE}`);
    assert.equal(response.status(), 200);
    const payload = await response.json();
    assert.equal(payload.generation_mode, "retrieved_and_revalidated");
    const cx = payload.counterexamples[0];
    assert.equal(cx.reference_site, "Transition.source#1");
    assert.equal(cx.validation.object_count, 3);
    assert.equal(cx.validation.valid, true);
    assert.equal(cx.validation.addressability_violated, true);
    // Requires edges of the two violated implications; parents of the targets need no edge
    const arrows = await page.locator(".fg-requires").evaluateAll((gs) => gs.map((g) => `${g.getAttribute("data-from")}->${g.getAttribute("data-to")}`));
    assert.deepEqual(arrows.sort(), ["Guards->GuardInput", "UnrestrictedNames->QuotedReferences"]);
    assert.match(await page.locator(".fg-constraints-link").innerText(), /2 violated · 4 satisfied/);
    assert.match(await page.locator("#btn-card-repair").innerText(), /GuardInput and QuotedReferences/);
    // Each addressability problem row shows its own counterexample (no pager); the source site is shown last
    assert.equal(await page.locator("#btn-cx-next").count(), 0, "problem rows replace the pager");
    for (const site of ["Transition.target#2", "Transition.source#1"]) {
      await page.locator(`.problem-row[data-cx-site="${site}"]`).click();
      await page.locator(`.cx-section[data-cx-site="${site}"] .cx-svg`).waitFor();
      assert.equal(await page.locator(".problem-row.is-shown").getAttribute("data-cx-site"), site);
    }
    assert.equal(await page.locator("#cx-kind-head").count(), 0, "no kind label in the heading");
    assert.equal(await page.locator(".cx-status").count(), 0, "no conformance line for a conforming witness");
    // the counterexample download looks like the augmented-UVL download
    assert.equal((await page.locator("#btn-cx-export").innerText()).trim(), "Download counterexample");
    const looks = await page.evaluate(() => ["btn-download-uvl", "btn-cx-export"].map((id) => {
      const st = getComputedStyle(document.getElementById(id)!);
      return [st.fontSize, st.fontWeight, st.height, st.borderTopWidth, st.borderTopColor, st.backgroundColor, st.color, st.borderRadius, st.paddingLeft,
        document.getElementById(id)!.querySelector("svg")?.outerHTML];
    }));
    assert.deepEqual(looks[1], looks[0]);
    // Problems sit in the right column between the fix button and the counterexample; one top bar
    assert.equal(await page.locator(".ide-center .problem-row").count(), 0);
    const problemTexts = await page.locator(".ide-right .problem-row").allInnerTexts();
    assert.deepEqual(problemTexts, [
      "create_transition_edge does not set Transition.guard",
      "Transition.source accepts ID, State.name admits STRING",
      "Transition.target accepts ID, State.name admits STRING",
    ]);
    // grouped by the core's category, with counts
    assert.deepEqual(await page.locator(".problem-group-head").allInnerTexts(), ["Initialization\n1", "Addressability\n2"]);
    assert.ok(await page.evaluate(() => getComputedStyle(document.getElementById("ribbon")!).display === "none"), "no family bar row");
    assert.match(await page.locator("#btn-download-uvl").innerText(), /Download augmented UVL/);
    assert.match(await page.locator(".cx-explain").innerText(), /^s1\.name = "v 0" has no ID spelling at Transition\.source\.$/);
    assert.equal(await page.locator(".cx-explain code").count(), 0, "one sentence in one font");
    // the story on one row (context left, target right, same height), the uninvolved object muted below,
    // and one red only: the row of the violating value
    const diagramFacts = await page.evaluate(() => {
      const svg = document.querySelector(".cx-svg")!;
      const rect = (oid: string) => svg.querySelector(`g[data-cx-oid="${oid}"] > rect`)!.getBoundingClientRect();
      const groups = Array.from(svg.querySelectorAll("g[data-cx-oid]"));
      const muted = groups.filter((g) => g.getAttribute("data-cx-muted") === "true").map((g) => g.querySelector("text")!.textContent);
      const reds = Array.from(svg.querySelectorAll("[fill]")).filter((e) => /^#(fee2e2|991b1b)$/i.test(e.getAttribute("fill")!)).length;
      const redLines = Array.from(svg.querySelectorAll("path[data-cx-reference]")).filter((e) => e.getAttribute("stroke") === "#991b1b").map((e) => e.getAttribute("data-cx-reference"));
      const widths = [...new Set(Array.from(svg.querySelectorAll("path[data-cx-reference]")).map((e) => e.getAttribute("stroke-width")))];
      const grays = Array.from(svg.querySelectorAll("[stroke], [fill]")).filter((e) => /^#(475569|64748b|94a3b8|cbd5e1|334155)$/i.test(e.getAttribute("stroke") ?? e.getAttribute("fill") ?? "")).length;
      return { muted, reds, redLines, widths, grays, rects: groups.map((g) => { const r = g.querySelector("rect")!.getBoundingClientRect(); return [r.top, r.height]; }) };
    });
    assert.deepEqual(diagramFacts.muted, ["sm1 : StateMachine"]);
    assert.equal(diagramFacts.reds, 3, "the red row background, its text, and the violating reference's arrowhead");
    assert.deepEqual(diagramFacts.redLines, ["source"], "the violating reference is red");
    assert.deepEqual(diagramFacts.widths, ["1.2"], "all references drawn at one width");
    assert.equal(diagramFacts.grays, 0, "black drawing, no gray");
    assert.equal(diagramFacts.rects[0][0], diagramFacts.rects[1][0]);
    assert.equal(diagramFacts.rects[0][1], diagramFacts.rects[1][1]);
    assert.equal(await page.locator(".repair-btn svg.bulb").count(), 1, "the fix carries a bulb");
    assert.ok(await page.evaluate(() => {
      const b = document.getElementById("btn-card-repair")!.getBoundingClientRect();
      const hostEl = document.getElementById("btn-card-repair")!.parentElement!;
      const host = hostEl.getBoundingClientRect();
      return b.right < host.right - parseFloat(getComputedStyle(hostEl).paddingRight) - 4;
    }), "the fix is as wide as its label, not the column");
    // The download is the validated witness file itself
    const pendingDownload = page.waitForEvent("download");
    await page.locator("#btn-cx-export").click();
    const downloaded = path.join(out, "downloaded-counterexample.xmi");
    await (await pendingDownload).saveAs(downloaded);
    const witnessFile = path.join(RESULTS, "rq2/witnesses", cx.id, "model.xmi");
    const normalizeXml = (file: string) => fs.readFileSync(file, "utf8").replace(/\r\n/g, "\n").trim();
    assert.equal(normalizeXml(downloaded), normalizeXml(witnessFile));
    await page.mouse.move(0, 0);
    const viewport = page.viewportSize()!;
    const box = async (sel: string) => (await page.locator(sel).first().boundingBox())!;
    // Callout 1 on the Configurator heading (2 on the formula popup, below)
    const configuratorBox = (await page.locator(".ide-left .sidebar-header").filter({ hasText: "Configurator" }).boundingBox())!;
    assert.deepEqual(await page.locator(".fg-legend-row").evaluateAll((rows) => rows.map((r) => r.getAttribute("data-kind"))),
      ["abstract_syntax", "graphical_syntax", "textual_syntax", "integration", "design_intention", "refinement"]);
    // callouts off the headings: 3 beside the diagram, 4 on the corner of the fix button
    const cxSvgBox = await box(".cx-svg");
    const rightPanelBox = await box(".ide-right");
    const repairBox = await box("#btn-card-repair");
    const exportBox = await box("#btn-cx-export");
    assert.ok(exportBox.y + exportBox.height < viewport.height, "XMI export must remain visible");
    const normalized = (x: number, y: number) => [+(x / viewport.width).toFixed(5), +(1 - y / viewport.height).toFixed(5)];
    const engineeringCallouts: Record<number, number[]> = {
      1: normalized(configuratorBox.x + configuratorBox.width - 14, configuratorBox.y + configuratorBox.height / 2),
      3: normalized(Math.min(cxSvgBox.x + cxSvgBox.width + 10, rightPanelBox.x + rightPanelBox.width - 10), cxSvgBox.y + 8),
      4: normalized(repairBox.x + repairBox.width - 2, repairBox.y + 2),
    };
    // The formula popup of the UnrestrictedNames requires edge, as on hover, switched on by script (headless
    // capture renders no native title): the formula alone, left of the edge's descending leg in the empty
    // space below the left subtree, caret at the leg; it covers no node and no edge. Callout 2 sits on it.
    const tip = await page.evaluate(() => {
      const g = document.querySelector('.fg-requires[data-from="UnrestrictedNames"]')!;
      const title = g.querySelector("title")!.textContent!;
      const formula = title.slice(title.indexOf(": ") + 2);
      const paths = g.querySelectorAll("path");
      const edge = paths[paths.length - 1].getBoundingClientRect();
      const graph = document.querySelector(".fg-wrap")!.getBoundingClientRect();
      const div = document.createElement("div");
      div.className = "svg-tip caret-right";
      div.textContent = formula;
      const right = edge.left - 6;
      div.style.maxWidth = `${right - graph.left - 10}px`;
      document.body.appendChild(div);
      const b = div.getBoundingClientRect();
      const left = right - b.width;
      const top = edge.top + (edge.height - b.height) / 2;
      div.style.left = `${left + window.scrollX}px`;
      div.style.top = `${top + window.scrollY}px`;
      const r = div.getBoundingClientRect();
      // no node and no edge under the popup
      const hits = Array.from(document.querySelectorAll(".fg-svg g[data-feature] rect, .fg-requires path")).filter((el) => {
        const e = el.getBoundingClientRect();
        return e.left < r.right && e.right > r.left && e.top < r.bottom && e.bottom > r.top;
      }).length;
      return { formula, left: r.left, top: r.top, width: r.width, height: r.height, hits };
    });
    assert.equal(tip.formula, "(TextualTransitions ∧ UnrestrictedNames) ⇒ QuotedReferences");
    assert.equal(tip.hits, 0, "the popup covers no node and no edge");
    checks.engineering_popup = tip.formula;
    engineeringCallouts[2] = normalized(tip.left + 2, tip.top + 2);
    checks.engineering_callouts = engineeringCallouts;
    await savePdf(page, "engineering");
    await page.locator("#btn-card-repair").click();
    await page.waitForFunction(() => document.querySelector(".cx-neutral")?.textContent === "No compatibility counterexample.");
    const selected = await page.locator(".ide-left [data-toggle-feat]").evaluateAll((nodes) => nodes
      .filter((node) => node.getAttribute("aria-checked") === "true").map((node) => node.getAttribute("data-toggle-feat")));
    assert.ok(selected.includes("GuardInput") && selected.includes("QuotedReferences"));
    checks.counterexample = { site: cx.reference_site, naming_value: cx.naming_value, validation: cx.validation };
    checks.repair_selected = selected;
    checks.engineering_viewport = viewport;
    await page.close();
  }

  // (b) Editor of the repaired product: two states and a transition drawn with the palette tools
  {
    resetSession(FAMILY, AFTER);
    const sess = () => getOrCreateSession(FAMILY, AFTER);
    const page = await browser.newPage({ viewport: { width: 1100, height: 210 }, deviceScaleFactor: 2 });
    page.on("pageerror", (e) => errors.push(e.message));
    // The palette tools ask for their INPUT initializations in browser prompts; answer them in order.
    const answers: string[] = [];
    const asked: string[] = [];
    page.on("dialog", async (d) => {
      asked.push(d.message());
      const a = answers.shift();
      await (a === undefined ? d.dismiss() : d.accept(a));
    });
    await page.goto(`${base}/product/${FAMILY}/${AFTER}?compact=1`, { waitUntil: "domcontentloaded" });
    await page.waitForFunction(() => document.getElementById("lsp-status")?.textContent === "LSP Connected");
    await page.evaluate(() => document.fonts.ready);
    for (const name of ["Warming up", "Running"]) {
      const before = sess().objects.length;
      answers.push(name);
      await page.locator("[data-pal-node]").first().click();
      await waitUntil(() => sess().objects.length > before, `state ${name}`);
    }
    const warming = sess().objects.find((o) => o.className === "State" && o.attrs.name === "Warming up")!;
    const running = sess().objects.find((o) => o.className === "State" && o.attrs.name === "Running")!;
    const nodeRect = (id: string) => page.locator(`[id$="_${id}"] > rect.sprotty-node`).first();
    await nodeRect(running.id).waitFor();
    await page.waitForTimeout(1500);  // let the projection after the graphical creations finish
    answers.push("temp > 20");
    await page.locator("[data-pal-edge]").first().click();
    await nodeRect(warming.id).click();
    await nodeRect(running.id).click();
    await waitUntil(() => sess().objects.some((o) => o.className === "Transition"), "transition created");
    const transition = sess().objects.find((o) => o.className === "Transition")!;
    assert.equal(transition.refs.source, warming.id);
    assert.equal(transition.refs.target, running.id);
    assert.equal(transition.attrs.guard, "temp > 20");
    assert.deepEqual(asked, ["New State name:", "New State name:", "Transition.guard:"]);
    const line = 'transition "Warming up" -> "Running" ["temp > 20"];';
    await page.waitForFunction((l) => ((window as any).__workbench.getText() as string).replace(/\s+/g, " ").replace(/ ;/g, ";").trim() === l, line, { timeout: 8000 });
    // the statement is longer than the projection's print width: it continues on an indented line
    const projected = await page.evaluate(() => (window as any).__workbench.getText() as string);
    assert.equal(projected, 'transition "Warming up" -> "Running"\n    ["temp > 20"];\n');
    // a second transition typed in the text appears in the diagram (the other direction of the hybrid editor)
    const typed = 'transition "Running" -> "Warming up"\n    ["temp < 18"];\n';
    await page.evaluate((t) => (window as any).__workbench.setText(t), projected + typed);
    await waitUntil(() => sess().objects.filter((o) => o.className === "Transition").length === 2, "typed transition committed");
    const typedTransition = sess().objects.find((o) => o.className === "Transition" && o.id !== transition.id)!;
    assert.equal(typedTransition.refs.source, running.id);
    assert.equal(typedTransition.refs.target, warming.id);
    assert.equal(typedTransition.attrs.guard, "temp < 18");
    const edgeLine = (id: string) => page.locator(`g.sprotty-edge[id$="_${id}"] > path`).first();
    await edgeLine(typedTransition.id).waitFor();
    await page.waitForTimeout(1500);  // let the language server and the projection settle
    assert.equal(await page.evaluate(() => (window as any).__workbench.getText() as string), projected + typed);
    assert.deepEqual(await page.evaluate(() => (window as any).__workbench.getMarkers().map((m: any) => m.message)), []);
    // select the drawn transition by a click on the middle of its line
    const mid = await edgeLine(transition.id).evaluate((el) => {
      const path = el as SVGPathElement;
      const p = path.getPointAtLength(path.getTotalLength() / 2);
      const m = path.getScreenCTM()!;
      return { x: m.a * p.x + m.c * p.y + m.e, y: m.b * p.x + m.d * p.y + m.f };
    });
    await page.mouse.click(mid.x, mid.y);
    const guardInput = page.locator('.ide-right input.prop-input[data-prop-attr="guard"]');
    await guardInput.waitFor();
    assert.equal(await guardInput.inputValue(), "temp > 20");
    assert.equal(await page.locator(".editor-bottom").isVisible(), false, "no problems, no Problems bar");
    await page.waitForTimeout(2000);  // let the editor's overlay scrollbars fade
    const viewport = page.viewportSize()!;
    const node = (await nodeRect(warming.id).boundingBox())!;
    // the token of the first quoted reference, a state name with a space ("Warming up"), on the first line
    // (Monaco renders one span per token); callout 6 stands centered just above it
    const ref = (await page.locator(".view-lines span > span").filter({ hasText: /^"Warming\s+up"$/ }).first().boundingBox())!;
    const guard = (await guardInput.boundingBox())!;
    const normalized = (x: number, y: number) => [+(x / viewport.width).toFixed(5), +(1 - y / viewport.height).toFixed(5)];
    checks.editor_callouts = {
      5: normalized(node.x + node.width / 2, node.y),
      6: normalized(ref.x + ref.width / 2, ref.y - 7),
      7: normalized(guard.x + guard.width - 12, guard.y + guard.height / 2),
    };
    checks.editor_text = await page.evaluate(() => (window as any).__workbench.getText() as string);
    checks.editor_prompts = asked;
    checks.editor_objects = sess().objects;
    checks.editor_viewport = viewport;
    await savePdf(page, "editor");
    await page.close();
  }
  assert.deepEqual(errors, []);
  checks.page_errors = errors;
  fs.writeFileSync(path.join(out, "browser_validation.json"), JSON.stringify(checks, null, 2));
  if (!process.env.HLPL_E2E_OUT && fs.existsSync(paperFigures)) {
    for (const [panel, file] of Object.entries(PANELS)) fs.copyFileSync(path.join(out, `${panel}.pdf`), path.join(paperFigures, file));
  }
  console.log(JSON.stringify(checks, null, 2));
} finally {
  await browser.close();
  service.wss.close();
  await new Promise<void>((resolve) => service.server.close(() => resolve()));
}
