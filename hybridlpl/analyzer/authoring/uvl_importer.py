"""Flamapy-backed UVL importer & typed BooleanExpression DAG builder (V7)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import z3
from flamapy.metamodels.fm_metamodel.transformations import UVLReader
from flamapy.metamodels.pysat_metamodel.operations import PySATConfigurations
from flamapy.metamodels.pysat_metamodel.transformations import FmToPysat

from composition.bool_expr import parse_bool_ast
from models.ecore_registry import MetamodelRegistry


class ExpressionBuilder:
    """Interns BooleanExpression nodes into a variability.ExpressionPool (acyclic DAG)."""

    def __init__(
        self, reg: MetamodelRegistry, pool: Any, feature_by_name: dict[str, Any]
    ) -> None:
        self.reg = reg
        self.pool = pool
        self.feature_by_name = feature_by_name
        self._const_cache: dict[bool, Any] = {}
        self._feat_cache: dict[str, Any] = {}
        # Resume counter and caches from existing pool contents so IDs never collide.
        self._counter = len(pool.expressions)
        for expr in pool.expressions:
            ec = expr.eClass.name
            if ec == "Constant":
                self._const_cache[bool(expr.value)] = expr
            elif ec == "FeatureRef" and expr.feature is not None:
                self._feat_cache[expr.feature.name] = expr

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter}"

    def const(self, val: bool) -> Any:
        b = bool(val)
        if b not in self._const_cache:
            node = self.reg.create(
                "variability", "Constant", id=self._next_id("const"), value=b
            )
            self.pool.expressions.append(node)
            self._const_cache[b] = node
        return self._const_cache[b]

    def feat(self, name: str) -> Any:
        if name not in self.feature_by_name:
            raise ValueError(f"Undeclared feature '{name}' in BooleanExpression")
        if name not in self._feat_cache:
            node = self.reg.create(
                "variability",
                "FeatureRef",
                id=self._next_id("fref"),
                feature=self.feature_by_name[name],
            )
            self.pool.expressions.append(node)
            self._feat_cache[name] = node
        return self._feat_cache[name]

    def not_(self, op: Any) -> Any:
        node = self.reg.create(
            "variability", "Not", id=self._next_id("not"), operand=op
        )
        self.pool.expressions.append(node)
        return node

    def and_(self, ops: list[Any]) -> Any:
        if not ops:
            return self.const(True)
        if len(ops) == 1:
            return ops[0]
        node = self.reg.create("variability", "And", id=self._next_id("and"))
        node.operands.extend(ops)
        self.pool.expressions.append(node)
        return node

    def or_(self, ops: list[Any]) -> Any:
        if not ops:
            return self.const(False)
        if len(ops) == 1:
            return ops[0]
        node = self.reg.create("variability", "Or", id=self._next_id("or"))
        node.operands.extend(ops)
        self.pool.expressions.append(node)
        return node

    def implies(self, left: Any, right: Any) -> Any:
        node = self.reg.create(
            "variability", "Implies", id=self._next_id("imp"), left=left, right=right
        )
        self.pool.expressions.append(node)
        return node

    def iff(self, left: Any, right: Any) -> Any:
        node = self.reg.create(
            "variability", "Iff", id=self._next_id("iff"), left=left, right=right
        )
        self.pool.expressions.append(node)
        return node

    def from_str(self, expr_str: str) -> Any:
        return self.from_ast(parse_bool_ast(expr_str))

    def from_ast(self, ast: Any) -> Any:
        k = ast[0]
        if k == "const":
            return self.const(ast[1])
        if k == "var":
            return self.feat(ast[1])
        if k == "not":
            return self.not_(self.from_ast(ast[1]))
        if k == "and":
            return self.and_([self.from_ast(ast[1]), self.from_ast(ast[2])])
        if k == "or":
            return self.or_([self.from_ast(ast[1]), self.from_ast(ast[2])])
        if k == "implies":
            return self.implies(self.from_ast(ast[1]), self.from_ast(ast[2]))
        if k == "iff":
            return self.iff(self.from_ast(ast[1]), self.from_ast(ast[2]))
        raise ValueError(f"Unsupported AST node: {ast}")


def eval_bexpr(node: Any, cfg: dict[str, bool], memo: dict[int, bool] | None = None) -> bool:
    """Canonical evaluation of a variability.BooleanExpression EObject without Z3.

    Shared subexpressions (the expression pool is a DAG) are evaluated once per call (``memo``)."""
    if memo is None:
        memo = {}
    key = id(node)
    if key in memo:
        return memo[key]
    cname = node.eClass.name
    if cname == "Constant":
        res = bool(node.value)
    elif cname == "FeatureRef":
        res = bool(cfg.get(node.feature.name, False))
    elif cname == "Not":
        res = not eval_bexpr(node.operand, cfg, memo)
    elif cname == "And":
        res = all(eval_bexpr(op, cfg, memo) for op in node.operands)
    elif cname == "Or":
        res = any(eval_bexpr(op, cfg, memo) for op in node.operands)
    elif cname == "Implies":
        res = (not eval_bexpr(node.left, cfg, memo)) or eval_bexpr(node.right, cfg, memo)
    elif cname == "Iff":
        res = eval_bexpr(node.left, cfg, memo) == eval_bexpr(node.right, cfg, memo)
    else:
        raise ValueError(f"Unknown BooleanExpression EClass: {cname}")
    memo[key] = res
    return res


def bexpr_to_z3(
    node: Any, sym_map: dict[str, z3.BoolRef], memo: dict[str, z3.BoolRef] | None = None
) -> z3.BoolRef:
    """Compile a variability.BooleanExpression EObject DAG into Z3."""
    if memo is None:
        memo = {}
    if node.id in memo:
        return memo[node.id]
    cname = node.eClass.name
    if cname == "Constant":
        res = z3.BoolVal(bool(node.value))
    elif cname == "FeatureRef":
        fname = node.feature.name
        if fname not in sym_map:
            sym_map[fname] = z3.Bool(fname)
        res = sym_map[fname]
    elif cname == "Not":
        res = z3.Not(bexpr_to_z3(node.operand, sym_map, memo))
    elif cname == "And":
        ops = [bexpr_to_z3(op, sym_map, memo) for op in node.operands]
        res = z3.And(*ops) if ops else z3.BoolVal(True)
    elif cname == "Or":
        ops = [bexpr_to_z3(op, sym_map, memo) for op in node.operands]
        res = z3.Or(*ops) if ops else z3.BoolVal(False)
    elif cname == "Implies":
        res = z3.Implies(
            bexpr_to_z3(node.left, sym_map, memo),
            bexpr_to_z3(node.right, sym_map, memo),
        )
    elif cname == "Iff":
        res = bexpr_to_z3(node.left, sym_map, memo) == bexpr_to_z3(
            node.right, sym_map, memo
        )
    else:
        raise ValueError(f"Unknown BooleanExpression EClass: {cname}")
    memo[node.id] = cast(z3.BoolRef, res)
    return memo[node.id]


def import_uvl_to_ecore(
    reg: MetamodelRegistry, uvl_path: Path, pool: Any
) -> tuple[Any, dict[str, Any], z3.BoolRef]:
    """
    Import a UVL file via Flamapy into variability.FeatureModel + BooleanExpression EObjects,
    plus the exact Flamapy SAT-encoded Z3 formula.
    """
    fm = UVLReader(str(uvl_path)).transform()
    root_name = fm.root.name if fm.root else None
    if not root_name:
        raise ValueError(f"No root feature found in {uvl_path}")

    for feat in fm.get_features():
        if getattr(feat, "attributes", None):
            raise ValueError(f"Unsupported UVL feature attributes on '{feat.name}'")
        if feat.name.startswith("__aux_"):
            raise ValueError(f"Reserved prefix '__aux_' in feature '{feat.name}'")

    for rel in fm.get_relations():
        if rel.is_cardinal() and not (
            rel.is_mandatory()
            or rel.is_optional()
            or rel.is_alternative()
            or rel.is_or()
        ):
            raise ValueError(
                f"Unsupported UVL cardinality [{rel.card_min}..{rel.card_max}] under '{rel.parent.name}'"
            )

    fmodel = reg.create(
        "variability",
        "FeatureModel",
        id=f"fm_{root_name}",
        name=root_name,
        uvlPath=str(uvl_path),
    )
    feat_map: dict[str, Any] = {}
    for f in sorted(fm.get_features(), key=lambda x: x.name):
        fe = reg.create(
            "variability",
            "Feature",
            id=f"feat_{f.name}",
            name=f.name,
            isRoot=(f.name == root_name),
        )
        fmodel.features.append(fe)
        feat_map[f.name] = fe

    GroupKind = reg.cls("variability", "GroupKind")
    for idx, rel in enumerate(fm.get_relations()):
        if rel.is_mandatory():
            gk = GroupKind.MANDATORY
        elif rel.is_alternative():
            gk = GroupKind.ALTERNATIVE
        elif rel.is_or():
            gk = GroupKind.OR
        else:
            gk = GroupKind.OPTIONAL
        fg = reg.create(
            "variability",
            "FeatureGroup",
            id=f"grp_{idx}",
            kind=gk,
            parent=feat_map[rel.parent.name],
        )
        fg.children.extend(feat_map[c.name] for c in rel.children)
        fmodel.groups.append(fg)

    # Encode exact Flamapy SAT clauses into Z3
    sat = FmToPysat(fm).transform()
    sym_map: dict[str, z3.BoolRef] = {fname: z3.Bool(fname) for fname in feat_map}
    id_to_z3: dict[int, z3.BoolRef] = {}
    for fname, vid in sat.variables.items():
        id_to_z3[vid] = (
            sym_map[fname] if fname in sym_map else z3.Bool(f"__aux_{fname}_{vid}")
        )
    clauses = []
    for cl in sat.get_all_clauses().clauses:
        lits = []
        for lit in cl:
            vid = abs(lit)
            if vid not in id_to_z3:
                id_to_z3[vid] = z3.Bool(f"__aux_{vid}")
            v = id_to_z3[vid]
            lits.append(v if lit > 0 else z3.Not(v))
        clauses.append(
            z3.Or(*lits) if len(lits) > 1 else (lits[0] if lits else z3.BoolVal(False))
        )
    fm_z3 = cast(z3.BoolRef, z3.And(*clauses)) if clauses else z3.BoolVal(True)

    return fmodel, feat_map, fm_z3


def enumerate_uvl_configurations(
    uvl_path: Path,
) -> tuple[list[str], list[dict[str, bool]]]:
    """Parse UVL via Flamapy and enumerate all valid feature configurations."""
    fm = UVLReader(str(uvl_path)).transform()
    sat = FmToPysat(fm).transform()
    raw_cfgs = PySATConfigurations().execute(sat).get_result()
    all_features = sorted(f.name for f in fm.get_features())
    root_name = fm.root.name if fm.root else None
    optional_features = [f for f in all_features if f != root_name]

    configs: list[dict[str, bool]] = []
    seen: set[tuple[tuple[str, bool], ...]] = set()
    for rc in raw_cfgs:
        elems: dict[Any, Any] = rc.elements if hasattr(rc, "elements") else rc  # type: ignore[assignment]
        c = {f: bool(elems.get(f, False)) for f in all_features}
        key = tuple(sorted(c.items()))
        if key not in seen:
            seen.add(key)
            configs.append(c)

    configs.sort(key=lambda c: tuple(c[f] for f in optional_features))
    return all_features, configs
