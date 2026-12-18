"""RQ2 in one command (``uv run rq2``): the reference semantics on the corpus products and the corpus tables,
then the semantic audit of the constructed families (reference outcomes and witnesses), the per-configuration
effectiveness tables, the mutations, and the focused examples, in this order.

Needs the corpus family records (``uv run corpus``). After a crash, fix the cause and run ``uv run rq2
--resume``: finished steps are skipped, and the reference step skips the families it already evaluated."""

from evaluation import (
    audit_semantic_fragment,
    cli,
    corpus_evaluation,
    corpus_reference,
    focused_examples_reference,
    rq2_effectiveness,
    rq2_mutations,
)


def main(argv: list[str] | None = None) -> None:
    parser = cli.parser(__doc__)
    cli.add_resume(parser)
    args = parser.parse_args(argv)
    steps = cli.Steps("rq2", args.resume)
    steps.run("corpus_reference", lambda: corpus_reference.main(["--resume"] if args.resume else []))
    steps.run("corpus_tables", lambda: corpus_evaluation.main(["--aggregate"]))
    steps.run("audit_semantic_fragment", lambda: audit_semantic_fragment.main([]))
    steps.run("rq2_effectiveness", lambda: rq2_effectiveness.main([]))
    steps.run("rq2_mutations", lambda: rq2_mutations.main([]))
    steps.run("focused_examples_reference", lambda: focused_examples_reference.main([]))


if __name__ == "__main__":
    main()
