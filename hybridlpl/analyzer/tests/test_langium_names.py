"""Langium reserved names: the grammar generator, the workbench runtime, and Langium agree.

A class whose name Langium reserves for the JavaScript runtime (e.g. ``Symbol`` in the Automata families)
gets a suffixed rule and type name in the generated grammar, and the runtime maps it back to the class.
"""

from __future__ import annotations

import re

import pytest

from generators.ecore_product_generator import LANGIUM_RESERVED, LANGIUM_RESERVED_SUFFIX, _ln
from models.paths import WORKBENCH

LANGIUM_VALIDATOR = WORKBENCH / "node_modules" / "langium" / "lib" / "grammar" / "validation" / "validator.js"


def _quoted_words(text: str) -> set[str]:
    return set(re.findall(r"""['"]([A-Za-z_][A-Za-z0-9_]*)['"]""", text))


def test_runtime_list_equals_generator_list() -> None:
    source = (WORKBENCH / "runtime" / "langium_names.ts").read_text(encoding="utf-8")
    block = source[source.index("new Set(") : source.index(').split(" ")')]
    words = set(" ".join(re.findall(r'"([^"]*)"', block)).split())
    assert words == set(LANGIUM_RESERVED)
    assert f'LANGIUM_RESERVED_SUFFIX = "{LANGIUM_RESERVED_SUFFIX}"' in source


@pytest.mark.skipif(not LANGIUM_VALIDATOR.exists(), reason="workbench dependencies not installed")
def test_generator_list_equals_langium_list() -> None:
    source = LANGIUM_VALIDATOR.read_text(encoding="utf-8")
    start = source.index("const reservedNames = new Set([")
    block = source[start : source.index("]);", start)]
    assert _quoted_words(block) == set(LANGIUM_RESERVED)


def test_reserved_names_get_the_suffix_and_others_do_not() -> None:
    assert _ln("Symbol") == "Symbol" + LANGIUM_RESERVED_SUFFIX
    assert _ln("State") == "State"
    assert all(_ln(n) not in LANGIUM_RESERVED for n in LANGIUM_RESERVED)
