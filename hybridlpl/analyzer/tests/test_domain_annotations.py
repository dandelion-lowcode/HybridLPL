"""Keys (Ecore ``iD``) and HLPL domain annotations (``urn:hlpl:domain``) in the base Ecore metamodel.

Step 3 (Lean: no root, models are forests; ``AttrDecl.isUnique`` is the key): a key is an Ecore ``iD``
attribute, unique model-wide among the instances of its class. The former annotation keys ``root`` and
``uniqueWithin`` and the statements ``root C`` / ``unique C.a within root`` are rejected with an
explanation. ``presentOneOf`` stays (tests/test_presence_invariants.py).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from authoring.hlpl_parser import load_hlpl_family
from fixtures.paths import family_dir

SOURCE = family_dir("statemachine_hier")
ID = ' iD="true"'


def ann(source: str = "urn:hlpl:domain", **details: str) -> str:
    inner = "".join(f'<details key="{k}" value="{v}"/>' for k, v in details.items())
    return f'<eAnnotations source="{source}">{inner}</eAnnotations>'


ECORE = """<?xml version='1.0' encoding='UTF-8'?>
<ecore:EPackage xmlns:xmi="http://www.omg.org/XMI" xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" name="statemachine" nsURI="https://hlpl.org/examples/statemachine" nsPrefix="stat" xmi:version="2.0">
  {pkg_ann}<eClassifiers xsi:type="ecore:EClass" name="StateMachine">{sm_ann}
    <eStructuralFeatures xsi:type="ecore:EReference" name="states" eType="#//State" upperBound="-1" containment="true"/>
    <eStructuralFeatures xsi:type="ecore:EReference" name="transitions" eType="#//Transition" upperBound="-1" containment="true"/>
  </eClassifiers>
  <eClassifiers xsi:type="ecore:EClass" name="State">{st_ann}
    <eStructuralFeatures xsi:type="ecore:EAttribute" name="name" eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString" lowerBound="1"{name_id}>{name_ann}</eStructuralFeatures>
  </eClassifiers>
  <eClassifiers xsi:type="ecore:EClass" name="Transition">
    <eStructuralFeatures xsi:type="ecore:EReference" name="source" eType="#//State" lowerBound="1">{ref_ann}</eStructuralFeatures>
    <eStructuralFeatures xsi:type="ecore:EReference" name="target" eType="#//State" lowerBound="1"/>
  </eClassifiers>
</ecore:EPackage>
"""
HEADER = 'family statemachine\nmetamodel "base.ecore"\nfeatures "family.uvl"\n'
BODY = "initialize State\ninitialize Transition\n"


def family(tmp: Path, stmts: str = "", module: str = "", **anns: str) -> Path:
    tmp.mkdir(parents=True, exist_ok=True)
    shutil.copy(SOURCE / "family.uvl", tmp / "family.uvl")
    keys = dict(pkg_ann="", sm_ann="", st_ann="", name_ann="", ref_ann="", name_id="")
    keys.update(anns)
    (tmp / "base.ecore").write_text(ECORE.format(**keys), encoding="utf-8")
    (tmp / "family.hlpl").write_text(HEADER + stmts + BODY + module, encoding="utf-8")
    return tmp / "family.hlpl"


def _uniques(fam) -> list:
    return [c for m in fam.modules for c in m.constraints if c.eClass.name == "UniqueNameConstraint"]


def test_ecore_id_is_a_global_key(tmp_path: Path) -> None:
    _, fam, _ = load_hlpl_family(family(tmp_path, name_id=ID))
    [u] = _uniques(fam)
    assert u.attribute.name == "name" and u.context.kind.name == "GLOBAL"
    assert u in fam.baseModule.constraints
    assert not hasattr(fam, "rootClass") or fam.eClass.findEStructuralFeature("rootClass") is None


def test_no_id_no_key(tmp_path: Path) -> None:
    _, fam, _ = load_hlpl_family(family(tmp_path))
    assert not _uniques(fam)


def test_other_annotation_sources_are_ignored(tmp_path: Path) -> None:
    _, fam, _ = load_hlpl_family(
        family(tmp_path, sm_ann=ann("http://example.org/other", root="true"), st_ann=ann("urn:other", x="y"))
    )
    assert not _uniques(fam)


@pytest.mark.parametrize(
    ("stmts", "anns", "message"),
    [
        ("root StateMachine\n", {}, "`root C` was removed"),
        ("unique State.name within root\n", {}, "unique"),
        ("", dict(sm_ann=ann(root="true")), "key 'root' on class 'StateMachine' is no longer supported: models are forests"),
        ("", dict(name_ann=ann(uniqueWithin="root")), "key 'uniqueWithin' on attribute 'State.name' is no longer supported: keys are Ecore iD"),
        ("", dict(st_ann=ann(uniqueWithin="root")), "key 'uniqueWithin' on class 'State' is no longer supported"),
        ("", dict(name_ann=ann(unique="true")), "Unknown urn:hlpl:domain key 'unique'"),
        ("", dict(ref_ann=ann(presentOneOf="x")), "reference 'Transition.source'"),
        ("", dict(pkg_ann=ann(presentOneOf="x")), "on package"),
    ],
)  # fmt: skip
def test_removed_and_invalid_domain_declarations_are_rejected(tmp_path: Path, stmts: str, anns: dict, message: str) -> None:
    with pytest.raises(ValueError, match=message.replace("`", ".").replace("(", ".").replace(")", ".")):
        load_hlpl_family(family(tmp_path, stmts, **anns))


EXTRA = (
    '<?xml version="1.0" encoding="UTF-8"?>\n<ecore:EPackage xmlns:xmi="http://www.omg.org/XMI" '
    'xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
    'name="extra" nsURI="https://hlpl.org/test/extra" nsPrefix="ex" xmi:version="2.0">\n'
    '  <eClassifiers xsi:type="ecore:EClass" name="Note">\n'
    '    <eStructuralFeatures xsi:type="ecore:EAttribute" name="text" '
    'eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString"{attr}</eStructuralFeatures>\n'
    "  </eClassifiers>\n</ecore:EPackage>\n"
)
EXTRA_MODULE = 'module extra {\n  import classifiers Note from "extra.ecore"\n}\nactivate extra when GraphicalStates\n'


def test_id_in_an_optional_module_classifier_is_a_key_of_that_module(tmp_path: Path) -> None:
    hlpl = family(tmp_path, module=EXTRA_MODULE)
    (tmp_path / "extra.ecore").write_text(EXTRA.format(attr=ID + ">"), encoding="utf-8")
    _, fam, _ = load_hlpl_family(hlpl)
    [u] = _uniques(fam)
    assert u.attribute.name == "text" and u in next(m for m in fam.modules if m.name == "extra").constraints


@pytest.mark.parametrize(("note", "message"), [
    (ann(uniqueWithin="root"), "no longer supported"),
    (ann(presentOneOf="text"), "domain annotations are read from the base metamodel only"),
])  # fmt: skip
def test_annotations_in_optional_module_classifiers_are_rejected(tmp_path: Path, note: str, message: str) -> None:
    hlpl = family(tmp_path, module=EXTRA_MODULE)
    (tmp_path / "extra.ecore").write_text(EXTRA.format(attr=">" + note), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_hlpl_family(hlpl)
