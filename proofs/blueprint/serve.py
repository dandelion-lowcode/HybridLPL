"""Serve the web blueprint with its Lean API docs.

`/` serves `web/` (plasTeX output) and `/docs/` serves the doc-gen4 output of
`docbuild/` (`\\dochome{docs}` in src/web.tex). doc-gen4 pages need HTTP: they load
their declaration data with JavaScript. Run: `uv run --project blueprint python blueprint/serve.py [port]`.
"""
import functools
import http.server
import sys
from pathlib import Path

BLUEPRINT = Path(__file__).resolve().parent
WEB = BLUEPRINT / "web"
DOCS = BLUEPRINT / "docbuild" / ".lake" / "build" / "doc"


class Handler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        url_path = path.split("?", 1)[0].split("#", 1)[0]
        if url_path == "/docs" or url_path.startswith("/docs/"):
            rest = url_path[len("/docs"):] or "/"
            return str(DOCS) + super().translate_path(rest)[len(str(WEB)):]
        return super().translate_path(path)


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    for folder, what in ((WEB, "web version (plastex)"), (DOCS, "API docs (lake build HybridPLCore:docs in docbuild/)")):
        if not folder.is_dir():
            print(f"Missing {folder}: build the {what} first.")
    handler = functools.partial(Handler, directory=str(WEB))
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        print(f"Blueprint at http://127.0.0.1:{port}/  (API docs at /docs/)")
        server.serve_forever()


if __name__ == "__main__":
    main()
