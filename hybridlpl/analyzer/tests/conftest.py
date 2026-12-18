"""Shared pytest fixtures: example families and mutable copies of them.

Modules are imported from the editable installation (``uv sync``); no test manipulates ``sys.path``.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from models.paths import CONSTRUCTED, family_dir


@pytest.fixture(scope="session")
def examples(pytestconfig: pytest.Config) -> Path:
    """The constructed families (dataset D6); the test families are under ``tests/families``."""
    return CONSTRUCTED


@pytest.fixture
def copy_example(examples: Path, tmp_path: Path) -> Callable[..., Path]:
    """Copy an example family into the test's temporary directory and return the copy."""

    def copy(family: str = "statemachine") -> Path:
        return Path(shutil.copytree(family_dir(family), tmp_path / family))

    return copy
