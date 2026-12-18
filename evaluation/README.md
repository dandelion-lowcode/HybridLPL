# Evaluation

The code of the research questions RQ1–RQ3. Each command writes its data to [`../results/`](../results/);
`--resume` continues an interrupted run.

```sh
uv sync
uv run corpus     # datasets D1–D6: every family
uv run rq1        # specification reuse
uv run rq2        # effectiveness, derived constraints, focused examples
uv run rq3        # scalability (about an hour; --quick for a smoke test)
uv run pytest     # evaluation code and consistency of the stored data
```
