import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import Ecore from "../../../workbench/node_modules/ecore/dist/ecore.xmi.js";

const dir = process.argv[2];
const rs = Ecore.ResourceSet.create();

// Load domain.ecore (native EPackage)
const domEcoreRes = rs.create({ uri: "domain.ecore" });
domEcoreRes.parse(readFileSync(resolve(dir, "domain.ecore"), "utf-8"), Ecore.XMI);
const domPkg = domEcoreRes.get("contents").first();
Ecore.EPackage.Registry.register(domPkg);

// Load mapping.ecore (custom EPackage referencing Ecore + domain.ecore)
const mapEcoreRes = rs.create({ uri: "mapping.ecore" });
mapEcoreRes.parse(readFileSync(resolve(dir, "mapping.ecore"), "utf-8"), Ecore.XMI);
const mapPkg = mapEcoreRes.get("contents").first();
Ecore.EPackage.Registry.register(mapPkg);

// Load domain_model.xmi
const domModelRes = rs.create({ uri: "domain_model.xmi" });
domModelRes.parse(readFileSync(resolve(dir, "domain_model.xmi"), "utf-8"), Ecore.XMI);
const sm = domModelRes.get("contents").first();

// Load mapping_model.xmi (cross-resource reference to domain.ecore EClass)
const mapModelRes = rs.create({ uri: "mapping_model.xmi" });
mapModelRes.parse(readFileSync(resolve(dir, "mapping_model.xmi"), "utf-8"), Ecore.XMI);
const nm = mapModelRes.get("contents").first();

// Inspect loaded EObjects in ecore.js
const states = sm.get("states").map((s: any) => ({
  id: s._id || s.get("id"),
  name: s.get("name"),
  active: s.get("active"),
  priority: s.get("priority"),
  mode: s.get("mode"),
  eClass: s.eClass.get("name"),
}));
const transitions = sm.get("transitions").map((t: any) => ({
  source: t.get("source")?.get("name"),
  target: t.get("target")?.get("name"),
}));

const mappingInfo = {
  id: nm.get("id"),
  domainClassRef: nm.get("domainClass")?.get("name"),
  labelAttrRef: nm.get("labelAttr")?.get("name"),
  containmentRefName: nm.get("containmentRef")?.get("name"),
};

// Modify a State name in TS EObject and save back to XMI
sm.get("states").at(0).set("name", "IdleUpdated");
const outXmi = domModelRes.to(Ecore.XMI, true);
writeFileSync(resolve(dir, "domain_model_from_ts.xmi"), outXmi, "utf-8");

writeFileSync(resolve(dir, "ts_out.json"), JSON.stringify({
  ok: true,
  topClass: sm.eClass.get("name"),  // class of the first top-level object
  statesCount: states.length,
  states,
  transitions,
  mappingInfo,
}, null, 2), "utf-8");
