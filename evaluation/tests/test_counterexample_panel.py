"""Tests for the workbench counterexample adapter and UI contract."""

from __future__ import annotations

import json
import re
import shutil
from copy import deepcopy
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import pytest
from analysis import workbench_witness_adapter as adapter
from analysis.witness_validator import validate_witness_dir
from analysis.workbench_witness_adapter import get_counterexamples_for_config
from authoring.hlpl_parser import load_hlpl_family
from composition.canonical_language import canonical_language
from composition.direct_derive import derive_product_direct, make_feature_configuration
from fixtures.nested_variants import nested_family
from models.paths import RESULTS, family_dir
from pyecore.resources import URI, ResourceSet

from evaluation import audit_semantic_fragment as audit

RQ2_DIR = RESULTS / "rq2"
# The running example: cfg_562db297 violates addressability at both Transition references (lexical);
# cfg_9fcaec6d is its repair (COMPATIBLE).
FAMILY, INCOMPATIBLE, COMPATIBLE = "sm_example", "cfg_562db297", "cfg_9fcaec6d"
WITNESS = RQ2_DIR / "witnesses" / FAMILY / INCOMPATIBLE / "w0_lexical" / "meta.json"


def _evidence_predates_forests() -> bool:
    """RQ2 witnesses written before step 3: rooted containment paths, and products whose digest changed
    (Ecore iD keys, no root class). They are rejected as stale until the evaluation is rerun."""
    if not WITNESS.exists():
        return True
    return not json.loads(WITNESS.read_text(encoding="utf-8"))["context_path"].split("/")[0].isdigit()


STALE = pytest.mark.skipif(_evidence_predates_forests(), reason="RQ2 evidence predates step 3 (forests); rerun evaluation.audit_semantic_fragment")


def test_counterexample_values_do_not_depend_on_family_identity(tmp_path: Path, monkeypatch) -> None:
    """The same lexical witness must materialize identically under unrelated family IDs."""
    records = json.loads((RESULTS / "rq2" / "semantic_fragment" / "products.json").read_text(encoding="utf-8"))
    original = next(r for r in records if r["family"] == FAMILY and r["configuration_id"] == INCOMPATIBLE)
    reg, family, _ = load_hlpl_family(family_dir(FAMILY) / "family.hlpl")
    product, context = derive_product_direct(reg, family, make_feature_configuration(reg, family.featureModel, original["configuration"]))
    catalog, language = audit.site_catalog(product, context), canonical_language(product)
    bindings = {b["id"] for bs in catalog["scopes"].values() for b in bs}
    if any(w["binding"] not in bindings for w in original["core"]["witnesses"]):
        pytest.skip("RQ2 audit evidence predates the current running example; rerun evaluation.audit_semantic_fragment")
    aliases = [deepcopy(original), deepcopy(original)]
    aliases[0]["family"], aliases[1]["family"] = "statemachine_alias", "unrelated_domain"
    evidence = tmp_path / "rq2"
    monkeypatch.setattr(audit, "EVIDENCE", evidence)
    audit.emit_evidence([(r, product.productPackage, catalog, language) for r in aliases])
    values = []
    for r in aliases:
        path = evidence / "witnesses" / r["family"] / r["configuration_id"] / "w0_lexical" / "model.xmi"
        # models are forests: the state is a top-level object of the XMI resource
        state = next((e for e in ElementTree.parse(path).getroot() if e.tag.rsplit("}", 1)[-1] == "State"), None)
        assert state is not None
        values.append(state.attrib["name"])
        assert validate_witness_dir(path.parent)["valid"] is True
    assert values[0] == values[1]
    assert re.fullmatch(r"[_a-zA-Z][\w_]*", values[0]) is None


@STALE
def test_incompatible_config_retrieves_validated_source_and_target_counterexamples() -> None:
    payload = get_counterexamples_for_config(FAMILY, INCOMPATIBLE)
    assert payload["status"] == "validated_counterexamples"
    assert payload["outcome"] == "INCOMPATIBLE"
    assert payload["exact_fragment"] is True
    cxs = payload["counterexamples"]
    assert len(cxs) == 2
    assert [c["reference_site"] for c in cxs] == ["Transition.source#1", "Transition.target#2"]

    for cx in cxs:
        assert cx["violation_label"] == "Lexical mismatch"
        assert isinstance(cx["naming_value"], str)
        assert re.fullmatch(r"[_a-zA-Z][\w_]*", cx["naming_value"]) is None
        assert cx["accepted_terminal"] == "ID"
        assert cx["validation"]["valid"] is True
        assert cx["validation"]["admissibility_result"] is True
        assert cx["validation"]["addressability_violated"] is True
        assert cx["validation"]["object_count"] == 3
        assert cx["validation"]["containment_role_count"] == 2
        assert cx["validation"]["theoretical_size_bound"] == 4  # constructed bound of the witness (meta.json)
        # Every displayed counterexample passes the independent validator directly on disk
        reval = validate_witness_dir(Path(cx["xmi_path"]).parent)
        assert reval["valid"] is True


@STALE
def test_displayed_objects_and_references_match_xmi_model() -> None:
    payload = get_counterexamples_for_config(FAMILY, INCOMPATIBLE)
    cx0 = payload["counterexamples"][0]
    w_dir = Path(cx0["xmi_path"]).parent
    rset = ResourceSet()
    pkg: Any = rset.get_resource(URI(str(w_dir / "domain.ecore"))).contents[0]  # dynamic EPackage
    rset.metamodel_registry[pkg.nsURI] = pkg
    contents: list[Any] = list(rset.get_resource(URI(str(w_dir / "model.xmi"))).contents)  # a forest: top-level objects

    by_class = {c: [o for o in contents if o.eClass.name == c] for c in ("StateMachine", "State", "Transition")}
    assert [len(by_class[c]) for c in ("StateMachine", "State", "Transition")] == [1, 1, 1]
    assert len(contents) == 3
    state, transition = by_class["State"][0], by_class["Transition"][0]
    assert state.name == cx0["naming_value"]
    assert transition.source is state
    assert transition.target is state

    objs = {o["label"]: o for o in cx0["objects"]}
    assert set(objs.keys()) == {"sm1", "s1", "t1"}
    assert objs["s1"]["attributes"][0]["value"] == state.name
    assert objs["s1"]["attributes"][0]["isViolatingValue"] is True
    t_refs = {r["name"]: r for r in objs["t1"]["references"]}
    assert t_refs["source"]["targetLabel"] == "s1"
    assert t_refs["source"]["isViolatingRef"] is True
    assert t_refs["target"]["targetLabel"] == "s1"
    assert t_refs["target"]["isViolatingRef"] is False


def test_compatible_quoted_references_config_has_no_counterexample() -> None:
    # Enabling GuardInput and QuotedReferences yields the repaired configuration (COMPATIBLE)
    payload = get_counterexamples_for_config(FAMILY, COMPATIBLE)
    assert payload["status"] == "compatible"
    assert payload["outcome"] == "COMPATIBLE"
    assert payload["counterexamples"] == []


def test_undetermined_outcome_is_not_reported_as_established_violation(tmp_path: Path, monkeypatch) -> None:
    # Since the nested-containment fragment, no example configuration is UNDETERMINED (the former ones,
    # in guarded_workflows, lay outside the flat fragment only). A mandatory containment cycle leaves the
    # nested fragment: the failed design condition is UNDETERMINED (Lean `mandatory_cycle_outside_fragment`).
    family_dir = nested_family(tmp_path, "cycle", key=False).parent
    projection = tmp_path / "semantic_projection.json"
    projection.write_text(json.dumps({"products": [{"family": "nested_cycle", "configuration_id": "cycle",
                                                    "selected_features": ["Root", "Ids", "Ext"]}]}), encoding="utf-8")  # fmt: skip
    monkeypatch.setattr(adapter, "PROJECTION_PATH", projection)
    payload = get_counterexamples_for_config("nested_cycle", "cycle", family_dir=family_dir)
    assert payload["status"] == "undetermined"
    assert payload["outcome"] == "UNDETERMINED"
    assert payload["counterexamples"] == []
    assert "undetermined" in payload["message"].lower()


def test_modified_language_product_rejects_stale_counterexample(tmp_path: Path) -> None:
    # Copy the running example and modify its metamodel slightly so product_digest changes
    fam_copy = tmp_path / FAMILY
    shutil.copytree(family_dir(FAMILY), fam_copy)
    base_ecore = fam_copy / "base.ecore"
    txt = base_ecore.read_text(encoding="utf-8")
    # Add an extra EAttribute to State so the canonical language digest changes
    extra = '    <eStructuralFeatures xsi:type="ecore:EAttribute" name="note" eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString"/>\n'
    base_ecore.write_text(txt.replace("  </eClassifiers>\n  <eClassifiers", extra + "  </eClassifiers>\n  <eClassifiers", 1), encoding="utf-8")

    payload = get_counterexamples_for_config(FAMILY, INCOMPATIBLE, family_dir=fam_copy)
    assert payload["status"] == "stale_or_invalid"
    assert payload["counterexamples"] == []


@STALE
def test_tampered_witness_artifact_is_rejected(tmp_path: Path) -> None:
    rq2_copy = tmp_path / "rq2"
    w_src = RQ2_DIR / "witnesses" / FAMILY / INCOMPATIBLE
    w_dst = rq2_copy / "witnesses" / FAMILY / INCOMPATIBLE
    shutil.copytree(w_src, w_dst)
    manifest = json.loads((RQ2_DIR / "witness_manifest.json").read_text(encoding="utf-8"))
    subset = [m for m in manifest if m["family"] == FAMILY and m["configuration"] == INCOMPATIBLE]
    m_path = rq2_copy / "witness_manifest.json"
    m_path.write_text(json.dumps(subset), encoding="utf-8")

    original_value = get_counterexamples_for_config(FAMILY, INCOMPATIBLE)["counterexamples"][0]["naming_value"]
    # Replace the generated non-identifier with a valid identifier.
    for wname in ("w0_lexical", "w1_lexical"):
        xmi = w_dst / wname / "model.xmi"
        xmi.write_text(xmi.read_text(encoding="utf-8").replace(original_value, "v0"), encoding="utf-8")

    payload = get_counterexamples_for_config(
        FAMILY,
        INCOMPATIBLE,
        witness_manifest_path=m_path,
        rq2_dir=rq2_copy,
    )
    assert payload["status"] == "stale_or_invalid"
    assert payload["counterexamples"] == []
