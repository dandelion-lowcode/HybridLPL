// Edges between the same two nodes: each gets two bend points, spread symmetrically around the line
// between the node centers, so that antiparallel or repeated edges are not drawn on top of each other.
import { describe, expect, test } from "bun:test";

import { buildGraphChildren, PARALLEL_EDGE_GAP, type GraphDescriptorLike, type GraphObject } from "../graph_model.js";

const descriptor: GraphDescriptorLike = {
  nodes: [{ id: "n", domain_class: "N", label_attribute: "name", capabilities: { display: true } }],
  edges: [{ id: "e", domain_class: "E", source_feature: "from", target_feature: "to", capabilities: { display: true } }],
};
const node = (id: string): GraphObject => ({ id, className: "N", attrs: { name: id.toUpperCase() }, refs: {} });
const edge = (id: string, from: string, to: string): GraphObject => ({ id, className: "E", attrs: {}, refs: { from, to } });
// both nodes have the same size ("A", "B": minimum width 92), centers at (46, 23) and (346, 23)
const layout = { a: { x: 0, y: 0 }, b: { x: 300, y: 0 } };

describe("buildGraphChildren: edges between the same nodes", () => {
  test("a single edge keeps the straight line", () => {
    const children = buildGraphChildren([node("a"), node("b"), edge("e1", "a", "b")], layout, descriptor, new Map());
    expect(children.find((c) => c.id === "e1")?.routingPoints).toBeUndefined();
  });

  test("two antiparallel edges bend to opposite sides of the line", () => {
    const children = buildGraphChildren(
      [node("a"), node("b"), edge("e1", "a", "b"), edge("e2", "b", "a")], layout, descriptor, new Map()
    );
    const bends = ["e1", "e2"].map((id) => children.find((c) => c.id === id)?.routingPoints);
    // the line from (46, 23) to (346, 23) leaves box a at x = 92 and enters box b at x = 300;
    // the bends are 10 px outside: x = 102 and 290
    expect(bends).toEqual([
      [{ x: 102, y: 23 - PARALLEL_EDGE_GAP / 2 }, { x: 290, y: 23 - PARALLEL_EDGE_GAP / 2 }],
      [{ x: 290, y: 23 + PARALLEL_EDGE_GAP / 2 }, { x: 102, y: 23 + PARALLEL_EDGE_GAP / 2 }], // from b to a
    ]);
  });

  test("edges between other nodes are not affected", () => {
    const children = buildGraphChildren(
      [node("a"), node("b"), node("c"), edge("e1", "a", "b"), edge("e2", "b", "a"), edge("e3", "a", "c")],
      { ...layout, c: { x: 0, y: 200 } }, descriptor, new Map()
    );
    expect(children.find((c) => c.id === "e3")?.routingPoints).toBeUndefined();
  });
});
