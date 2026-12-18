# Workbench

The configurator and the generated synchronized graphical and textual editors, in TypeScript on Bun,
Langium, Monaco, and Sprotty. The server calls the analyzer's Python environment, so run `uv sync` in
`../analyzer` first.

```sh
bun install
bun run start       # http://127.0.0.1:4400
```

| Script | Purpose |
| --- | --- |
| `bun run typecheck` | TypeScript check |
| `bun run test` | unit tests |
| `bun run browser` | generated editors in the browser |
| `bun run figure10` | the paper's screenshots of the workbench (needs `bunx playwright install chromium`) |
| `bun run offline` | single-file HTML of the running example's editor, in `offline/` |
