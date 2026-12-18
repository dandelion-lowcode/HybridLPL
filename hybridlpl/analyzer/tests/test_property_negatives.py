"""Negative and boundary tests for the three compatibility properties.

Each case mutates one aspect of the state-machine family and states the expected outcome
independently of the analyzers, following the paper's definitions:

* INCOMPATIBLE only for a structural failure, a violated coverage or initialization obligation,
  a missing binding, or an addressability violation justified in the realizable fragment;
* UNDETERMINED when a sufficient addressability condition fails outside that fragment;
* COMPATIBLE otherwise.

The product-level and the symbolic analysis must both return the expected outcome.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from fixtures.property_cases import CASES, Case, _run


@pytest.mark.parametrize("case", CASES, ids=[c.id for c in CASES])
def test_property_negative(case: Case, tmp_path: Path) -> None:
    product, symbolic, report = _run(case, tmp_path)
    assert product == symbolic == case.expected, (product, symbolic, report)
    if case.message:
        key, needle = case.message
        assert any(needle in m for m in report[key]), (key, needle, report)
    if case.exact is not None:
        assert report["exact_fragment"] is case.exact, report
