// Reference edges (ReferenceEdgeMapping with ConnectReference / DisconnectReference tools) on the
// hand-written Petri-net descriptor: descriptor building, one Sprotty edge per stored target, the
// connect/disconnect tools of the server (validated, capability-gated), and the textual projection of
// multi-valued references as comma-separated cross-references.
import { describe, expect, test } from "bun:test";

import { buildSprottyDescriptor } from "../bundle_loader.js";
import { buildGraphChildren, referenceEdgeId } from "../graph_model.js";
import { applyReferenceTool, renderTextualProjection, sessionFromDescriptor } from "../server.js";
import { petriDescriptor } from "./petri_fixture.js";

import type { SprottyDescriptor } from "../types.js";

function session() {
  const sess = sessionFromDescriptor(petriDescriptor());
  const st = sess.ecoreStore;
  st.createObject("Place", { name: "p1", tokens: 1 }, {}, { id: "p1" });
  st.createObject("Place", { name: "p2", tokens: 0 }, {}, { id: "p2" });
  st.createObject("Sink", { name: "s1", capacity: 2 }, {}, { id: "s1" });
  st.createObject("Gate", { name: "g1" }, {}, { id: "g1" });
  st.createObject("Transition", { name: "t1" }, { inPlaces: ["p1"] }, { id: "t1" });
  sess.layout = { p1: { x: 0, y: 0 }, p2: { x: 0, y: 200 }, s1: { x: 400, y: 0 }, g1: { x: 400, y: 200 }, t1: { x: 200, y: 100 } };
  return sess;
}
const refsOf = (sess: ReturnType<typeof session>, id: string) => sess.objects.find((o) => o.id === id)!.refs;

describe("buildSprottyDescriptor: reference edges", () => {
  const desc = buildSprottyDescriptor(petriDescriptor().graphical) as SprottyDescriptor;
  test("ReferenceEdgeMapping entries become reference_edges with tool capabilities", () => {
    expect(desc.reference_edges?.map((r) => r.id)).toEqual(["in_arc", "out_arc", "main_arc"]);
    const inArc = desc.reference_edges![0];
    expect(inArc).toMatchObject({
      domain_class: "Transition", reference: "inPlaces", target_class: "Place",
      source_node: "trans_node", target_node: "place_node", label_attribute: "name",
      capabilities: { display: true, connect: true, disconnect: true },
    });
    expect(desc.reference_edges![1].capabilities).toEqual({ display: true, connect: true, disconnect: false });
  });
  test("descriptors without reference edges keep their previous shape", () => {
    const g = petriDescriptor().graphical!;
    const plain = buildSprottyDescriptor({ mappings: g.mappings!.filter((m) => m.kind === "NodeMapping"), tools: [] });
    expect(plain && "reference_edges" in plain).toBe(false);
  });
});

describe("buildGraphChildren: one edge per stored target", () => {
  test("a multi-valued reference with n targets yields n edges between the drawn nodes", () => {
    const sess = session();
    sess.ecoreStore.addReferenceTarget("t1", "inPlaces", "s1");
    sess.ecoreStore.addReferenceTarget("t1", "outPlaces", "p2");
    const hierarchy = new Map(sess.abstractModel.classes.map((c) => [c.name, c] as const));
    const children = buildGraphChildren(sess.objects, sess.layout, sess.sprottyDescriptor!, hierarchy);
    const edges = children.filter((c) => c.type === "edge:reference");
    expect(edges.map((e) => [e.id, e.sourceId, e.targetId])).toEqual([
      [referenceEdgeId("in_arc", "t1", "p1"), "t1", "p1"],
      [referenceEdgeId("in_arc", "t1", "s1"), "t1", "s1"], // Sink is drawn by its own node mapping and conforms to Place
      [referenceEdgeId("out_arc", "t1", "p2"), "t1", "p2"],
    ]);
    // the label attribute of the target is shown on in_arc edges only
    const labels = children.filter((c) => c.type === "label:edge").map((c) => c.text);
    expect(labels).toEqual(["p1", "s1"]);
    expect(children.filter((c) => c.type === "node:generic")).toHaveLength(5);
  });
  test("targets without a drawn node produce no edge", () => {
    const sess = session();
    const desc = { ...sess.sprottyDescriptor!, nodes: sess.sprottyDescriptor!.nodes.filter((n) => n.id !== "place_node") };
    const hierarchy = new Map(sess.abstractModel.classes.map((c) => [c.name, c] as const));
    expect(buildGraphChildren(sess.objects, sess.layout, desc, hierarchy).filter((c) => c.type === "edge:reference")).toEqual([]);
  });
});

describe("applyReferenceTool (connect / disconnect)", () => {
  test("connect adds a target to a multi-valued reference", async () => {
    const sess = session();
    const r = await applyReferenceTool(sess, "connect", "in_arc", "t1", "s1");
    expect(r.status).toBe(200);
    expect(refsOf(sess, "t1").inPlaces).toEqual(["p1", "s1"]);
  });
  test("connect replaces the target of a single-valued reference", async () => {
    const sess = session();
    expect((await applyReferenceTool(sess, "connect", "main_arc", "t1", "p1")).status).toBe(200);
    expect((await applyReferenceTool(sess, "connect", "main_arc", "t1", "p2")).status).toBe(200);
    expect(refsOf(sess, "t1").main).toBe("p2");
  });
  test("disconnect removes one target", async () => {
    const sess = session();
    await applyReferenceTool(sess, "connect", "in_arc", "t1", "p2");
    const r = await applyReferenceTool(sess, "disconnect", "in_arc", "t1", "p1");
    expect(r.status).toBe(200);
    expect(refsOf(sess, "t1").inPlaces).toEqual(["p2"]);
  });
  test("disconnecting the last target of a lower-bound-1 reference is rejected; store unchanged", async () => {
    const sess = session();
    const r = await applyReferenceTool(sess, "disconnect", "in_arc", "t1", "p1");
    expect(r.status).toBe(422);
    expect(String(r.body.errors)).toContain("Required reference 'Transition.inPlaces' is missing");
    expect(refsOf(sess, "t1").inPlaces).toEqual(["p1"]);
  });
  test("the numeric upper bound of the reference is enforced on connect", async () => {
    const sess = session();
    expect((await applyReferenceTool(sess, "connect", "out_arc", "t1", "p1")).status).toBe(200);
    expect((await applyReferenceTool(sess, "connect", "out_arc", "t1", "p2")).status).toBe(200);
    const r = await applyReferenceTool(sess, "connect", "out_arc", "t1", "s1");
    expect(r.status).toBe(422);
    expect(refsOf(sess, "t1").outPlaces).toEqual(["p1", "p2"]);
  });
  test.each([
    ["missing tool capability", "disconnect", "out_arc", "t1", "p1", 403],
    ["unknown mapping", "connect", "nope", "t1", "p1", 403],
    ["unknown object", "connect", "in_arc", "t1", "zz", 404],
    ["target not drawn by the target node mapping", "connect", "in_arc", "t1", "g1", 422],
    ["owner not drawn by the source node mapping", "connect", "in_arc", "p1", "p2", 422],
    ["target already connected", "connect", "in_arc", "t1", "p1", 422],
    ["target not connected", "disconnect", "in_arc", "t1", "p2", 422],
  ] as const)("%s is rejected", async (_label, tool, mapping, src, tgt, status) => {
    const sess = session();
    const before = JSON.stringify(sess.objects);
    expect((await applyReferenceTool(sess, tool, mapping, src, tgt)).status).toBe(status);
    expect(JSON.stringify(sess.objects)).toBe(before);
  });
});

describe("renderTextualProjection: multi-valued cross-references", () => {
  test("lists are rendered comma-separated; an empty optional list is omitted", async () => {
    const sess = session();
    expect(renderTextualProjection(sess)).toBe("transition t1 from p1 to;\n");
    await applyReferenceTool(sess, "connect", "in_arc", "t1", "s1");
    await applyReferenceTool(sess, "connect", "out_arc", "t1", "p2");
    expect(renderTextualProjection(sess)).toBe("transition t1 from p1, s1 to p2;\n");
  });
});
