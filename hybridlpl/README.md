# HybridLPL

The tool, in two parts.

| Folder | Content |
| --- | --- |
| [`analyzer/`](analyzer/) | specification format, composition, analyses, and editor generation (Python) |
| [`workbench/`](workbench/) | configurator and generated editors (TypeScript); it calls the analyzer |

Set up the analyzer first, then the workbench:

```sh
cd analyzer && uv sync
cd ../workbench && bun install && bun run start    # http://127.0.0.1:4400
```
