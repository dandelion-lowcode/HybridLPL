"""The independent witness validator must accept genuine addressability counterexamples and reject
defective or tampered ones. Witnesses are written to disk (XMI graph, domain package, claim) next to the
canonical snapshot of the actual derived language, and validated from those files only: the site, its
binding and terminal, keys, and reachability come from the snapshot, never from the claim.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from analysis.witness_validator import (
    concrete_value,
    encodable,
    language_digest,
    materialize_witness,
    validate_witness_dir,
)
from authoring.hlpl_parser import load_hlpl_family
from composition.canonical_language import canonical_language
from composition.direct_derive import derive_product_direct, make_feature_configuration
from fixtures.paths import RESULTS, family_dir

ID = {"name": "ID", "pattern": "/[_a-zA-Z][\\w_]*/"}
STRING = {"name": "STRING", "pattern": '/"(\\\\.|[^"\\\\])*"/'}
FREE = "some (HybridPLCore.SemVal.freeStr 0)"
IDV = "some (HybridPLCore.SemVal.idVal 1)"
IDV2 = "some (HybridPLCore.SemVal.idVal 2)"

HIER = dict(StateMachine=True, Domain=True, IdentifierNames=False, UnrestrictedNames=True, Notation=True,
            Graphical=True, GraphicalStates=True, GraphicalTransitions=False, Textual=True,
            TextualStates=False, TextualTransitions=True, QuotedReferences=False)  # fmt: skip
FLAT = dict(StateMachine=True, GraphicalStates=False, GraphicalTransitions=False, TextualStates=True,
            TextualTransitions=True, IdentifierNames=True, QuotedReferences=False)  # fmt: skip


def _family_dir(tmp: Path, family: str, optional_name: bool) -> Path:
    target = tmp / f"{family}_{int(optional_name)}"
    if not target.exists():
        shutil.copytree(family_dir(family), target)
        if optional_name:
            ecore = target / "base.ecore"
            text = ecore.read_text(encoding="utf-8")
            old = 'name="name" eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString" lowerBound="1"'
            assert text.count(old) == 1
            ecore.write_text(text.replace(old, old.replace('lowerBound="1"', 'lowerBound="0"')), encoding="utf-8")
    return target / "family.hlpl"


def _obj(oid, cls, parent=None, attrs=None, refs=None):
    return {"oid": oid, "class": cls, "parent": parent,
            "attributes": {f"State.{k}": v for k, v in (attrs or {}).items()}, "references": refs or {}}  # fmt: skip


def _witness(kind, names, target=1):
    objects = [_obj(0, "StateMachine")]
    for i, text in enumerate(names, start=1):
        objects.append(_obj(i, "State", [0, "StateMachine.states"], {"name": text}))
    t = len(objects)
    objects.append(_obj(t, "Transition", [0, "StateMachine.transitions"],
                        refs={"Transition.source": 1, "Transition.target": 1}))  # fmt: skip
    return dict(kind=kind, size=len(objects), bound=4, context=t, target=target, objects=objects)


SCENARIOS = {  # family, configuration, optional name
    "lexical": ("statemachine_hier", HIER, False),  # identifier-only references to unrestricted names
    "collision": ("statemachine_no_unique", FLAT, False),  # no key on State.name
    "omission": ("statemachine_hier", HIER | dict(IdentifierNames=True, UnrestrictedNames=False), True),
}


def _write(tmp: Path, scenario: str, witness: dict) -> Path:
    family, cfg, optional = SCENARIOS[scenario]
    reg, fam, _ = load_hlpl_family(_family_dir(tmp, family, optional))
    dlang, _ = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg))
    language = canonical_language(dlang)
    (tmp / "language.json").write_text(json.dumps(language, sort_keys=True, indent=1), encoding="utf-8")
    meta = dict(family=family, configuration_id="c", product_digest=language_digest(language), site="s",
                production="Transition", reference="Transition.source", binding="b")  # fmt: skip
    return materialize_witness(dlang.productPackage, witness, meta, tmp / "w")


def _validate(tmp: Path, scenario: str, witness: dict) -> dict:
    return validate_witness_dir(_write(tmp, scenario, witness))


@pytest.mark.parametrize(("scenario", "names"), [("lexical", [FREE]), ("collision", [IDV, IDV]), ("omission", ["none"])])
def test_genuine_witnesses_are_accepted(tmp_path: Path, scenario: str, names: list[str]) -> None:
    result = _validate(tmp_path, scenario, _witness(scenario, names))
    assert result["valid"], result["checks"]
    assert result["violation_kind"] == scenario
    # modelBound = (|classes| + 1) * maxComp = 4 * 1 (three classes, no required containment; forests since
    # step 3, before (|classes| + 2) * ((2 |classes| + 2) * maxComp) = 40)
    assert result["object_count"] <= result["theoretical_size_bound"] == 4


@pytest.mark.parametrize(("label", "scenario", "witness", "failed_check"), [
    ("name is an identifier", "lexical", _witness("lexical", [IDV]), "addressability_violated"),
    ("distinct names", "collision", _witness("collision", [IDV, IDV2]), "addressability_violated"),
    ("duplicate names violate the declared key", "lexical", _witness("collision", [IDV, IDV]), "key_uniqueness"),
    ("mandatory value missing", "lexical", _witness("omission", ["none"]), "mandatory_values_present"),
    ("omission claimed but a name exists", "omission", _witness("omission", [IDV]), "violation_matches_claim"),
    ("claimed target is not the violating object", "lexical", _witness("lexical", [IDV, FREE], target=1), "addressability_violated"),
    ("claimed target is not a target-class object", "lexical", _witness("lexical", [FREE], target=0), "target_is_intended_target"),
    ("too many objects", "collision", _witness("collision", [IDV] * 3), "within_size_bound"),  # 5 > modelBound 4
])  # fmt: skip
def test_defective_witnesses_are_rejected(tmp_path: Path, label: str, scenario: str, witness: dict, failed_check: str) -> None:
    result = _validate(tmp_path, scenario, witness)
    assert not result["valid"], label
    assert not result["checks"][failed_check], (label, result["checks"])


# --- tampering: every change that invalidates the claim must be rejected -----------------------------


def _tamper_meta(d: Path, **changes) -> None:
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    meta.update(changes)
    (d / "meta.json").write_text(json.dumps(meta), encoding="utf-8")


def _tamper_language(d: Path, edit, rehash: bool = True) -> None:
    path = d / json.loads((d / "meta.json").read_text(encoding="utf-8"))["language"]
    language = json.loads(path.read_text(encoding="utf-8"))
    edit(language)
    path.write_text(json.dumps(language), encoding="utf-8")
    if rehash:  # a consistent forgery: the claim names the forged digest
        _tamper_meta(d, product_digest=language_digest(language))


def _set_site_terminal(language: dict, name: str) -> None:
    for scope in language["integration"]["scopes"]:
        scope["site"][2]["terminal"] = ["TerminalDefinition", name]
    for p in language["textual"]["productions"]:
        if p["name"] == "Transition":
            stack = [p["body"]]
            while stack:
                n = stack.pop()
                if isinstance(n, dict):
                    if n.get("@") == "ReferenceSite":
                        n["terminal"] = ["TerminalDefinition", name]
                    stack.extend(n.values())
                elif isinstance(n, list):
                    stack.extend(n)


TAMPERING = [
    ("language changed without its digest", lambda d: _tamper_language(d, lambda lang: lang["constraints"].clear(), rehash=False), "language_matches_product_digest"),
    ("wrong target", lambda d: _tamper_meta(d, target_path="0/transitions.0"), "target_is_intended_target"),
    ("wrong context", lambda d: _tamper_meta(d, context_path="0/states.0"), "context_owns_reference"),
    ("nonexistent site", lambda d: _tamper_meta(d, production="NoSuchProduction"), "site_exists"),
    ("site of another reference", lambda d: _tamper_meta(d, reference="Transition.nothing"), "site_exists"),
    ("unreachable site", lambda d: _tamper_language(d, lambda lang: lang["integration"]["attachments"].clear()), "site_reachable_from_attachment"),
    ("terminal changed to STRING", lambda d: _tamper_language(d, lambda lang: _set_site_terminal(lang, "STRING")), "addressability_violated"),
    ("scope made non-global", lambda d: _tamper_language(d, lambda lang: [s["scopeExpr"].update(kind="OWNER") for s in lang["integration"]["scopes"]]), "single_global_binding"),
    ("binding removed", lambda d: _tamper_language(d, lambda lang: lang["integration"]["scopes"].clear()), "single_global_binding"),
    ("identifier restriction added", lambda d: _tamper_language(d, lambda lang: lang["constraints"].append({"@": "LexicalDomainConstraint", "attribute": ["EAttribute", "State.name"], "domain": "ID"})), "attribute_typing"),
    ("package diverges from the language", lambda d: (d / "domain.ecore").write_text((d / "domain.ecore").read_text(encoding="utf-8").replace('lowerBound="1"', 'lowerBound="0"', 1), encoding="utf-8"), "package_matches_language"),
    ("extra child in the graph", lambda d: (d / "model.xmi").write_text((d / "model.xmi").read_text(encoding="utf-8").replace("<states ", '<states name="extra"/>\n  <states ', 1), encoding="utf-8"), "size_matches_construction"),
    ("name changed in the graph", lambda d: (d / "model.xmi").write_text((d / "model.xmi").read_text(encoding="utf-8").replace(str(concrete_value(FREE)), "id0"), encoding="utf-8"), "addressability_violated"),
]  # fmt: skip


@pytest.mark.parametrize(("label", "tamper", "failed_check"), TAMPERING, ids=[t[0] for t in TAMPERING])
def test_tampered_lexical_witnesses_are_rejected(tmp_path: Path, label: str, tamper, failed_check: str) -> None:
    d = _write(tmp_path, "lexical", _witness("lexical", [FREE]))
    assert validate_witness_dir(d)["valid"]
    tamper(d)
    result = validate_witness_dir(d)
    assert not result["valid"], label
    assert not result["checks"][failed_check], (label, result["checks"])


def test_tampered_collision_with_added_key_is_rejected(tmp_path: Path) -> None:
    d = _write(tmp_path, "collision", _witness("collision", [IDV, IDV]))
    assert validate_witness_dir(d)["valid"]
    _tamper_language(d, lambda lang: lang["constraints"].append(
        {"@": "UniqueNameConstraint", "attribute": ["EAttribute", "State.name"], "context": {"@": "GlobalSelector", "kind": "GLOBAL", "steps": []}}))  # fmt: skip
    result = validate_witness_dir(d)
    assert not result["valid"] and not result["checks"]["key_uniqueness"]


def test_lexical_encodability_is_complete_over_the_abstraction() -> None:
    assert encodable(ID, "abc") and not encodable(ID, "a b") and not encodable(ID, "1a")
    assert encodable(STRING, 'say "hi" \\ there') and encodable(STRING, "free name 0")
    assert not encodable(STRING, 3)
    assert encodable({"name": "INT", "pattern": "/[0-9]+/"}, 42)
    assert not encodable({"name": "INT", "pattern": "/[0-9]+/"}, -1)


MANIFEST = RESULTS / "rq2" / "witness_manifest.json"


def _evidence_predates_forests() -> bool:
    """Witness evidence written before step 3 (rooted models: containment paths without a top-level index)."""
    if not MANIFEST.exists():
        return False
    entries = json.loads(MANIFEST.read_text(encoding="utf-8"))
    metas = [MANIFEST.parent / "witnesses" / e["id"] / "meta.json" for e in entries[:1]]
    return any(not json.loads(m.read_text(encoding="utf-8"))["context_path"].split("/")[0].isdigit() for m in metas if m.exists())


@pytest.mark.skipif(not MANIFEST.exists(), reason="run evaluation.audit_semantic_fragment first")
@pytest.mark.skipif(_evidence_predates_forests(), reason="RQ2 evidence predates step 3 (forests); rerun evaluation.audit_semantic_fragment")
def test_corpus_witness_artifacts_revalidate_from_disk() -> None:
    entries = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert entries
    for e in entries:
        result = validate_witness_dir(MANIFEST.parent / "witnesses" / e["id"])
        assert result["valid"], (e["id"], {k: v for k, v in result["checks"].items() if not v})
        assert e["object_count"] <= min(e["theoretical_size_bound"], result["theoretical_size_bound"])
        assert e["violation_kind"] in {"lexical", "collision", "omission"}
