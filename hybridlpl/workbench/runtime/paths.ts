/**
 * Repository locations used by the workbench (the counterpart of the analyzer's models/paths.py).
 *
 *   hybridlpl/workbench/            this package (family_labels.json)
 *   hybridlpl/analyzer/             the analyzer: its Python environment, feature models, and
 *     generated-products/           exported editor bundles plus per-family manifests and constraints
 *   datasets/D6-constructed/        the constructed families (dataset D6)
 *   hybridlpl/analyzer/tests/families/  further families used by the tests
 *   results/                        the evaluation evidence
 */
import fs from "node:fs";
import path from "node:path";

const here = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"));

export const WORKBENCH = path.resolve(here, "..");
export const REPO = path.resolve(WORKBENCH, "..", "..");
export const ANALYZER = path.join(REPO, "hybridlpl", "analyzer");
export const GENERATED = path.join(ANALYZER, "generated-products");
export const FEATURE_MODELS = path.join(ANALYZER, "feature-models");
export const CONSTRUCTED = path.join(REPO, "datasets", "D6-constructed");
export const TEST_FAMILIES = path.join(ANALYZER, "tests", "families");
export const RESULTS = path.join(REPO, "results");
export const FAMILY_LABELS = path.join(WORKBENCH, "family_labels.json");

/** Folder that holds `<family>/family.hlpl`: the constructed families first, then the test families. */
export function familiesDirOf(family: string): string {
  return fs.existsSync(path.join(CONSTRUCTED, family)) ? CONSTRUCTED : TEST_FAMILIES;
}
