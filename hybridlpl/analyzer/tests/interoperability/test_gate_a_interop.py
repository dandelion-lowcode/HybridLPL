"""Gate A: Real PyEcore <-> ecore.js interoperability tests (V7 Section 2)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from pyecore.ecore import (
    EAttribute,
    EBoolean,
    EClass,
    EEnum,
    EInt,
    EPackage,
    EReference,
    EString,
)
from pyecore.resources import URI, ResourceSet

from models.paths import ANALYZER, WORKBENCH


def _build_packages(out_dir: Path) -> tuple[EPackage, EPackage]:
    # 1. Domain EPackage with inheritance, enum, boolean, int, default, containment, cross-ref, opposite
    dom = EPackage("domain", nsURI="https://example.org/interop/domain", nsPrefix="dom")
    mode_enum = EEnum("ModeKind", literals=["FAST", "SAFE"])
    named = EClass("NamedElement", abstract=True)
    named.eStructuralFeatures.append(EAttribute("id", EString))
    named.eStructuralFeatures.append(EAttribute("name", EString))

    state = EClass("State", superclass=(named,))
    state.eStructuralFeatures.append(EAttribute("active", EBoolean, default_value=True))
    state.eStructuralFeatures.append(EAttribute("priority", EInt, default_value=1))
    state.eStructuralFeatures.append(
        EAttribute("mode", mode_enum, default_value=mode_enum.FAST)
    )

    trans = EClass("Transition")
    src_ref = EReference("source", state, containment=False, lower=1, upper=1)
    tgt_ref = EReference("target", state, containment=False, lower=1, upper=1)
    out_ref = EReference(
        "outgoing", trans, containment=False, lower=0, upper=-1, eOpposite=src_ref
    )
    src_ref.eOpposite = out_ref
    state.eStructuralFeatures.append(out_ref)
    trans.eStructuralFeatures.extend([src_ref, tgt_ref])

    sm = EClass("StateMachine")
    sm.eStructuralFeatures.append(
        EReference("states", state, containment=True, upper=-1)
    )
    sm.eStructuralFeatures.append(
        EReference("transitions", trans, containment=True, upper=-1)
    )

    dom.eClassifiers.extend([mode_enum, named, state, trans, sm])

    # 2. Custom EPackage referencing native Ecore EClass/EAttribute/EReference
    mapping = EPackage(
        "mapping", nsURI="https://example.org/interop/mapping", nsPrefix="map"
    )
    nm = EClass("NodeMapping")
    nm.eStructuralFeatures.append(EAttribute("id", EString))
    nm.eStructuralFeatures.append(
        EReference("domainClass", EClass.eClass, containment=False, lower=1, upper=1)
    )
    nm.eStructuralFeatures.append(
        EReference("labelAttr", EAttribute.eClass, containment=False, lower=0, upper=1)
    )
    nm.eStructuralFeatures.append(
        EReference(
            "containmentRef", EReference.eClass, containment=False, lower=1, upper=1
        )
    )
    mapping.eClassifiers.append(nm)

    rs = ResourceSet()
    r_dom = rs.create_resource(URI(str(out_dir / "domain.ecore")))
    r_dom.append(dom)
    r_dom.save()

    r_map = rs.create_resource(URI(str(out_dir / "mapping.ecore")))
    r_map.append(mapping)
    r_map.save()
    return dom, mapping


def test_gate_a_pyecore_ecorejs_roundtrip(tmp_path: Path) -> None:
    from models.ecore_utils import (
        require_eclass,
        require_eenum,
        require_enum_literal,
        require_estructural_feature,
        require_nsuri,
    )

    dom, mapping = _build_packages(tmp_path)
    rs = ResourceSet()
    rs.metamodel_registry[require_nsuri(dom)] = dom
    rs.metamodel_registry[require_nsuri(mapping)] = mapping

    StateMachine = require_eclass(dom, "StateMachine")
    State = require_eclass(dom, "State")
    Transition = require_eclass(dom, "Transition")
    ModeKind = require_eenum(dom, "ModeKind")
    NodeMapping = require_eclass(mapping, "NodeMapping")

    sm = StateMachine()
    s1 = State(
        id="s1",
        name="Idle",
        active=True,
        priority=2,
        mode=require_enum_literal(ModeKind, "SAFE"),
    )
    s2 = State(
        id="s2",
        name="Run",
        active=False,
        priority=5,
        mode=require_enum_literal(ModeKind, "FAST"),
    )
    t1 = Transition(source=s1, target=s2)
    sm.eGet("states").extend([s1, s2])
    sm.eGet("transitions").append(t1)

    r_dm = rs.create_resource(URI(str(tmp_path / "domain_model.xmi")))
    r_dm.append(sm)
    r_dm.save()

    nm = NodeMapping(
        id="state_node",
        domainClass=State,
        labelAttr=require_estructural_feature(State, "name"),
        containmentRef=require_estructural_feature(StateMachine, "states"),
    )
    r_mm = rs.create_resource(URI(str(tmp_path / "mapping_model.xmi")))
    r_mm.append(nm)
    r_mm.save()

    # Run Bun + ecore.js roundtrip
    ts_script = ANALYZER / "tests" / "interoperability" / "ecorejs_roundtrip.ts"
    proc = subprocess.run(
        ["bun", "run", str(ts_script), str(tmp_path)],
        cwd=str(WORKBENCH),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, (
        f"ecore.js failed: stdout={proc.stdout}\nstderr={proc.stderr}"
    )
    ts_out = json.loads((tmp_path / "ts_out.json").read_text(encoding="utf-8"))
    assert ts_out["ok"] is True
    assert ts_out["topClass"] == "StateMachine"
    assert ts_out["statesCount"] == 2
    assert [s["name"] for s in ts_out["states"]] == ["Idle", "Run"]
    assert ts_out["transitions"] == [{"source": "Idle", "target": "Run"}]
    assert ts_out["mappingInfo"] == {
        "id": "state_node",
        "domainClassRef": "State",
        "labelAttrRef": "name",
        "containmentRefName": "states",
    }

    # Reload TS-modified XMI back into PyEcore and verify semantic graph!
    rs2 = ResourceSet()
    rs2.metamodel_registry[require_nsuri(dom)] = dom
    r_back = rs2.get_resource(URI(str(tmp_path / "domain_model_from_ts.xmi")))
    sm_back = r_back.contents[0]
    assert sm_back.eClass.name == "StateMachine"
    states = sm_back.eGet("states")
    transitions = sm_back.eGet("transitions")
    assert len(states) == 2
    assert states[0].eGet("name") == "IdleUpdated"
    assert states[0].eGet("active") is True
    assert states[0].eGet("priority") == 2
    assert states[0].eGet("mode").name == "SAFE"
    assert states[1].eGet("name") == "Run"
    assert states[1].eGet("priority") == 5
    assert states[1].eGet("mode").name == "FAST"
    assert transitions[0].eGet("source") is states[0]
    assert transitions[0].eGet("target") is states[1]
