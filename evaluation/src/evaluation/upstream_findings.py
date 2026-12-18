"""Source inconsistencies checked on the original upstream artifacts (DATASET_decisions D4).

Independent of the port (``scripts/port_corpus.py``) and of the prototype: the upstream FeatureIDE model
(``model.xml``) is enumerated by brute force, the upstream presence conditions (``presence`` annotations of
the 150% Ecore metamodel, Python-style Boolean text) are evaluated per configuration, and every reference
present in a configuration (its owner class and itself present) whose target class is absent is reported.

Part of ``uv run corpus``; writes ``results/corpus/upstream_findings.json``.
"""

from __future__ import annotations

import itertools
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from models.paths import RESULTS, upstream_dir

from evaluation import cli

CASES = {
    "Merlin-A ClassDiagrams": upstream_dir("merlin-a") / "merlin-a" / "x_adaptive_class_diagrams" / "AdaptiveClassDiagrams",
    "MERLIN ECommerce": upstream_dir("merlin-examples") / "merlin-examples" / "x_ECommerce" / "ECommerceCatalogue",
}
XSI = "{http://www.w3.org/2001/XMLSchema-instance}type"


def legacy_path(p: Path) -> str:
    """An upstream artifact's path as the stored findings record it (``corpus/upstream/<repo>/...``)."""
    parts = p.parts
    return "corpus/" + "/".join(parts[parts.index("upstream"):])


def feature_model(path: Path) -> tuple[list[str], Any, str]:
    """Features (without the root) and a validity predicate of a FeatureIDE model."""
    root = ET.parse(path).getroot()
    struct = root.find("struct")
    assert struct is not None
    top = list(struct)[0]
    names: list[str] = []
    checks: list[Any] = []

    def walk(node: ET.Element, parent: str | None) -> None:
        name = node.get("name")
        assert name is not None
        if parent is not None:
            names.append(name)
            checks.append(lambda c, n=name, p=parent: (not c[n]) or c[p])  # child implies parent
            if node.get("mandatory") == "true":
                checks.append(lambda c, n=name, p=parent: (not c[p]) or c[n])
        kids = [k for k in node if k.tag in ("and", "or", "alt", "feature")]
        kid_names = [k.get("name") for k in kids]
        if node.tag == "or" and kids:
            checks.append(lambda c, n=name, ks=kid_names: (not c[n]) or any(c[k] for k in ks))
        if node.tag == "alt" and kids:
            checks.append(lambda c, n=name, ks=kid_names: (not c[n]) or sum(c[k] for k in ks) == 1)
        for k in kids:
            walk(k, name)

    root_name = top.get("name") or ""
    walk(top, None)

    def expr(e: ET.Element) -> Any:
        tag = e.tag
        if tag == "var":
            v = (e.text or "").strip()
            return lambda c: True if v == root_name else c[v]
        args = [expr(x) for x in e]
        return {
            "imp": lambda c: (not args[0](c)) or args[1](c),
            "eq": lambda c: args[0](c) == args[1](c),
            "not": lambda c: not args[0](c),
            "conj": lambda c: all(a(c) for a in args),
            "disj": lambda c: any(a(c) for a in args),
        }[tag]

    cons = root.find("constraints")
    for rule in cons if cons is not None else []:
        checks.append(expr(list(rule)[0]))
    return names, (lambda c: all(ch({**c, root_name: True}) for ch in checks)), root_name


def condition(text: str | None, root_name: str) -> Any:
    if text is None:
        return lambda c: True
    py = re.sub(r"\btrue\b", "True", re.sub(r"\bfalse\b", "False", text))
    code = compile(py, "<condition>", "eval")
    return lambda c: bool(eval(code, {"__builtins__": {}}, {**c, root_name: True}))  # noqa: S307


def presence(el: ET.Element) -> str | None:
    for ann in el.findall("eAnnotations"):
        if ann.get("source") == "presence":
            for d in ann.findall("details"):
                if d.get("key") == "condition":
                    return d.get("value")
    return None


def check(case: Path) -> dict[str, Any]:
    ecore = next(case.glob("*.ecore"))
    names, valid, root_name = feature_model(case / "model.xml")
    pkg = ET.parse(ecore).getroot()
    classes = {c.get("name"): c for c in pkg.findall("eClassifiers") if c.get(XSI) == "ecore:EClass"}
    cls_cond = {n: condition(presence(c), root_name) for n, c in classes.items()}
    refs = [(n, f.get("name"), (f.get("eType") or "").split("//")[-1], condition(presence(f), root_name),
             f.get("containment") == "true")
            for n, c in classes.items() for f in c.findall("eStructuralFeatures")
            if f.get(XSI) == "ecore:EReference"]  # fmt: skip
    configs = [dict(zip(names, bits, strict=True)) for bits in itertools.product((False, True), repeat=len(names))]
    configs = [c for c in configs if valid(c)]
    findings: dict[str, dict[str, Any]] = {}
    for c in configs:
        for owner, ref, target, cond, containment in refs:
            if cls_cond[owner](c) and cond(c) and target in classes and not cls_cond[target](c):
                f = findings.setdefault(f"{owner}.{ref}", dict(
                    target=target, containment=containment, owner_condition=presence(classes[owner]),
                    reference_condition=next(presence(x) for x in classes[owner].findall("eStructuralFeatures")
                                             if x.get("name") == ref),
                    target_condition=presence(classes[target]), configurations=0, example=None))  # fmt: skip
                f["configurations"] += 1
                f["example"] = f["example"] or sorted(k for k, v in c.items() if v)
    return dict(artifact=legacy_path(ecore),
                feature_model=legacy_path(case / "model.xml"),
                valid_configurations=len(configs), findings=findings)  # fmt: skip


def main(argv: list[str] | None = None) -> None:
    cli.parser(__doc__).parse_args(argv)
    out = {name: check(path) for name, path in cli.bar(CASES.items(), "upstream findings", len(CASES), "cases")}
    (RESULTS / "corpus").mkdir(parents=True, exist_ok=True)
    (RESULTS / "corpus" / "upstream_findings.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
