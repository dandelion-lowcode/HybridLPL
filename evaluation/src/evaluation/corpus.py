"""The published-corpus evaluation in one command (``uv run corpus``): every family, the upstream source
findings, and the aggregated tables (RQ1, and the RQ2 counts; the reference semantics on the corpus products is
the first step of ``uv run rq2``).

After a crash, fix the cause and run ``uv run corpus --resume``: finished steps are skipped, and the family
step skips the families it already evaluated."""

from evaluation import cli, corpus_evaluation, upstream_findings


def main(argv: list[str] | None = None) -> None:
    parser = cli.parser(__doc__)
    parser.add_argument("--jobs", type=int, default=4, help="worker processes for the family evaluations")
    cli.add_resume(parser)
    args = parser.parse_args(argv)
    steps = cli.Steps("corpus", args.resume)
    families = ["--no-aggregate", "--jobs", str(args.jobs)] + (["--resume"] if args.resume else [])
    steps.run("families", lambda: corpus_evaluation.main(families))
    steps.run("upstream_findings", lambda: upstream_findings.main([]))
    steps.run("tables", lambda: corpus_evaluation.main(["--aggregate"]))


if __name__ == "__main__":
    main()
