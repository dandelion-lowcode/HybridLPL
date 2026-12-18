"""Native Langium grammar importer producing textual.GrammarFragment EObjects (V7)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from collections.abc import Callable
from typing import Any

from pyecore.ecore import EAttribute, EReference

from models.ecore_registry import MetamodelRegistry
from models.paths import REPO, WORKBENCH

PREDEFINED_TERMINALS = {
    "WS": {"pattern": r"/\s+/", "hidden": True},
    "SL_COMMENT": {"pattern": r"/\/\/[^\n\r]*/", "hidden": True},
    "ID": {"pattern": r"/[_a-zA-Z][\w_]*/", "hidden": False},
    "STRING": {"pattern": r'/"(\\.|[^"\\])*"/', "hidden": False},
    "INT": {"pattern": r"/[0-9]+/", "hidden": False},
    "BOOLEAN": {"pattern": r"/(true|false)/", "hidden": False},
}


DUMPER = WORKBENCH / "tools" / "langium_ast_dump.ts"



def _portable_uri(path: Path | str) -> str:
    """The grammar's location for provenance: relative to the repository root when inside it,
    with forward slashes, so that exported models do not record the machine's absolute paths."""
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(REPO).as_posix()
    except ValueError:
        return resolved.as_posix()

def parse_langium_grammars(grammar_paths: list[Path]) -> dict[Path, dict[str, Any]]:
    """Parse .langium grammars with Langium's native parser in one process (starting Bun and Langium costs
    more than parsing a grammar); the AST of each grammar, by path. A grammar with a parse error raises."""
    paths = list(dict.fromkeys(grammar_paths))
    if not paths:
        return {}
    proc = subprocess.run(
        ["bun", "run", str(DUMPER), "--batch", *map(str, paths)],
        cwd=str(WORKBENCH),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if proc.returncode != 0:
        raise ValueError(f"Langium parser failed on {[str(p) for p in paths]}: {proc.stderr or proc.stdout}")
    asts: dict[Path, dict[str, Any]] = {}
    for path, entry in zip(paths, json.loads(proc.stdout), strict=True):
        if "errors" in entry:
            raise ValueError(f"Langium parse error in {path}: {json.dumps(entry['errors'])}")
        asts[path] = entry["ast"]
    return asts


def import_langium_fragment(
    reg: MetamodelRegistry,
    grammar_path: Path,
    domain_classes: dict[str, Any],
    frag_id: str,
    extra_features: Callable[[Any], dict[str, list[Any]]] | None = None,
    ast: dict[str, Any] | None = None,
) -> tuple[Any, dict[str, Any], dict[str, Any]]:
    """
    Parse an actual .langium grammar via Langium's native parser and build
    a typed textual.GrammarFragment EObject; ``ast`` is the grammar's AST if
    already parsed (``parse_langium_grammars``).
    Returns (GrammarFragment, productions_by_name, sites_by_id).
    """
    if ast is None:
        ast = parse_langium_grammars([grammar_path])[grammar_path]
    gfrag = reg.create(
        "textual",
        "GrammarFragment",
        id=frag_id,
        name=ast.get("name") or frag_id,
        sourceUri=_portable_uri(grammar_path),
    )

    # Register predefined + declared terminals
    term_map: dict[str, Any] = {}
    for tname, tspec in PREDEFINED_TERMINALS.items():
        td = reg.create(
            "textual",
            "TerminalDefinition",
            id=f"term_{frag_id}_{tname}",
            name=tname,
            pattern=tspec["pattern"],
            hidden=tspec["hidden"],
            isPredefined=True,
        )
        gfrag.terminals.append(td)
        term_map[tname] = td

    for r in ast.get("rules", []):
        if r.get("kind") == "TerminalRule":
            tname = r["name"]
            pat = r.get("pattern", "")
            hid = bool(r.get("hidden", False))
            if tname in term_map:
                term_map[tname].pattern = pat
                term_map[tname].hidden = hid
                term_map[tname].isPredefined = (
                    pat == PREDEFINED_TERMINALS[tname]["pattern"]
                    and hid == PREDEFINED_TERMINALS[tname]["hidden"]
                )
            else:
                td = reg.create(
                    "textual",
                    "TerminalDefinition",
                    id=f"term_{frag_id}_{tname}",
                    name=tname,
                    pattern=pat,
                    hidden=hid,
                    isPredefined=False,
                )
                gfrag.terminals.append(td)
                term_map[tname] = td

    # Pass 1: Create Production shells
    prod_map: dict[str, Any] = {}
    parser_rules = [r for r in ast.get("rules", []) if r.get("kind") == "ParserRule"]
    for r in parser_rules:
        pname = r["name"]
        stype_name = r.get("returnType") or pname
        if stype_name not in domain_classes:
            raise ValueError(
                f"Langium rule '{pname}' returns unknown domain EClass '{stype_name}'"
            )
        scls = domain_classes[stype_name]
        prod = reg.create(
            "textual",
            "Production",
            id=f"prod_{frag_id}_{pname}",
            name=pname,
            semanticType=scls,
            isEntryCandidate=bool(r.get("entry", False)),
            body=reg.create("textual", "Sequence", multiplicity="1"),
        )
        gfrag.productions.append(prod)
        prod_map[pname] = prod

    # Pass 2: Build GrammarExpression trees
    sites_map: dict[str, Any] = {}
    site_counter = 0

    def _build_expr(node: dict[str, Any], cur_prod: Any) -> Any:
        nonlocal site_counter
        kind = node.get("kind")
        mult = node.get("multiplicity", "1")
        scls = cur_prod.semanticType
        # own and inherited features, plus features that modules add to the class or its supertypes;
        # alternative modules may add same-named features (DATASET D3, D12): the first candidate of the kind
        # and type the grammar position requires is chosen, in the order the grammar's module prefers
        # (`extra_features` of the HLPL loader: own module, then modules entailed by the grammar's module)
        extras = extra_features(scls) if extra_features else {}

        def _feat(fname: str, accept: Callable[[Any], bool]) -> Any:
            own = scls.findEStructuralFeature(fname)
            if own is not None:
                return own
            cands = extras.get(fname, [])
            return next((c for c in cands if accept(c)), cands[0] if cands else None)

        if kind == "Sequence":
            seq = reg.create("textual", "Sequence", multiplicity=mult)
            for el in node.get("elements", []):
                seq.elements.append(_build_expr(el, cur_prod))
            return seq
        if kind == "Alternative":
            alt = reg.create("textual", "Alternative", multiplicity=mult)
            for op in node.get("options", []):
                alt.options.append(_build_expr(op, cur_prod))
            return alt
        if kind == "Keyword":
            return reg.create(
                "textual", "Keyword", value=node["value"], multiplicity=mult
            )
        if kind == "RuleCall":
            tname = node["ruleName"]
            if tname not in prod_map:
                return reg.create(
                    "textual",
                    "UnsupportedGrammarNode",
                    kind=f"UnknownRuleCall:{tname}",
                    sourceSpan=node.get("span", ""),
                    multiplicity=mult,
                )
            return reg.create(
                "textual", "RuleCall", target=prod_map[tname], multiplicity=mult
            )
        if kind == "AttributeAssignment":
            fname = node["feature"]
            sf = _feat(fname, lambda f: isinstance(f, EAttribute))
            if not isinstance(sf, EAttribute):
                return reg.create(
                    "textual",
                    "UnsupportedGrammarNode",
                    kind=f"InvalidAttr:{fname}",
                    sourceSpan=node.get("span", ""),
                    multiplicity=mult,
                )
            aa = reg.create(
                "textual",
                "AttributeAssignment",
                id=f"aa_{cur_prod.name}_{fname}",
                feature=sf,
                operator=node.get("operator", "="),
                multiplicity=mult,
            )
            for tn in node.get("terminals", []):
                if tn in term_map:
                    aa.terminals.append(term_map[tn])
            return aa
        if kind == "AssignmentOrCall":
            fname = node["feature"]
            tgt_name = node["target"]
            sf = _feat(fname, (lambda f: isinstance(f, EAttribute)) if tgt_name in term_map
                       else (lambda f: isinstance(f, EReference) and bool(f.containment)))
            if isinstance(sf, EAttribute) and tgt_name in term_map:
                aa = reg.create(
                    "textual",
                    "AttributeAssignment",
                    id=f"aa_{cur_prod.name}_{fname}",
                    feature=sf,
                    operator=node.get("operator", "="),
                    multiplicity=mult,
                )
                aa.terminals.append(term_map[tgt_name])
                return aa
            if isinstance(sf, EReference) and sf.containment and tgt_name in prod_map:
                return reg.create(
                    "textual",
                    "ContainmentAssignment",
                    feature=sf,
                    productionCall=prod_map[tgt_name],
                    operator=node.get("operator", "+="),
                    multiplicity=mult,
                )
            return reg.create(
                "textual",
                "UnsupportedGrammarNode",
                kind=f"InvalidAssign:{fname}={tgt_name}",
                sourceSpan=node.get("span", ""),
                multiplicity=mult,
            )
        if kind == "ReferenceSite":
            fname = node["feature"]
            tname = node["targetType"]
            term_name = node.get("terminal", "ID")
            tcls = domain_classes.get(tname)
            sf = _feat(fname, lambda f: isinstance(f, EReference) and not f.containment
                       and getattr(f.eType, "name", None) == tname)
            td = term_map.get(term_name)
            if not isinstance(sf, EReference) or tcls is None or td is None:
                return reg.create(
                    "textual",
                    "UnsupportedGrammarNode",
                    kind=f"InvalidRefSite:{fname}->{tname}",
                    sourceSpan=node.get("span", ""),
                    multiplicity=mult,
                )
            site_counter += 1
            sid = f"{cur_prod.name}.{fname}#{site_counter}"
            rs_obj = reg.create(
                "textual",
                "ReferenceSite",
                id=sid,
                feature=sf,
                targetType=tcls,
                terminal=td,
                multiplicity=mult,
            )
            sites_map[sid] = rs_obj
            return rs_obj
        return reg.create(
            "textual",
            "UnsupportedGrammarNode",
            kind=node.get("rawType", kind),
            sourceSpan=node.get("span", ""),
            multiplicity=mult,
        )

    for r in parser_rules:
        prod = prod_map[r["name"]]
        if r.get("body"):
            prod.body = _build_expr(r["body"], prod)

    return gfrag, prod_map, sites_map
