"""Lexical-domain refinement (`restrict C.a to D`) versus a conditional lexical-domain constraint
(`lexical C.a is D`).

Regression of a materialization defect: the refinement targets the source attribute, but the product
materializer only overrode cloned constraints, so a product without a prior lexical constraint lost the
identifier domain that the symbolic analysis recognized (symbolic and product outcomes disagreed).
Also: absent targets, conflicting, duplicate and redundant declarations, direct versus lifted
derivation, generated editor metadata, and the graphical inputs narrowed by the attribute's restriction.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest
import z3

from analysis.ecore_capabilities import derive_guarded_capabilities
from analysis.ecore_product_analyzer import analyze_product_ecore
from analysis.ecore_symbolic_analyzer import derive_obligations, evaluate_compat_outcome, solve_compatibility
from authoring.hlpl_parser import load_hlpl_family
from authoring.uvl_importer import enumerate_uvl_configurations
from composition.canonical_language import canonical_signature
from composition.direct_derive import derive_product_direct, make_feature_configuration
from composition.lifted_ir import lift_family, specialize_lifted
from fixtures.paths import family_dir
from generators.ecore_product_generator import build_product_descriptor

SOURCE = family_dir("statemachine_hier")
NAME_DECL = re.compile(r"^  (?:lexical State\.name is ID|restrict State\.name to ID)\n", re.M)
EXTRA_ECORE = """<?xml version="1.0" encoding="UTF-8"?>
<ecore:EPackage xmlns:xmi="http://www.omg.org/XMI" xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" name="notes" nsURI="https://hlpl.org/test/notes" nsPrefix="nt" xmi:version="2.0">
  <eClassifiers xsi:type="ecore:EClass" name="Note">
    <eStructuralFeatures xsi:type="ecore:EAttribute" name="text" eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString"/>
  </eClassifiers>
</ecore:EPackage>
"""


def variant(tmp: Path, name: str, decl: str, extra: str = "") -> Path:
    """Running example whose IdentifierNames module declares the name domain with ``decl``."""
    target = tmp / name
    shutil.copytree(SOURCE, target)
    text = (target / "family.hlpl").read_text(encoding="utf-8")
    assert len(NAME_DECL.findall(text)) == 1
    text = NAME_DECL.sub(decl, text) + extra
    (target / "family.hlpl").write_text(text, encoding="utf-8")
    (target / "notes.ecore").write_text(EXTRA_ECORE, encoding="utf-8")
    return target / "family.hlpl"


def _lex(dlang) -> list[tuple[str, str]]:
    return sorted((f"{c.attribute.eContainingClass.name}.{c.attribute.name}", c.domain.name)
                  for c in dlang.semanticConstraints if c.eClass.name == "LexicalDomainConstraint")  # fmt: skip


def evaluate(hlpl: Path) -> dict:
    """Per configuration: effective lexical constraints, direct/lifted agreement, both analyses."""
    reg, fam, meta = load_hlpl_family(hlpl)
    val = lift_family(reg, fam)
    cap, _ = derive_guarded_capabilities(reg, val)
    cmod = derive_obligations(reg, val, cap)
    solve = solve_compatibility(cmod, meta["fm_z3"])
    _, configs = enumerate_uvl_configurations(Path(fam.featureModel.uvlPath))
    rows = {}
    for i, cfg in enumerate(configs):
        fcfg = make_feature_configuration(reg, fam.featureModel, cfg, cfg_id=f"c{i}")
        dlang, ctx = derive_product_direct(reg, fam, fcfg)
        lifted, _ = specialize_lifted(reg, val, make_feature_configuration(reg, fam.featureModel, cfg, cfg_id=f"c{i}"))
        d_err = any(d.severity == "ERROR" for d in dlang.diagnostics)
        l_err = any(d.severity == "ERROR" for d in lifted.diagnostics)
        assert d_err == l_err, f"c{i}: direct and lifted derivation resolve the declarations differently"
        if not d_err:
            assert canonical_signature(dlang) == canonical_signature(lifted), f"c{i}"
            assert _lex(dlang) == _lex(lifted), f"c{i}"
        rep = analyze_product_ecore(reg, fam, dlang, ctx)
        symbolic = evaluate_compat_outcome(cmod, cfg)
        if not d_err:
            assert symbolic == rep["outcome"], f"c{i}: symbolic {symbolic} vs product {rep['outcome']}"
        rows[tuple(sorted(k for k, v in cfg.items() if v))] = dict(
            error=d_err, lex=_lex(dlang), outcome=rep["outcome"], symbolic=symbolic,
            signature=None if d_err else canonical_signature(dlang),
            constraints=None if d_err else build_product_descriptor(dlang)["integration"]["constraints"])  # fmt: skip
    return dict(rows=rows, solve=solve, fm=meta["fm_z3"])


@pytest.fixture(scope="module")
def lexical_and_restrict(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("lexical_refinement")
    return (evaluate(variant(tmp, "lexical", "  lexical State.name is ID\n")),
            evaluate(variant(tmp, "restrict", "  restrict State.name to ID\n")))  # fmt: skip


def test_restrict_yields_the_lexical_constraint_in_every_product(lexical_and_restrict) -> None:
    old, new = lexical_and_restrict
    assert old["rows"].keys() == new["rows"].keys() and len(old["rows"]) == 36
    for key, a in old["rows"].items():
        b = new["rows"][key]
        assert a == b, key
        # identifier-only names exactly when IdentifierNames is selected
        assert (a["lex"] == [("State.name", "ID")]) == ("IdentifierNames" in key)


def test_restrict_and_lexical_formulas_are_equivalent(lexical_and_restrict) -> None:
    old, new = lexical_and_restrict
    for out in ("COMPATIBLE", "INCOMPATIBLE", "UNDETERMINED", "UNSUPPORTED", "EXCLUDED"):
        s = z3.Solver()
        s.add(old["fm"], z3.Xor(old["solve"]["z3_by_out"][out], new["solve"]["z3_by_out"][out]))
        assert s.check() == z3.unsat, out


def test_editor_metadata_carries_the_refined_domain(lexical_and_restrict) -> None:
    _, new = lexical_and_restrict
    for key, row in new["rows"].items():
        if "IdentifierNames" in key and not row["error"]:
            assert {"kind": "LexicalDomainConstraint", "attribute": "name", "owner_class": "State",
                    "domain": "ID"} in row["constraints"]  # fmt: skip


NOTES = ('module mod_notes {\n  import classifiers Note from "notes.ecore"\n}\n'
         "activate mod_notes when GraphicalStates\n")  # fmt: skip


def test_refinement_of_an_absent_attribute_has_no_effect(tmp_path: Path) -> None:
    hlpl = variant(tmp_path, "absent", "  restrict State.name to ID\n  restrict Note.text to ID\n", NOTES)
    rows = evaluate(hlpl)["rows"]
    for key, row in rows.items():
        expected = [("State.name", "ID")] if "IdentifierNames" in key else []
        if "IdentifierNames" in key and "GraphicalStates" in key:
            expected = [("Note.text", "ID"), ("State.name", "ID")]
        assert not row["error"] or "GraphicalStates" in key, key  # an unreferenced class may fail structurally
        if not row["error"]:
            assert row["lex"] == expected, key


CONFLICT = "module mod_conflict {\n  restrict State.name to STRING\n}\nactivate mod_conflict when QuotedReferences\n"


def test_conflicting_refinements_are_rejected_by_both_derivations(tmp_path: Path) -> None:
    rows = evaluate(variant(tmp_path, "conflict", "  restrict State.name to ID\n", CONFLICT))["rows"]
    for key, row in rows.items():
        assert row["error"] == ("IdentifierNames" in key and "QuotedReferences" in key), key


def test_conflict_on_an_absent_attribute_is_resolved_alike(tmp_path: Path) -> None:
    extra = NOTES + "module mod_conflict {\n  restrict Note.text to STRING\n}\nactivate mod_conflict when QuotedReferences\n"
    evaluate(variant(tmp_path, "absent_conflict", "  restrict State.name to ID\n  restrict Note.text to ID\n", extra))


DUPLICATE = "module mod_again {\n  restrict State.name to ID\n}\nactivate mod_again when TextualStates\n"


@pytest.mark.parametrize(
    "decl",
    ["  restrict State.name to ID\n",  # duplicate equivalent refinements in two modules
     "  lexical State.name is ID\n  restrict State.name to ID\n"],  # refinement of an existing constraint
)  # fmt: skip
def test_equivalent_declarations_yield_one_constraint(tmp_path: Path, decl: str) -> None:
    rows = evaluate(variant(tmp_path, "dup", decl, DUPLICATE))["rows"]
    for key, row in rows.items():
        assert not row["error"], key
        identifier = "IdentifierNames" in key or "TextualStates" in key  # either declaring module active
        assert row["lex"] == ([("State.name", "ID")] if identifier else []), key  # one constraint, never two


def test_restrict_node_and_assignment_were_removed(tmp_path: Path) -> None:
    """Step 3: `restrict node` and `restrict assignment` are rejected with an explanation. Graphical inputs
    need no own refinement: the attribute's restriction narrows the inputs that set it (Lean
    `applyToolRefinements`)."""
    for stmt in ("restrict node state_node.name to ID", "restrict assignment State.name to ID"):
        bad = tmp_path / stmt.split()[1]
        shutil.copytree(SOURCE, bad)
        hlpl = bad / "family.hlpl"
        hlpl.write_text(hlpl.read_text(encoding="utf-8").replace(
            "  restrict State.name to ID\n", f"  restrict State.name to ID\n  {stmt}\n"), encoding="utf-8")
        with pytest.raises(ValueError, match=f"`{stmt.split()[0]} {stmt.split()[1]}` was removed"):
            load_hlpl_family(hlpl)
    reg, fam, _ = load_hlpl_family(SOURCE / "family.hlpl")
    cfg = {f.name: True for f in fam.featureModel.features} | {"UnrestrictedNames": False, "QuotedReferences": False}
    dlang, _ = derive_product_direct(reg, fam, make_feature_configuration(reg, fam.featureModel, cfg))
    tools = {t.eClass.name: t for t in dlang.graphicalFragments[0].tools if "state_node" in t.id}
    create_input = next(i.inputBinding for i in tools["CreateNode"].initializations if i.feature.name == "name")
    assert create_input.domain.name == tools["EditAttribute"].inputBinding.domain.name == "ID"
    assert [(c.attribute.name, c.domain.name) for c in dlang.semanticConstraints
            if c.eClass.name == "LexicalDomainConstraint"] == [("name", "ID")]