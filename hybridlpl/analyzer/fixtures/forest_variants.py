"""Small families for forest models (step 3: no root class), shared by tests.

``two_containment_family``: ``Machine`` holds ``Link`` objects in two containments with the same owner and
target type (``Machine.inps``, ``Machine.outps``), as Capone-CS Factories does; ``Machine`` and ``Probe``
are held by no containment, so they are top-level objects. The attachment of ``Link`` is ambiguous and
written out (one per containment, in two modules); those of ``Machine`` and ``Probe`` are inferred (top
level), and the site ``Probe.l`` gets the implicit global scope named by ``Link.name``. ``key`` makes
``Link.name`` an Ecore ``iD`` key. Features: ``Outs`` (the second attachment), ``Probes`` (the textual
probes and so the site), ``Graphical`` (one node mapping per containment).
"""

from __future__ import annotations

from pathlib import Path

ESTRING = "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString"

ECORE = f"""<?xml version="1.0" encoding="UTF-8"?>
<ecore:EPackage xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" name="twocont" nsURI="urn:test:twocont" nsPrefix="twocont">
  <eClassifiers xsi:type="ecore:EClass" name="Machine">
    <eStructuralFeatures xsi:type="ecore:EAttribute" name="name" lowerBound="1" eType="{ESTRING}" iD="true"/>
    <eStructuralFeatures xsi:type="ecore:EReference" name="inps" upperBound="-1" eType="#//Link" containment="true"/>
    <eStructuralFeatures xsi:type="ecore:EReference" name="outps" upperBound="-1" eType="#//Link" containment="true"/>
  </eClassifiers>
  <eClassifiers xsi:type="ecore:EClass" name="Link">
    <eStructuralFeatures xsi:type="ecore:EAttribute" name="name" lowerBound="1" eType="{ESTRING}"KEY/>
  </eClassifiers>
  <eClassifiers xsi:type="ecore:EClass" name="Probe">
    <eStructuralFeatures xsi:type="ecore:EReference" name="l" lowerBound="1" eType="#//Link"/>
  </eClassifiers>
</ecore:EPackage>
"""

UVL = """features
    TwoCont
        optional
            Outs
            Probes
            Graphical
"""

TERMINALS = """hidden terminal WS: /\\s+/;
terminal ID: /[_a-zA-Z][\\w_]*/;
terminal STRING: /"(\\\\.|[^"\\\\])*"/;
"""

TEXT = "grammar twocont_text\nMachine returns Machine: 'machine' name=ID '{' '}';\nLink returns Link: 'link' name=ID ';';\n" + TERMINALS
PROBE = "grammar twocont_probe\nProbe returns Probe: 'probe' l=[Link:ID] ';';\n" + TERMINALS

ATTACH_LINK = "  attach Link to Machine.inps\n"

HLPL = """family twocont
metamodel "base.ecore"
features "family.uvl"
represent Machine
represent Link
lexical Link.name is ID
address Probe.l at every site

module m_text {
  grammar "text.langium"
ATTACH}

module m_outs {
  attach Link to Machine.outps
}

module m_probe {
  grammar "probe.langium"
}

module m_graphical {
  node link_in for Link in Machine.inps {
    shape rounded
    label .name
    endpoint
  }
  node link_out for Link in Machine.outps {
    shape rounded
    label .name
    endpoint
  }
  create link_in { .name from input ID }
  create link_out { .name from input ID }
}

activate m_text when true
activate m_outs when Outs
activate m_probe when Probes
activate m_graphical when Graphical
"""


def two_containment_family(tmp: Path, key: bool = True, attach_link: bool = True) -> Path:
    """Write the family into ``tmp/twocont_<key>_<attach>`` and return its ``family.hlpl``."""
    d = tmp / f"twocont_{int(key)}_{int(attach_link)}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "base.ecore").write_text(ECORE.replace("KEY", ' iD="true"' if key else ""), encoding="utf-8")
    (d / "family.uvl").write_text(UVL, encoding="utf-8")
    (d / "text.langium").write_text(TEXT, encoding="utf-8")
    (d / "probe.langium").write_text(PROBE, encoding="utf-8")
    hlpl = HLPL.replace("ATTACH", ATTACH_LINK if attach_link else "")
    if not attach_link:
        hlpl = hlpl.replace("module m_outs {\n  attach Link to Machine.outps\n}\n\n", "").replace("activate m_outs when Outs\n", "")
    (d / "family.hlpl").write_text(hlpl, encoding="utf-8")
    return d / "family.hlpl"
