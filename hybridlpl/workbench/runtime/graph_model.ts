/**
 * Sprotty graph model of the semantic store (browser-independent, used by client.ts):
 *  - one node per object drawn by a node mapping (the mapping of the object's class);
 *  - one edge per object drawn by an edge mapping (between its source and target feature targets);
 *  - one reference edge per stored target of a reference-edge mapping's reference, from the owner's node
 *    to the target's node (owner and target drawn as nodes of classes conforming to the mapping's
 *    source and target node mappings). A multi-valued reference with n targets yields n edges.
 */
import { type ClassHierarchyEntry, conformsTo } from "./conformance.js";
import { type RefValue, refTargets } from "./refs.js";
import type { SprottyRefEdgeDesc } from "./types.js";

export interface GraphObject {
  id: string;
  className: string;
  attrs: Record<string, unknown>;
  refs: Record<string, RefValue | undefined>;
}

export interface GraphNodeDescLike {
  id: string;
  domain_class: string;
  label_attribute?: string | null;
  capabilities: { display?: boolean };
}

export interface GraphEdgeDescLike {
  id: string;
  domain_class: string;
  source_feature: string;
  target_feature: string;
  capabilities: { display?: boolean };
}

export interface GraphDescriptorLike {
  nodes: GraphNodeDescLike[];
  edges: GraphEdgeDescLike[];
  reference_edges?: SprottyRefEdgeDesc[];
}

export interface GraphLabel {
  id: string;
  type: string;
  text: string;
  position: { x: number; y: number };
}

export interface GraphChild {
  id: string;
  type: string;
  position?: { x: number; y: number };
  size?: { width: number; height: number };
  sourceId?: string;
  targetId?: string;
  /** Bend points of an edge (Sprotty routing points), used to separate edges between the same nodes. */
  routingPoints?: { x: number; y: number }[];
  cssClasses?: string[];
  text?: string;
  children?: GraphLabel[];
}

/** Sprotty id of the reference edge drawing `ownerId.reference -> targetId` for mapping `mappingId`. */
export function referenceEdgeId(mappingId: string, ownerId: string, targetId: string): string {
  return `refedge__${mappingId}__${ownerId}__${targetId}`;
}

export function buildGraphChildren(
  objects: GraphObject[],
  layout: Record<string, { x: number; y: number }>,
  descriptor: GraphDescriptorLike,
  hierarchy: Map<string, ClassHierarchyEntry>
): GraphChild[] {
  const nodeDescs = new Map<string, GraphNodeDescLike>();
  for (const nd of descriptor.nodes) nodeDescs.set(nd.domain_class, nd);
  const edgeDescs = new Map<string, GraphEdgeDescLike>();
  for (const ed of descriptor.edges) edgeDescs.set(ed.domain_class, ed);

  const children: GraphChild[] = [];
  const drawn = new Map<string, { position: { x: number; y: number }; size: { width: number; height: number } }>();
  for (const obj of objects) {
    const nd = nodeDescs.get(obj.className);
    if (nd && nd.capabilities.display) {
      const pos = layout[obj.id] || { x: 42, y: 72 };
      const labelVal = nd.label_attribute ? obj.attrs[nd.label_attribute] : obj.id;
      const visibleStr = String(labelVal);
      const labelStr = `${visibleStr} (${obj.id})`;
      const boxW = Math.max(92, Math.min(188, Math.round(visibleStr.length * 9 + 42)));
      const size = { width: boxW, height: 46 };
      drawn.set(obj.id, { position: pos, size });
      children.push({
        id: obj.id,
        type: "node:generic",
        position: pos,
        size,
        children: [
          {
            id: `${obj.id}_lbl`,
            type: "label",
            text: labelStr,
            position: { x: Math.round(boxW / 2), y: 28 },
          },
        ],
      });
    }
    const ed = edgeDescs.get(obj.className);
    if (ed && ed.capabilities.display) {
      const srcId = refTargets(obj.refs[ed.source_feature])[0];
      const tgtId = refTargets(obj.refs[ed.target_feature])[0];
      if (srcId && tgtId) {
        children.push({
          id: obj.id,
          type: "edge:generic",
          sourceId: srcId,
          targetId: tgtId,
        });
      }
    }
  }

  const objById = new Map(objects.map((o) => [o.id, o] as const));
  const labels: GraphChild[] = [];
  for (const rd of descriptor.reference_edges ?? []) {
    if (rd.capabilities.display === false) continue;
    const srcCls = descriptor.nodes.find((n) => n.id === rd.source_node)?.domain_class ?? rd.domain_class;
    const tgtCls = descriptor.nodes.find((n) => n.id === rd.target_node)?.domain_class ?? rd.target_class;
    for (const owner of objects) {
      if (!drawn.has(owner.id) || !conformsTo(hierarchy, owner.className, srcCls)) continue;
      for (const tid of refTargets(owner.refs[rd.reference])) {
        const target = objById.get(tid);
        if (!target || !drawn.has(tid) || !conformsTo(hierarchy, target.className, tgtCls)) continue;
        const id = referenceEdgeId(rd.id, owner.id, tid);
        children.push({ id, type: "edge:reference", sourceId: owner.id, targetId: tid, cssClasses: ["ref-edge"] });
        const labelVal = rd.label_attribute ? target.attrs[rd.label_attribute] : undefined;
        if (labelVal !== undefined && labelVal !== null) {
          const a = drawn.get(owner.id)!;
          const b = drawn.get(tid)!;
          labels.push({
            id: `${id}_lbl`,
            type: "label:edge",
            cssClasses: ["edge-label"],
            text: String(labelVal),
            position: {
              x: Math.round((a.position.x + a.size.width / 2 + b.position.x + b.size.width / 2) / 2),
              y: Math.round((a.position.y + a.size.height / 2 + b.position.y + b.size.height / 2) / 2) - 6,
            },
          });
        }
      }
    }
  }
  separateParallelEdges(children, drawn);
  return [...children, ...labels];
}

/** Distance between neighboring edges that connect the same two nodes. */
export const PARALLEL_EDGE_GAP = 22;
/** Distance of the bend points from the node boundaries, along the line between the node centers. */
const PARALLEL_BEND_MARGIN = 10;

/**
 * Edges connecting the same two nodes (in either direction) would be drawn on one straight line.
 * Each gets two bend points on the line between the node centers, just outside the two nodes and
 * shifted perpendicular to the line, so that the edges run parallel across the gap between the
 * nodes, spread symmetrically PARALLEL_EDGE_GAP apart (one bend if the nodes are too close).
 */
function separateParallelEdges(
  children: GraphChild[],
  drawn: Map<string, { position: { x: number; y: number }; size: { width: number; height: number } }>
) {
  const groups = new Map<string, GraphChild[]>();
  for (const c of children) {
    if (!c.type.startsWith("edge:") || !c.sourceId || !c.targetId || c.sourceId === c.targetId) continue;
    const key = [c.sourceId, c.targetId].sort().join("\u0000");
    groups.set(key, [...(groups.get(key) ?? []), c]);
  }
  for (const edges of groups.values()) {
    if (edges.length < 2) continue;
    // one orientation for the whole group: from the lexicographically smaller node id to the larger
    const [lo, hi] = [edges[0].sourceId!, edges[0].targetId!].sort();
    const a = drawn.get(lo);
    const b = drawn.get(hi);
    if (!a || !b) continue;
    const ax = a.position.x + a.size.width / 2, ay = a.position.y + a.size.height / 2;
    const bx = b.position.x + b.size.width / 2, by = b.position.y + b.size.height / 2;
    const len = Math.hypot(bx - ax, by - ay) || 1;
    const nx = -(by - ay) / len, ny = (bx - ax) / len;  // unit normal of the line lo -> hi
    // fraction of the line inside a box centered on its end: where the line crosses the boundary
    const inside = (box: { size: { width: number; height: number } }) =>
      Math.min(
        Math.abs(bx - ax) > 0 ? box.size.width / 2 / Math.abs(bx - ax) : Infinity,
        Math.abs(by - ay) > 0 ? box.size.height / 2 / Math.abs(by - ay) : Infinity
      );
    const margin = PARALLEL_BEND_MARGIN / len;
    let t0 = inside(a) + margin;
    let t1 = 1 - inside(b) - margin;
    if (t0 > t1) t0 = t1 = (inside(a) + 1 - inside(b)) / 2;  // boxes too close: one bend in the gap
    const bends = t0 === t1 ? [t0] : [t0, t1];
    edges.forEach((e, k) => {
      const offset = (k - (edges.length - 1) / 2) * PARALLEL_EDGE_GAP;
      const points = bends.map((t) => ({
        x: Math.round(ax + (bx - ax) * t + nx * offset),
        y: Math.round(ay + (by - ay) * t + ny * offset),
      }));
      // routing points run from the edge's source to its target
      e.routingPoints = e.sourceId === lo ? points : points.reverse();
    });
  }
}
