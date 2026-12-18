"""Filesystem locations of the analyzer, the datasets, the workbench, the proofs, and the evidence.

Module resolution is handled by the editable installation (``uv sync``); this module only locates
resources.
"""

from pathlib import Path

ANALYZER = Path(__file__).resolve().parents[1]  # hybridlpl/analyzer
REPO = ANALYZER.parents[1]
WORKBENCH = REPO / "hybridlpl" / "workbench"
GENERATED = ANALYZER / "generated-products"  # product bundles and family manifests read by the workbench
DATASETS = REPO / "datasets"
CONSTRUCTED = DATASETS / "D6-constructed"  # dataset D6, including the running example sm_example
TEST_FAMILIES = ANALYZER / "tests" / "families"  # families used only by the tests and browser runs
PROOFS = REPO / "proofs" / "lean"  # Lean development (reference semantics)
RESULTS = REPO / "results"  # evidence of the paper
SOURCE_DIRS = {  # published source -> dataset folder (Table 1 of the paper)
    "capone-cs": "D1-capone-cs",
    "capone-pl": "D2-capone-pl",
    "merlin-examples": "D3-merlin-examples",
    "merlin-tse": "D4-merlin-tse",
    "merlin-a": "D5-merlin-a",
}


def family_dir(name: str) -> Path:
    """Directory of a constructed family (dataset D6) or, failing that, of a test family."""
    d = CONSTRUCTED / name
    return d if d.is_dir() else TEST_FAMILIES / name


def local_families() -> list[Path]:
    """Every constructed family and test family directory (those with a ``family.hlpl``)."""
    return sorted(p.parent for root in (CONSTRUCTED, TEST_FAMILIES) for p in root.glob("*/family.hlpl"))


def published_dir(source: str, label: str) -> Path:
    """Directory of a published family (datasets D1 to D5); its layers are ``port/``, ``family/``, ``adapted/``."""
    return DATASETS / SOURCE_DIRS[source] / label


def upstream_dir(source: str) -> Path:
    """Verbatim copies of the original artifacts of a published source."""
    return DATASETS / SOURCE_DIRS[source] / "upstream"
