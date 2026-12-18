"""Shared Boolean presence-condition parser, evaluator, and Z3 compiler (V5 Task 1)."""

from __future__ import annotations

import re
from typing import Any, cast

import z3

_TOKEN_RE = re.compile(r"\s*(\(|\)|<=>|=>|&|\||!|[A-Za-z_][A-Za-z0-9_]*)\s*")


def _tokenize(expr: str) -> list[str]:
    tokens: list[str] = []
    pos = 0
    s = expr.strip()
    while pos < len(s):
        m = _TOKEN_RE.match(s, pos)
        if not m:
            raise ValueError(
                f"Invalid token in presence condition '{expr}' at position {pos}: '{s[pos:]}'"
            )
        tokens.append(m.group(1))
        pos = m.end()
    return tokens


def parse_bool_ast(expr: str) -> Any:
    """Parse a Boolean presence-condition expression into an AST."""
    s = (expr or "true").strip()
    if s.lower() == "true":
        return ("const", True)
    if s.lower() == "false":
        return ("const", False)

    # Support legacy Python-style operators if present
    s = re.sub(r"\band\b", "&", s)
    s = re.sub(r"\bor\b", "|", s)
    s = re.sub(r"\bnot\b", "!", s)

    tokens = _tokenize(s)
    pos = 0

    def _peek() -> str | None:
        return tokens[pos] if pos < len(tokens) else None

    def _consume() -> str:
        nonlocal pos
        tok = tokens[pos]
        pos += 1
        return tok

    def _parse_iff() -> Any:
        lhs = _parse_implies()
        while _peek() == "<=>":
            _consume()
            rhs = _parse_implies()
            lhs = ("iff", lhs, rhs)
        return lhs

    def _parse_implies() -> Any:
        lhs = _parse_or()
        while _peek() == "=>":
            _consume()
            rhs = _parse_or()
            lhs = ("implies", lhs, rhs)
        return lhs

    def _parse_or() -> Any:
        lhs = _parse_and()
        while _peek() == "|":
            _consume()
            rhs = _parse_and()
            lhs = ("or", lhs, rhs)
        return lhs

    def _parse_and() -> Any:
        lhs = _parse_not()
        while _peek() == "&":
            _consume()
            rhs = _parse_not()
            lhs = ("and", lhs, rhs)
        return lhs

    def _parse_not() -> Any:
        if _peek() == "!":
            _consume()
            return ("not", _parse_not())
        if _peek() == "(":
            _consume()
            inner = _parse_iff()
            if _peek() != ")":
                raise ValueError(f"Unmatched '(' in presence condition '{expr}'")
            _consume()
            return inner
        tok = _consume()
        if tok.lower() == "true":
            return ("const", True)
        if tok.lower() == "false":
            return ("const", False)
        return ("var", tok)

    ast = _parse_iff()
    if pos != len(tokens):
        raise ValueError(f"Unexpected trailing token '{tokens[pos]}' in '{expr}'")
    return ast


def eval_bool_ast(ast: Any, cfg: dict[str, bool]) -> bool:
    kind = ast[0]
    if kind == "const":
        return bool(ast[1])
    if kind == "var":
        return bool(cfg.get(ast[1], False))
    if kind == "not":
        return not eval_bool_ast(ast[1], cfg)
    if kind == "and":
        return eval_bool_ast(ast[1], cfg) and eval_bool_ast(ast[2], cfg)
    if kind == "or":
        return eval_bool_ast(ast[1], cfg) or eval_bool_ast(ast[2], cfg)
    if kind == "implies":
        return (not eval_bool_ast(ast[1], cfg)) or eval_bool_ast(ast[2], cfg)
    if kind == "iff":
        return eval_bool_ast(ast[1], cfg) == eval_bool_ast(ast[2], cfg)
    raise ValueError(f"Unknown AST node: {ast}")


def eval_pc(expr: str, cfg: dict[str, bool]) -> bool:
    """Evaluate a presence condition expression against a feature configuration."""
    return eval_bool_ast(parse_bool_ast(expr), cfg)


def ast_to_z3(ast: Any, sym_map: dict[str, z3.BoolRef]) -> z3.BoolRef:
    kind = ast[0]
    if kind == "const":
        return z3.BoolVal(bool(ast[1]))
    if kind == "var":
        name = ast[1]
        if name not in sym_map:
            sym_map[name] = z3.Bool(name)
        return sym_map[name]
    if kind == "not":
        return cast(z3.BoolRef, z3.Not(ast_to_z3(ast[1], sym_map)))
    if kind == "and":
        return cast(z3.BoolRef, z3.And(ast_to_z3(ast[1], sym_map), ast_to_z3(ast[2], sym_map)))
    if kind == "or":
        return cast(z3.BoolRef, z3.Or(ast_to_z3(ast[1], sym_map), ast_to_z3(ast[2], sym_map)))
    if kind == "implies":
        return z3.Implies(ast_to_z3(ast[1], sym_map), ast_to_z3(ast[2], sym_map))
    if kind == "iff":
        return cast(z3.BoolRef, ast_to_z3(ast[1], sym_map) == ast_to_z3(ast[2], sym_map))
    raise ValueError(f"Unknown AST node: {ast}")


def pc_to_z3(expr: str, sym_map: dict[str, z3.BoolRef]) -> z3.BoolRef:
    """Compile a presence condition expression into a Z3 BoolRef."""
    return ast_to_z3(parse_bool_ast(expr), sym_map)


def extract_ast_vars(ast: Any) -> set[str]:
    kind = ast[0]
    if kind == "const":
        return set()
    if kind == "var":
        return {ast[1]}
    if kind == "not":
        return extract_ast_vars(ast[1])
    return extract_ast_vars(ast[1]) | extract_ast_vars(ast[2])


def pc_vars(expr: str) -> set[str]:
    """Return all feature variable names referenced in a presence condition."""
    return extract_ast_vars(parse_bool_ast(expr))


def validate_family_presence_conditions(
    family_spec: dict[str, Any],
    feature_universe: set[str],
) -> None:
    """Validate unique module IDs, feature universe safety, and declared PC variables."""
    for fname in feature_universe:
        if fname.startswith("__aux_"):
            raise ValueError(f"Reserved prefix '__aux_' used in feature name '{fname}'")

    seen_ids: set[str] = set()
    for m in family_spec.get("modules", []):
        mid = m["id"]
        if mid in seen_ids:
            raise ValueError(
                f"Duplicate module id '{mid}' in family '{family_spec.get('family_id')}'"
            )
        seen_ids.add(mid)
        unknown = pc_vars(m["presence_condition"]) - feature_universe
        if unknown:
            raise ValueError(
                f"Undeclared feature(s) {sorted(unknown)} in presence_condition of module '{mid}'"
            )
