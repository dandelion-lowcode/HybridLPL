/**
 * Product bundle loader and Sprotty descriptor builder (V10 modularization).
 */

import fs from "node:fs";
import path from "node:path";
import type {
  GraphicalModel,
  SprottyDescriptor,
  SprottyEdgeDesc,
  SprottyNodeDesc,
  SprottyRefEdgeDesc,
  RawGraphicalTool,
  ToolInputDesc,
} from "./types.js";

/** INPUT initializations of the create tool of a mapping (none if it has no create tool). */
function createInputs(mTools: RawGraphicalTool[], kind: "CreateNode" | "CreateEdge"): ToolInputDesc[] {
  const tool = mTools.find((t) => t.kind === kind);
  return (tool?.initializations ?? [])
    .filter((i) => i.source_kind === "INPUT" && i.feature)
    .map((i) => ({ feature: i.feature, input_domain: i.input_domain ?? null }));
}

export function readJsonIfExists<T = unknown>(filePath: string): T | null {
  if (!fs.existsSync(filePath)) return null;
  return JSON.parse(fs.readFileSync(filePath, "utf-8")) as T;
}

export function buildSprottyDescriptor(graphical: GraphicalModel | null | undefined): SprottyDescriptor | null {
  if (!graphical) return null;
  if (Array.isArray(graphical.nodes) || Array.isArray(graphical.edges)) {
    const nodes = graphical.nodes ?? [];
    const edges = graphical.edges ?? [];
    return nodes.length > 0 || edges.length > 0 ? { nodes, edges } : null;
  }
  const mappings = graphical.mappings ?? [];
  const tools = graphical.tools ?? [];
  if (mappings.length === 0) return null;
  const nodes: SprottyNodeDesc[] = [];
  const edges: SprottyEdgeDesc[] = [];
  const referenceEdges: SprottyRefEdgeDesc[] = [];
  for (const m of mappings) {
    const mTools = tools.filter((t) => t.mapping === m.id);
    if (m.kind === "NodeMapping") {
      nodes.push({
        id: m.id,
        domain_class: m.domain_class,
        containment: m.containment,
        style: String(m.style ?? "ROUNDED").toLowerCase(),
        label_attribute: m.labels?.[0] ?? null,
        endpoint_eligible: Boolean(m.endpoint_eligible),
        create_inputs: createInputs(mTools, "CreateNode"),
        capabilities: {
          display: true, // every mapped node is drawn
          create: mTools.some((t) => t.kind === "CreateNode"),
          edit_label: mTools.some((t) => t.kind === "EditAttribute"),
          delete: mTools.some((t) => t.kind === "DeleteTool"),
        },
      });
    } else if (m.kind === "EdgeMapping") {
      edges.push({
        id: m.id,
        domain_class: m.domain_class,
        containment: m.containment,
        style: String(m.style ?? "DIRECTED_EDGE").toLowerCase(),
        source_feature: m.source_feature ?? "source",
        target_feature: m.target_feature ?? "target",
        label_attribute: m.labels?.[0] ?? null,
        create_inputs: createInputs(mTools, "CreateEdge"),
        capabilities: {
          display: true, // every mapped edge is drawn
          create: mTools.some((t) => t.kind === "CreateEdge"),
          delete: mTools.some((t) => t.kind === "DeleteTool"),
        },
      });
    } else if (m.kind === "ReferenceEdgeMapping") {
      referenceEdges.push({
        id: m.id,
        domain_class: m.domain_class,
        reference: m.reference ?? "",
        target_class: m.target_class ?? "",
        source_node: m.source_node ?? "",
        target_node: m.target_node ?? "",
        style: String(m.style ?? "DIRECTED_EDGE").toLowerCase(),
        label_attribute: m.labels?.[0] ?? null,
        capabilities: {
          display: true, // every stored target of the reference is drawn
          connect: mTools.some((t) => t.kind === "ConnectReference"),
          disconnect: mTools.some((t) => t.kind === "DisconnectReference"),
        },
      });
    }
  }
  if (nodes.length === 0 && edges.length === 0 && referenceEdges.length === 0) return null;
  return referenceEdges.length > 0 ? { nodes, edges, reference_edges: referenceEdges } : { nodes, edges };
}

/** Editor bundle of a configuration under the analyzer's generated-products folder. */
export function resolveProductDir(generatedDir: string, familyId: string, cfgId: string): string {
  const productDir = path.join(generatedDir, familyId, cfgId);
  if (!fs.existsSync(productDir)) {
    throw new Error(`Product not found: ${familyId}/${cfgId}`);
  }
  return productDir;
}
