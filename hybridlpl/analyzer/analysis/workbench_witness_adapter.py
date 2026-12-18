"""Expose existing validated semantic counterexamples and XMI artifacts to the workbench UI.

Reuses ``derive_product_direct``, ``analyze_product_ecore``, ``canonical_language``,
``language_digest``, and ``validate_witness_dir`` without duplicating mathematical reasoning
or enumerating the full family.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

from pyecore.ecore import EAttribute, EPackage, EReference
from pyecore.resources import URI, ResourceSet

from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.witness_validator import _resolve_path, _site_facts, language_digest, validate_witness_dir
from authoring.hlpl_parser import load_hlpl_family
from composition.canonical_language import canonical_language
from composition.direct_derive import derive_product_direct, make_feature_configuration
from models.paths import GENERATED, RESULTS
from models.paths import family_dir as local_family_dir

RQ2_DIR = RESULTS / "rq2"
WITNESS_MANIFEST_PATH = RQ2_DIR / "witness_manifest.json"
PROJECTION_PATH = RQ2_DIR / "semantic_projection.json"

VIOLATION_LABELS = {
    "lexical": "Lexical mismatch",
    "omission": "Missing name",
    "collision": "Ambiguity",
}


def _load_ecore_model(ecore_path: Path, xmi_path: Path) -> list[Any]:
    """The top-level objects of the witness model (a forest)."""
    rset = ResourceSet()
    pkg_res = rset.get_resource(URI(str(ecore_path)))
    pkg = pkg_res.contents[0]
    if isinstance(pkg, EPackage):
        rset.metamodel_registry[pkg.nsURI] = pkg
    model_res = rset.get_resource(URI(str(xmi_path)))
    return list(model_res.contents)


def _short_prefix(class_name: str) -> str:
    """Lowercase initials of the class name's words (``StateMachine`` -> ``sm``); labels are numbered per prefix."""
    initials = "".join(re.findall(r"[A-Z]", class_name))
    return initials.lower() if initials else class_name[:2].lower()


def _site_details(language: dict[str, Any], production: str, reference: str) -> dict[str, Any]:
    for prod in language.get("text", {}).get("productions", []):
        if prod.get("id") != production:
            continue
        for site in prod.get("sites", []):
            if site.get("ref") == reference:
                terminal = site.get("terminals", [None])[0]
                return {
                    "site_id": site.get("id"),
                    "terminal_name": terminal.get("name") if isinstance(terminal, dict) else None,
                    "target_class": site.get("targetClass"),
                }
    return {}


def _binding_details(language: dict[str, Any], binding_id: str) -> dict[str, Any]:
    for b in language.get("integ", {}).get("scopes", []):
        if b.get("id") == binding_id:
            return b
    return {}


def _attr_domain(language: dict[str, Any], attr_id: str | None) -> str | None:
    if not attr_id:
        return None
    for a in language.get("abstract", {}).get("attrs", []):
        if a.get("id") == attr_id:
            return a.get("domain")
    return None


def _build_explanation(
    kind: str,
    target_class: str | None,
    naming_value: Any,
    terminal_name: str | None,
) -> str:
    cls_lower = (target_class or "object").lower()
    term = terminal_name or "ID"
    if kind == "lexical":
        val_repr = json.dumps(naming_value, ensure_ascii=False)
        return (
            f"The {cls_lower} {val_repr} conforms to the abstract syntax "
            f"but cannot be referenced via {term}."
        )
    if kind == "omission":
        return (
            f"The {cls_lower} conforms to the abstract syntax without a stored naming value, "
            f"so no {term} spelling can address it."
        )
    if kind == "collision":
        val_repr = json.dumps(naming_value, ensure_ascii=False)
        return (
            f"Two distinct {cls_lower} objects share the name {val_repr}, "
            f"so a reference through {term} cannot resolve uniquely."
        )
    return "The object graph conforms to the abstract syntax but fails reference-site addressability."


def _extract_object_graph(
    meta: dict[str, Any],
    language: dict[str, Any],
    ecore_path: Path,
    xmi_path: Path,
) -> dict[str, Any]:
    tops = _load_ecore_model(ecore_path, xmi_path)
    site_facts = _site_facts(language, meta["production"], meta["reference"])
    naming_attr = site_facts.get("naming_attr")
    terminal_info = site_facts.get("terminal") or {}
    terminal_name = terminal_info.get("name")
    target_class = site_facts.get("target_class")
    admissible_domain = _attr_domain(language, naming_attr)

    # Collect objects in deterministic containment order
    ordered: list[tuple[Any, str, int | None, str | None]] = []
    seen_ids: set[int] = set()

    def walk(obj: Any, path: str, parent_oid: int | None, role_name: str | None) -> None:
        if id(obj) in seen_ids:
            return
        seen_ids.add(id(obj))
        oid = len(ordered)
        ordered.append((obj, path, parent_oid, role_name))
        for feat in obj.eClass.eAllStructuralFeatures():
            if isinstance(feat, EReference) and feat.containment:
                val = obj.eGet(feat)
                children = list(val) if feat.many else ([] if val is None else [val])
                for idx, child in enumerate(children):
                    step = f"{feat.name}.{idx}"
                    cpath = f"{path}/{step}"
                    walk(child, cpath, oid, feat.name)

    for i, top in enumerate(tops):
        walk(top, str(i), None, None)
    oid_by_pyid = {id(obj): idx for idx, (obj, _, _, _) in enumerate(ordered)}
    ctx_obj = _resolve_path(tops, meta["context_path"])
    tgt_obj = _resolve_path(tops, meta["target_path"])
    context_oid = oid_by_pyid[id(ctx_obj)]
    target_oid = oid_by_pyid[id(tgt_obj)]

    # Assign readable short names (sm1, s1, t1, ...)
    counts: dict[str, int] = {}
    short_names: dict[int, str] = {}
    for idx, (obj, _, _, _) in enumerate(ordered):
        prefix = _short_prefix(obj.eClass.name)
        counts[prefix] = counts.get(prefix, 0) + 1
        short_names[idx] = f"{prefix}{counts[prefix]}"

    _, ref_fname = meta["reference"].split(".", 1)
    naming_owner, naming_fname = naming_attr.split(".", 1) if naming_attr and "." in naming_attr else (None, None)
    tgt_naming_val = tgt_obj.eGet(naming_fname) if naming_fname else None

    objects_json: list[dict[str, Any]] = []
    for idx, (obj, path, parent_oid, role_name) in enumerate(ordered):
        attrs_list: list[dict[str, Any]] = []
        for feat in obj.eClass.eAllStructuralFeatures():
            if isinstance(feat, EAttribute):
                val = obj.eGet(feat)
                is_naming = obj.eClass.name == naming_owner and feat.name == naming_fname
                is_violating = (idx == target_oid) and is_naming
                attrs_list.append(
                    {
                        "name": feat.name,
                        "value": val,
                        "isNamingAttr": is_naming,
                        "isViolatingValue": is_violating,
                    }
                )
        refs_list: list[dict[str, Any]] = []
        for feat in obj.eClass.eAllStructuralFeatures():
            if isinstance(feat, EReference):
                val = obj.eGet(feat)
                targets = list(val) if feat.many else ([] if val is None else [val])
                for t in targets:
                    t_oid = oid_by_pyid.get(id(t))
                    if t_oid is None:
                        continue
                    is_viol_ref = (idx == context_oid) and (not feat.containment) and (feat.name == ref_fname)
                    refs_list.append(
                        {
                            "name": feat.name,
                            "targetOid": t_oid,
                            "targetLabel": short_names[t_oid],
                            "isContainment": bool(feat.containment),
                            "isViolatingRef": is_viol_ref,
                        }
                    )
        objects_json.append(
            {
                "oid": idx,
                "label": short_names[idx],
                "className": obj.eClass.name,
                "isTopLevel": parent_oid is None,
                "parentOid": parent_oid,
                "containmentRole": role_name,
                "containmentPath": path,
                "isContext": idx == context_oid,
                "isTarget": idx == target_oid,
                "attributes": attrs_list,
                "references": refs_list,
            }
        )

    return {
        "objects": objects_json,
        "context_oid": context_oid,
        "target_oid": target_oid,
        "naming_attr": naming_attr,
        "naming_value": tgt_naming_val,
        "accepted_terminal": terminal_name,
        "admissible_domain": admissible_domain,
        "target_class": target_class,
        "explanation": _build_explanation(meta["claimed_kind"], target_class, tgt_naming_val, terminal_name),
    }


def get_counterexamples_for_config(
    family_id: str,
    config_id: str,
    *,
    family_dir: Path | None = None,
    witness_manifest_path: Path = WITNESS_MANIFEST_PATH,
    rq2_dir: Path = RQ2_DIR,
) -> dict[str, Any]:
    """Retrieve and independently revalidate counterexamples for one derived configuration."""
    hlpl_path = (family_dir or local_family_dir(family_id)) / "family.hlpl"
    reg, fam, _ = load_hlpl_family(hlpl_path)
    manifest_path = GENERATED / f"{family_id}_manifest.json"
    cfg_dict: dict[str, bool] | None = None
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        rec = next((r for r in manifest.get("records", []) if r.get("config_id") == config_id), None)
        if rec is not None:
            cfg_dict = rec["config"]
    if cfg_dict is None and PROJECTION_PATH.exists():
        proj_data = json.loads(PROJECTION_PATH.read_text(encoding="utf-8"))
        p_entry = next(
            (p for p in proj_data.get("products", []) if p.get("family") == family_id and p.get("configuration_id") == config_id),
            None,
        )
        if p_entry is not None:
            selected = set(p_entry.get("selected_features", []))
            cfg_dict = {f.name: (f.name in selected) for f in fam.featureModel.features}
    if cfg_dict is None:
        raise KeyError(f"Unknown configuration {config_id} for {family_id}")
    cfg_obj = make_feature_configuration(reg, fam.featureModel, cfg_dict)

    product, context = derive_product_direct(reg, fam, cfg_obj)
    current_digest = language_digest(canonical_language(product))
    proto = analyze_product_ecore(reg, fam, product, context)
    outcome = str(proto.get("outcome", "")).upper()

    # Exact-fragment status from semantic_projection if present
    exact_fragment: bool | None = None
    if PROJECTION_PATH.exists():
        proj = json.loads(PROJECTION_PATH.read_text(encoding="utf-8"))
        p_rec = next(
            (p for p in proj.get("products", []) if p.get("family") == family_id and p.get("configuration_id") == config_id),
            None,
        )
        if p_rec is not None:
            exact_fragment = p_rec.get("exact_fragment_status")

    base_payload: dict[str, Any] = {
        "family": family_id,
        "configuration_id": config_id,
        "product_digest": current_digest,
        "outcome": outcome,
        "exact_fragment": exact_fragment,
        "generation_mode": "retrieved_and_revalidated",
        "counterexamples": [],
    }

    if outcome == "COMPATIBLE":
        base_payload["status"] = "compatible"
        base_payload["message"] = "No compatibility counterexample."
        return base_payload
    if outcome in {"UNDETERMINED", "UNSUPPORTED"}:
        base_payload["status"] = outcome.lower()
        base_payload["message"] = (
            "Outcome is undetermined outside the exact fragment; no established semantic counterexample."
            if outcome == "UNDETERMINED"
            else "Configuration lies outside the analyzer scope; no semantic counterexample."
        )
        return base_payload

    manifest_entries = (
        json.loads(witness_manifest_path.read_text(encoding="utf-8"))
        if witness_manifest_path.exists()
        else []
    )
    candidates = [
        m for m in manifest_entries
        if m.get("family") == family_id and m.get("configuration") == config_id
    ]

    validated: list[dict[str, Any]] = []
    rejected_stale = 0
    for entry in candidates:
        xmi_rel = Path(entry["artifact"])
        w_dir = (rq2_dir / xmi_rel).parent
        meta_path = w_dir / "meta.json"
        lang_path = w_dir.parent / "language.json"
        ecore_path = w_dir / "domain.ecore"
        xmi_path = w_dir / "model.xmi"
        if not (meta_path.exists() and lang_path.exists() and ecore_path.exists() and xmi_path.exists()):
            rejected_stale += 1
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("product_digest") != current_digest:
            rejected_stale += 1
            continue
        val_result = validate_witness_dir(w_dir)
        if not val_result.get("valid"):
            rejected_stale += 1
            continue
        language = json.loads(lang_path.read_text(encoding="utf-8"))
        graph = _extract_object_graph(meta, language, ecore_path, xmi_path)
        show_bound = bool(exact_fragment) and bool(val_result["checks"].get("schema_realizable"))
        validated.append(
            {
                "id": entry["id"],
                "violation_kind": meta["claimed_kind"],
                "violation_label": VIOLATION_LABELS.get(meta["claimed_kind"], meta["claimed_kind"]),
                "violated_intention": f"address {meta['reference']} at every site",
                "reference_site": meta["site"],
                "reference": meta["reference"],
                "binding": meta["binding"],
                "product_digest": current_digest,
                "xmi_path": str(xmi_path),
                "xmi_filename": f"{family_id}_{config_id}_{w_dir.name}.xmi",
                "validation": {
                    "valid": val_result["valid"],
                    "admissibility_result": val_result["admissibility_result"],
                    "addressability_violated": val_result["checks"]["addressability_violated"],
                    "within_size_bound": val_result["checks"]["within_size_bound"],
                    "object_count": val_result["object_count"],
                    "containment_role_count": val_result["containment_role_count"],
                    "theoretical_size_bound": val_result["theoretical_size_bound"] if show_bound else None,
                    "exact_fragment": bool(exact_fragment),
                    "checks": val_result["checks"],
                },
                **graph,
            }
        )

    if validated:
        base_payload["status"] = "validated_counterexamples"
        base_payload["counterexamples"] = validated
        return base_payload
    if rejected_stale > 0:
        base_payload["status"] = "stale_or_invalid"
        base_payload["message"] = (
            "Stored counterexample artifact does not match or validate against the current derived language product."
        )
        return base_payload

    base_payload["status"] = "other_incompatibility"
    base_payload["message"] = "No reference-site addressability counterexample available for this incompatibility."
    return base_payload


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print("Usage: python -m analysis.workbench_witness_adapter <family_id> <config_id> [--xmi <witness_id>]", file=sys.stderr)
        return 2
    family_id, config_id = argv[1], argv[2]
    xmi_id = None
    if "--xmi" in argv:
        idx = argv.index("--xmi")
        xmi_id = argv[idx + 1]
    payload = get_counterexamples_for_config(family_id, config_id)
    if xmi_id is not None:
        hit = next((c for c in payload["counterexamples"] if c["id"] == xmi_id), None)
        if hit is None:
            print(json.dumps({"error": f"Validated counterexample {xmi_id} not found for current product"}))
            return 1
        sys.stdout.write(Path(hit["xmi_path"]).read_text(encoding="utf-8"))
        return 0
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
