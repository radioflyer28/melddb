# MeldDB contributor guidance

## Start with the relevant contract

- Inspect Git status before editing; preserve unrelated local changes and untracked files.
- Use [documentation](docs/README.md) for navigation and the
  [Contributor Guide](docs/contributor-guide/README.md) for development procedures.
- Before changing public behavior, read its [API contract](docs/api-reference/README.md)
  and relevant canonical OpenSpec spec. Use the [roadmap](docs/roadmap.md) for
  priorities; historical delivery plans are context, not the current task list.
- Before editing documentation, including the root README, read
  [documentation contributor rules](docs/AGENTS.md).

## Product invariants

Preserve the product rule: plain data in, plain data out; all database I/O is explicit.

- Return detached ordinary values. Do not introduce model base classes, tracked
  objects, identity maps, automatic flushing, or lazy loading.
- Keep the core installation free of third-party runtime dependencies.
- Treat SQLite as the supported backend and PostgreSQL as an experimental
  portability proof until its [capability matrix](docs/backend-matrix.md) is complete.
- Keep portable behavior in shared code and backend-specific SQL and transaction
  mechanics in adapters.
- Every capability must simplify a demonstrated application workflow without
  hiding persistence behavior.
- Preserve explicit transaction ownership, failure poisoning and uncertain-outcome
  quarantine. Reconnection and retry decisions belong to the application.
- Applications own external SQL tables, constraints and migrations. Physical
  managed mappings are diagnostic, not stable foreign-key targets. Physical
  SQLite backup and managed-only logical export have different coverage.

## Project map

| Location | Responsibility |
| --- | --- |
| `src/melddb/` | Public Python library; exports in `__init__.py`, handles/transactions in `database.py`, backend mechanics in `backend.py`. |
| `schema.py`, `migrations.py`, `query.py`, `relationships.py` within the package | Managed declarations, evolution, queries and relationship behavior. |
| `inspection.py`, `transfer.py`, `cli.py` within the package | Inspection/recovery, logical transfer and command-line entry points. |
| `tests/` | Regression, property, failure and backend conformance tests. |
| `examples/` | Runnable application workflows with fresh disposable outputs. |
| `validation/` | Release qualification and bounded performance/comparison tools. |
| `compat/` | Logical-format compatibility proof; not a production SDK. |
| `docs/` | User, API and contributor navigation; historical plans and evidence. |
| `openspec/specs/` | Canonical observable contracts. |
| `openspec/changes/` | Active proposals/tasks and completed change archives. |
| `.qualification/`, `dist/` | Ignored local run artifacts and build output; not source documentation. |

## Cross-repository changes

MeldDB owns provider behavior. MeldStore owns blob storage, its SQL layout,
provider adoption and exact-revision qualification. Keep blob handlers, object
storage and application domain models out of MeldDB core.

For a change to guarantees consumed across repositories, inspect the configured
`meld-platform` workset and the referenced `meld-platform-specs` store, then
coordinate the shared contract with provider and consumer changes. Unchanged
responsibilities alone do not prove the shared contract is unaffected; consider
observable API, transaction and failure behavior. Navigation-only documentation
changes need no new shared behavior spec.

Keep the shared store local-only unless the user changes that publishing decision.
Follow the relevant OpenSpec workflow for proposal, implementation, spec sync and
archive. Archiving preserves change history; it does not replace syncing approved
delta requirements into canonical specs.

## Tooling and completion

Use uv for environments, dependencies, commands and builds. Preserve the committed
lockfile unless dependency changes are part of the task.

```console
uv sync --frozen --extra test
uv run --extra test pytest
uv run --extra test ruff check .
```

Run the test and lint commands before claiming a change is complete. Use frozen
resolution when needed to retain the existing lockfile. For packaging changes,
also build with `uv build` and follow artifact-installation qualification in the
[Contributor Guide](docs/contributor-guide/README.md).

For PostgreSQL changes, follow [conformance setup](docs/backend-matrix.md#run-the-proof)
using an explicitly designated disposable database. Report skips and untested
backends; local SQLite tests do not establish PostgreSQL qualification.
Keep credentials, private data and local handoffs out of commits. Preserve
historical evidence and its provenance. Building artifacts is not publication.
