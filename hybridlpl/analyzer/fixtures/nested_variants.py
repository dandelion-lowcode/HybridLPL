"""Nested-containment families mirroring the Lean regressions (``Counterexamples.lean``, "Nested
containment (regression)"), used by ``tests/test_nested_containment.py`` and
``evaluation/focused_examples_reference.py``.

Every family has a class ``R``, a target class named by ``name : EString [1..1]``, and a ``Holder`` (held
by ``R.holders [*]``) whose single-valued reference ``r`` is written textually as an identifier
(``r=[T:ID]``) and resolved globally by the target's name (implicit scope). Models are forests (step 3:
no root), so ``R`` is an ordinary class; the holder keeps the attachment of the textual production
unambiguous. The key is a parameter of the family (``key=True``: Ecore ``iD`` on the target's name),
since keys are attribute declarations and no longer statements of a module. Features:

* ``Ids``: ``lexical T.name is ID`` (without it the identifier terminal does not cover the unrestricted
  names: a lexical failure);
* ``Ext``: one more containment role added by an ``extend`` module (a family-specific variation of the
  containment structure, see ``FAMILIES``).

Lean regressions (with ``Ids``; ``Ext`` as noted). Every class has two instances in a forest (Lean
``every_class_two_instances``), so no target is a singleton and a non-key name is a proved collision:

* ``nested``: ``R.as [*] A``, ``A.bs [*] B``, names of ``B``: non-key INCOMPATIBLE, key COMPATIBLE;
* ``chain``: ``R.cfg [0..1] Cfg``, ``Cfg.item [0..1] Item`` (``Ext`` adds ``R.items [*] Item``), names of
  ``Item``: non-key INCOMPATIBLE (before step 3: COMPATIBLE without ``Ext``, a singleton chain);
* ``recursion``: ``R.top [0..1] State``, with ``Ext`` ``State.sub [0..1] State``, names of ``State``:
  non-key INCOMPATIBLE (before step 3: COMPATIBLE without ``Ext``), key COMPATIBLE;
* ``cycle``: ``R.as [*] A``, ``A.b [1..1] B``, with ``Ext`` ``B.a [1..1] A``, names of ``A``: the mandatory
  cycle leaves the fragment, non-key UNDETERMINED (without ``Ext``, INCOMPATIBLE).
"""

from __future__ import annotations

from pathlib import Path

ECORE_NS = "http://www.eclipse.org/emf/2002/Ecore"
HEADER = ("<?xml version='1.0' encoding='UTF-8'?>\n<ecore:EPackage xmlns:xmi=\"http://www.omg.org/XMI\" "
          f'xmlns:ecore="{ECORE_NS}" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
          'name="{name}" nsURI="https://hlpl.org/tests/{name}" nsPrefix="{name}" xmi:version="2.0">\n')  # fmt: skip

# Containment roles: (owner, role, target, lower, upper); upper -1 is unbounded.
Role = tuple[str, str, str, int, int]

# family -> (target class, base classes besides R and Holder, base roles, role added by `Ext`)
FAMILIES: dict[str, tuple[str, list[str], list[Role], Role | None]] = {
    "nested": ("B", ["A", "B"], [("R", "as", "A", 0, -1), ("A", "bs", "B", 0, -1)], None),
    "chain": ("Item", ["Cfg", "Item"], [("R", "cfg", "Cfg", 0, 1), ("Cfg", "item", "Item", 0, 1)],
              ("R", "items", "Item", 0, -1)),
    "recursion": ("State", ["State"], [("R", "top", "State", 0, 1)], ("State", "sub", "State", 0, 1)),
    "cycle": ("A", ["A", "B"], [("R", "as", "A", 0, -1), ("A", "b", "B", 1, 1)], ("B", "a", "A", 1, 1)),
}  # fmt: skip

UVL = "features\n    Root\n        optional\n            Ids\n            Ext\n"
ALL_ON = dict(Root=True, Ids=True, Ext=True)


def _role(r: Role, href: str = "") -> str:
    _, name, target, lower, upper = r
    head = f'    <eStructuralFeatures xsi:type="ecore:EReference" name="{name}" lowerBound="{lower}" upperBound="{upper}" containment="true"'
    if not href:
        return f'{head} eType="#//{target}"/>\n'
    return f'{head}>\n      <eType href="{href}#//{target}" xsi:type="ecore:EClass"/>\n    </eStructuralFeatures>\n'  # fmt: skip


def _class(name: str, body: str) -> str:
    return f'  <eClassifiers xsi:type="ecore:EClass" name="{name}">\n{body}  </eClassifiers>\n'


def nested_family(tmp: Path, family: str, key: bool = True) -> Path:
    """Write the family into ``tmp/<family>[_nokey]`` and return its ``family.hlpl``."""
    target, classes, roles, ext = FAMILIES[family]
    out = tmp / (family if key else f"{family}_nokey")
    out.mkdir(parents=True, exist_ok=True)
    key_flag = ' iD="true"' if key else ""
    name_attr = (f'    <eStructuralFeatures xsi:type="ecore:EAttribute" name="name" '
                 f'eType="ecore:EDataType {ECORE_NS}#//EString" lowerBound="1"{key_flag}/>\n')  # fmt: skip
    body = {c: "".join(_role(r) for r in roles if r[0] == c) for c in ["R", *classes]}
    body["R"] += _role(("R", "holders", "Holder", 0, -1))
    body[target] += name_attr
    ref = f'    <eStructuralFeatures xsi:type="ecore:EReference" name="r" eType="#//{target}"/>\n'
    base = HEADER.format(name=f"nested_{family}") + _class("R", body["R"])
    base += "".join(_class(c, body[c]) for c in classes) + _class("Holder", ref) + "</ecore:EPackage>\n"
    (out / "base.ecore").write_text(base, encoding="utf-8")
    ext_module = ""
    if ext is not None:
        carrier = f"{ext[0]}Ext"
        role = _role(ext, href="base.ecore")
        (out / "ext.ecore").write_text(HEADER.format(name=f"nested_{family}_ext") + _class(carrier, role)
                                       + "</ecore:EPackage>\n", encoding="utf-8")  # fmt: skip
        ext_module = (f'module mod_ext {{\n  import classifiers {carrier} from "ext.ecore"\n'
                      f"  extend {ext[0]} from {carrier}.{ext[1]}\n}}\n\nactivate mod_ext when Ext\n")  # fmt: skip
    (out / "family.uvl").write_text(UVL, encoding="utf-8")
    (out / "mod_text.langium").write_text(
        f"grammar nested_{family}_text\nHolder returns Holder: 'ref' r=[{target}:ID] ';';\n"
        "hidden terminal WS: /\\s+/;\nterminal ID: /[_a-zA-Z][\\w_]*/;\n", encoding="utf-8")  # fmt: skip
    (out / "family.hlpl").write_text(
        f'family nested_{family}\nmetamodel "base.ecore"\nfeatures "family.uvl"\n'
        "address Holder.r at every site\n\n"
        'module mod_text {\n  grammar "mod_text.langium"\n}\n\n'
        f"module mod_ids {{\n  lexical {target}.name is ID\n}}\n\n"
        "activate mod_text when Root\nactivate mod_ids when Ids\n" + ext_module,
        encoding="utf-8",
    )  # fmt: skip
    return out / "family.hlpl"


def expected_outcome(family: str, cfg: dict[str, bool], key: bool) -> str:
    """Expected outcome of a configuration (the Lean regressions are the ``Ids`` cases above)."""
    ids, ext = cfg["Ids"], cfg["Ext"]
    cycle = family == "cycle" and ext
    if ids and key:
        return "COMPATIBLE"
    # a lexical failure (no ``Ids``) or a name collision (no key; no singleton targets in a forest)
    return "UNDETERMINED" if cycle else "INCOMPATIBLE"
