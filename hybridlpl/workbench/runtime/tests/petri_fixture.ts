// Hand-written Petri-net product descriptor with multi-valued non-containment references, a presence
// invariant, and reference edges (no generated product has these constructs yet).
import type { ProductDescriptor } from "../types.js";

export function petriDescriptor(): ProductDescriptor {
  return {
    id: "petri",
    session_class: "Net",
    classes: [
      {
        name: "Net",
        attributes: [],
        references: [
          { name: "nodes", target: "Node", containment: true, lower: 0, upper: "*" },
          { name: "transitions", target: "Transition", containment: true, lower: 0, upper: "*" },
        ],
      },
      { name: "Node", abstract: true, attributes: [{ name: "name", type: "String", required: true }], references: [] },
      {
        name: "Place",
        supertypes: ["Node"],
        attributes: [
          { name: "tokens", type: "Int", required: false },
          { name: "capacity", type: "Int", required: false },
        ],
        references: [],
      },
      { name: "Sink", supertypes: ["Place"], attributes: [], references: [] },
      { name: "Gate", supertypes: ["Node"], attributes: [], references: [] },
      {
        name: "Transition",
        name_attribute: "name",
        attributes: [{ name: "name", type: "String", required: true }],
        references: [
          { name: "inPlaces", target: "Place", containment: false, lower: 1, upper: "*" },
          { name: "outPlaces", target: "Place", containment: false, lower: 0, upper: 2 },
          { name: "main", target: "Place", containment: false, lower: 0, upper: 1 },
        ],
      },
    ],
    graphical: {
      mappings: [
        { id: "place_node", kind: "NodeMapping", domain_class: "Place", containment: "nodes", labels: ["name"], endpoint_eligible: true },
        { id: "sink_node", kind: "NodeMapping", domain_class: "Sink", containment: "nodes", labels: ["name"], endpoint_eligible: true },
        { id: "gate_node", kind: "NodeMapping", domain_class: "Gate", containment: "nodes", labels: ["name"] },
        { id: "trans_node", kind: "NodeMapping", domain_class: "Transition", containment: "transitions", labels: ["name"] },
        {
          id: "in_arc", kind: "ReferenceEdgeMapping", domain_class: "Transition", reference: "inPlaces",
          target_class: "Place", source_node: "trans_node", target_node: "place_node", labels: ["name"],
        },
        {
          id: "out_arc", kind: "ReferenceEdgeMapping", domain_class: "Transition", reference: "outPlaces",
          target_class: "Place", source_node: "trans_node", target_node: "place_node", labels: [],
        },
        {
          id: "main_arc", kind: "ReferenceEdgeMapping", domain_class: "Transition", reference: "main",
          target_class: "Place", source_node: "trans_node", target_node: "place_node", labels: [],
        },
      ],
      tools: [
        { id: "t_conn_in", kind: "ConnectReference", mapping: "in_arc" },
        { id: "t_disc_in", kind: "DisconnectReference", mapping: "in_arc" },
        { id: "t_conn_out", kind: "ConnectReference", mapping: "out_arc" },
        { id: "t_conn_main", kind: "ConnectReference", mapping: "main_arc" },
        { id: "t_disc_main", kind: "DisconnectReference", mapping: "main_arc" },
      ],
    },
    textual: {
      rules: [
        {
          name: "Transition",
          constructs_class: "Transition",
          elements: [
            { kind: "keyword", value: "transition" },
            { kind: "assignment", feature: "name", terminal: "ID" },
            { kind: "keyword", value: "from" },
            { kind: "cross_ref", feature: "inPlaces", target_class: "Place", ref_terminal: "ID" },
            { kind: "keyword", value: "to" },
            { kind: "cross_ref", feature: "outPlaces", target_class: "Place", ref_terminal: "ID" },
            { kind: "keyword", value: ";" },
          ],
        },
      ],
    },
    integration: {
      constraints: [{ kind: "PresenceConstraint", owner_class: "Place", attributes: ["tokens", "capacity"] }],
    },
  } as unknown as ProductDescriptor;
}
