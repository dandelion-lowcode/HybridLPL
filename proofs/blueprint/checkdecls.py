"""Check that every Lean name of the blueprint exists.

Same check as leanblueprint's `lake exe checkdecls blueprint/lean_decls`
(`Environment.contains` on each listed name), which does not run on this
project's Lean toolchain. The plastex web build writes `lean_decls`; this script
imports the project's library roots, checks each name, and exits non-zero if any
is missing. Run from anywhere: `uv run --project blueprint python blueprint/checkdecls.py`.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

BLUEPRINT = Path(__file__).resolve().parent
PROJECT = BLUEPRINT.parent / "lean"
ROOTS = ("HybridPLCore",)  # [[lean_lib]] roots of lean/lakefile.toml


def main() -> int:
    decls_path = BLUEPRINT / "lean_decls"
    if not decls_path.exists():
        print(f"Could not find declaration list {decls_path}; build the web version first.")
        return 1
    names = [line.strip() for line in decls_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    imports = "\n".join(f"import {root}" for root in ("Lean", *ROOTS))
    name_list = ", ".join(f"`{name}" for name in names)
    source = f"""{imports}
open Lean Elab Command in
run_cmd do
  let env ← getEnv
  for n in [{name_list}] do
    unless env.contains n do
      logError m!"{{n}} is missing."
"""
    with tempfile.TemporaryDirectory() as tmp:
        check = Path(tmp) / "CheckDecls.lean"
        check.write_text(source, encoding="utf-8")
        result = subprocess.run(["lake", "env", "lean", str(check)], cwd=PROJECT,
                                capture_output=True, text=True, encoding="utf-8")
    output = (result.stdout + result.stderr).strip()
    if output:
        print(output)
    if result.returncode != 0:
        print(f"checkdecls: FAILED ({len(names)} names checked)")
        return 1
    print(f"checkdecls: all {len(names)} declarations exist")
    return 0


if __name__ == "__main__":
    sys.exit(main())
