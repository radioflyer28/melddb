# Contributor Guide

[Documentation](../README.md) / Contributor Guide

For contributors changing MeldDB or its documentation. Read the
[contributor rules](../../AGENTS.md) first: plain values, explicit I/O, no tracked
objects or implicit persistence, and no third-party runtime dependencies in core.

## Set up and validate

From the checkout with uv and Python 3.12+:

```console
uv sync --frozen --extra test
uv run --extra test pytest
uv run --extra test ruff check .
uv build
```

Run the test and lint commands before declaring a change complete. Report
optional/backend skips; SQLite-only results do not qualify PostgreSQL.
Before release, check that the source archive includes the lockfile, the
documentation and its linked OpenSpec pages. Compare downloads against the
[publication record](../evidence/release-0.1.0rc1-2026-12-17.md) only for the
original release. Local rebuilds can differ. Building artifacts does not publish them.

For a disposable PostgreSQL test database, follow
[conformance setup](../backend-matrix.md#run-the-proof). Use the
[release qualification procedure](../release-qualification.md#reproduction)
when changing packaging or qualifying artifacts. Large performance runs are
separate from ordinary regression tests.

## Design and cross-repository work

- Keep portable behavior in shared code and backend SQL/mechanics in adapters.
- Use the [API Reference](../api-reference/README.md) and
  [canonical OpenSpec contracts](../../openspec/specs/) when reviewing behavior.
- Consult the [roadmap](../roadmap.md) for priorities and the
  [historical delivery plan](../implementation-plan.md) for design context.
- MeldStore owns blob storage and its application SQL layout. Provider changes
  belong here; consumer adoption and exact dependency qualification belong there.
  Use the configured meld-platform workset/shared store for cross-repository
  contract changes. Documentation navigation alone changes no shared contract.
- Keep proposals and tasks separate from the canonical specs. Completed changes
  are preserved in the [OpenSpec archive](../../openspec/changes/archive/).

## Maintain documentation

Follow the [scoped documentation rules](../AGENTS.md) for page placement,
navigation, examples, evidence preservation and completion checks. They also
apply when updating the root README. The [documentation index](../README.md)
is the reader's entry point; existing topic URLs remain stable.
