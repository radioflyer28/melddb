# MeldDB

MeldDB is a Python library for storing JSON documents, relational rows, and
persistent relationships in one database. It is designed for desktop applications,
CLI tools, and small local services.

**Plain data in, plain data out; all database I/O is explicit.** Results are
ordinary dictionaries and scalars. There are no model base classes, tracked
objects, automatic flushing, or lazy loading.

> [MeldDB v0.1.0rc1](https://github.com/radioflyer28/melddb/releases/tag/v0.1.0rc1)
> is a GitHub prerelease for controlled testing. SQLite is the supported
> backend. PostgreSQL is experimental. Read the [beta guide](docs/beta-testing.md)
> and check the [published hashes](docs/evidence/release-0.1.0rc1-2026-12-17.md)
> before adopting it.

## Install the standalone prerelease

In a fresh uv project with Python 3.12 or newer, run

```console
uv add "melddb @ https://github.com/radioflyer28/melddb/releases/download/v0.1.0rc1/melddb-0.1.0rc1-py3-none-any.whl"
```

For an application using MeldStore v0.2.0rc1, keep the MeldDB Git dependency
that MeldStore installs. See [installation options](docs/user-guide/installation.md).

## Documentation

Start at the [documentation index](docs/README.md), or choose a section:

- [User Guide](docs/user-guide/README.md): installation and application workflows.
- [API Reference](docs/api-reference/README.md): operation semantics and backend contracts.
- [Contributor Guide](docs/contributor-guide/README.md): development, tests and releases.
- [Historical Plans](docs/history/README.md): original delivery plans and archived changes.
- [Verification Evidence](docs/evidence/README.md): dated results and qualification limits.

## Install locally

Use uv and Python 3.12 or newer. The core package has no third-party runtime
dependencies. From the repository root, install the locked checkout environment:

```console
uv sync --frozen
uv run --frozen python -c "import melddb, sqlite3; print(melddb.__file__); print(sqlite3.sqlite_version)"
```

uv manages the environment without shell activation. See
[installation with uv](docs/user-guide/installation.md) to add MeldDB to a
separate application, install the GitHub wheel, or enable PostgreSQL.
These workflows do not assume an index release.

SQLite 3.38+ is required, but the version alone is insufficient. MeldDB checks
required JSON-path behavior on open and raises `UnsupportedError` if the loaded
SQLite cannot provide it. Use a Python distribution with a compatible SQLite;
see [verified versions and limitations](docs/release-qualification.md). Writable
WAL additionally requires SQLite 3.51.3+ or a documented fixed backport; unqualified
runtimes default new files to DELETE mode.

## First document: store, query, update, reopen

Run this as a Python script. Collection handles do not create storage; the first
insert creates a collection transactionally. Settings need no schema declaration.

```python
import melddb
from melddb import field

with melddb.open("settings.db") as db:
    settings = db.collection("settings")
    saved = settings.insert({"theme": "dark", "display": {"scale": 2}})
    # saved is {"id": "...", "version": 1, "body": {...}}
    record_id = saved["id"]
    assert settings.get(record_id) == saved

    matches = settings.find(field("display", "scale").gte(2), limit=20)
    assert any(item["id"] == record_id for item in matches)

    # Results are detached. Persist the changed body explicitly.
    saved["body"]["theme"] = "light"
    updated = settings.replace(
        record_id, saved["body"], expected_version=saved["version"]
    )
    assert updated["version"] == 2

with melddb.open("settings.db") as db:
    settings = db.collection("settings")
    assert settings.get(record_id)["body"]["theme"] == "light"
    assert settings.delete(record_id, expected_version=updated["version"])
    assert settings.get(record_id) is None
```

`replace` replaces the entire body, including nested fields. It does not merge.
A stale `expected_version` raises `melddb.errors.ConflictError`. Generated IDs
are UUIDv7 strings; use `insert(body, id="your-text-id")` for an explicit ID.
UUIDv7 does not guarantee insertion or commit ordering.

Document predicates address fields inside `body`. Use `field("x").is_null()`
for explicit null and `.is_missing()` for an absent field; ordinary comparisons
exclude both. Combine predicates with parenthesized `&`, `|`, and `~` expressions.
`find` returns a list, defaults to 100 results, and supports bounded `limit`,
`offset`, and `order_by`; it does not implicitly retrieve every record.
See [query semantics and pagination](docs/queries-and-crud.md).

## Tables and relationships in one transaction

Tables and relationships require explicit migrations. This example uses a
separate database so its schema history is independent of the settings example.
Reapplying the same migration is safe; changing an applied migration is rejected.
Add a new ordered migration ID for later schema changes.

```python
import melddb
from melddb import Migration, field, schema

with melddb.open("project.db") as db:
    db.migrate(Migration("001", (
        schema.table("contacts", {"name": "text", "active": "boolean"}),
        schema.collection("notes"),
        schema.relationship("authored", "contacts", "notes"),
    )))

    with db.transaction() as tx:
        contacts = tx.table("contacts")
        notes = tx.collection("notes")
        ada = contacts.insert({"name": "Ada", "active": True})
        note = notes.insert({"title": "First note", "priority": 1})
        tx.relationship("authored").connect(contacts.ref(ada), notes.ref(note))

    contacts = db.table("contacts")
    contacts.update(ada["id"], {"name": "Ada L."})
    names = contacts.find(field("active").eq(True), columns=["name"])
    linked = db.relationship("authored").neighbors(contacts.ref(ada))
    assert linked[0]["record"] == note
    print(names)
```

Tables return flat row dictionaries with an immutable text `id`. Their `update`
changes only the supplied columns. Supported columns are `text`, `integer`
(signed 64-bit), `float` (finite), `boolean`, and `bytes`. JSON bodies require
finite numbers, integers within +/- (2**53-1), and valid Unicode without NUL.
Encode timestamps, decimals, and larger exact JSON numbers explicitly.

Relationships are directed, with declared endpoint types and unique endpoint
pairs. The default deletion policy restricts deleting linked records. Explicit
`on_delete="cascade"` removes incident links when an endpoint is deleted; it does
not delete neighboring records. Build references with the owning handle's `ref`.
See [relationships](docs/relationships.md) and [migrations](docs/migrations.md).

## Transaction and connection rules

- Each standalone write commits atomically. Use `with db.transaction() as tx`
  to commit related operations together; exceptions roll everything back.
- Use `with db.transaction(write=False) as tx` for an enforced read-only
  snapshot. Managed writes fail before SQL and raw SQL mutations are rejected by
  the backend; a failed operation still makes the transaction unusable.
- Inside that block, use only `tx` and handles obtained from it. Ordinary `db`
  operations are rejected while the transaction is active.
- A failed operation makes the transaction unusable, even if its exception is
  caught inside the block. Catch failures outside the transaction and start a
  new transaction if retrying is appropriate. MeldDB does not retry for you.
- Nested transactions are rejected. Transaction handles expire after exit.
- Each database handle is confined to its creating thread. Use separate handles
  for concurrent threads/processes; references cannot cross database handles.
- `readonly=True` rejects write transactions and managed writes. SQLite also opens
  the file read-only; PostgreSQL connections use native read-only transactions.
- If commit or rollback cannot establish a safe outcome, MeldDB quarantines the
  handle. Close it, reopen a new handle, inspect durable application state, and
  only then decide whether an idempotent operation should be retried. MeldDB never
  reconnects or retries automatically. `melddb.errors.CommitError` and
  `RollbackError` expose `phase`, `outcome`, `initiating_error`, and
  `backend_error` evidence for programmatic recovery decisions.
- New SQLite databases use WAL when the loaded runtime is qualified, otherwise
  DELETE. Existing files preserve their mode unless `journal_mode="wal"` or
  `journal_mode="delete"` is explicit. Every connection requests FULL synchronous
  writes and foreign keys. Configure waiting with `melddb.open(path, timeout=5)`.

## SQLite runtime and maintenance

Use `db.sqlite_runtime()` to inspect the loaded SQLite version, effective journal and
synchronous modes, foreign-key enforcement, and named runtime capabilities. Use
`db.maintain_sqlite()` for explicit bounded statistics optimization and WAL
checkpointing; full `ANALYZE` and stronger checkpoint modes are opt-in. Neither
operation exposes the driver connection or runs automatically.

See [SQLite runtime configuration and maintenance](docs/sqlite-runtime.md) for the
journal-selection API, WAL safety policy, structured results, and concurrency limits.

## SQL, inspection, and recovery

Use parameterized SQL for existing tables or operations outside the portable API:

```python
import melddb

with melddb.open("external.db") as db:
    db.sql("CREATE TABLE IF NOT EXISTS measurements (value INTEGER)")
    db.sql("INSERT INTO measurements VALUES (?)", (42,))
    rows = db.sql(
        "WITH m AS (SELECT MAX(value) AS n FROM measurements) SELECT n FROM m",
        write=False,
    )
    assert rows == [{"n": 42}]
    assert db.check()["ok"]
```

SQL uses the driver's dialect and parameter syntax (`?` for SQLite, `%s` for
PostgreSQL). Standalone `db.sql()` remains write-capable by default for compatibility;
pass `write=False` to use one enforced read transaction without reserving SQLite's
writer slot. `tx.sql()` inherits the enclosing transaction mode and takes no separate
write flag. For repeated writes, `tx.sql_many(statement, parameter_sets)` streams one
ordered parameter iterable through one backend bulk call and returns submitted and
affected-row counts. It requires an explicit write transaction and rejects statements
that produce rows. MeldDB does not classify arbitrary SQL as read-only: SQLite `query_only`
and PostgreSQL native read-only transactions enforce the declaration. SQL does not
automatically increment managed document versions.
`db.inspect()` exposes physical table mappings. External tables remain accessible
through SQL; obtaining a managed table handle does not adopt an external schema.
Applications own their external-table DDL, migrations, constraints, indexes, and
triggers. Managed physical mappings are diagnostic and are not stable foreign-key
targets. See the [application-owned SQL contract](docs/application-owned-sql.md).

For an existing database, the installed CLI can inspect or create recovery artifacts:

```console
uv run melddb inspect project.db
uv run melddb check project.db
uv run melddb backup project.db project-backup.db
uv run melddb export project.db project-export.json
```

Use fresh artifact destinations. A physical SQLite backup contains the complete
committed SQL database, including application-owned tables and native objects. It
does not include external files or object-store payloads. A logical export contains
only managed data and lists application-owned exclusions; importing it does not
recreate application schema or records. Restore a backup by opening its new file
and checking it. Import a logical export into a new or empty database with
`db.import_into("project-export.json")`, then verify `db.check()` and separately
provision or recover application-owned state. Use the backup API instead of copying
an active database.
See [recovery procedures](docs/inspection-and-recovery.md) and
[logical transfer](docs/logical-format.md).

## Experimental PostgreSQL

Install its optional dependency from the checkout with
`uv sync --frozen --extra postgres`; retain `--extra postgres` on checkout
`uv run` commands that need it. Use `melddb.connect(url)` with a PostgreSQL
connection URL supplied by your application configuration, or
`melddb.connect(url, readonly=True)` when every transaction must be read-only. The
same supported operations use this handle, but isolation and concurrency are
backend-dependent.

PostgreSQL currently proves a subset: full schema evolution, equivalent structural
checking, and general hosted cutover are not complete. Read the
[capability matrix](docs/backend-matrix.md) before choosing it. Physical backup is
SQLite-only. libSQL and a production TypeScript SDK are future work.

## Runnable examples and further reading

From the checkout after installation, use a **new output directory for each run**:

```console
uv run --frozen python examples/workflows.py .demo-first-run
uv run --frozen python examples/query_crud.py .demo-query-run
```

[workflows.py](examples/workflows.py) demonstrates settings, address-book rows,
package dependencies, activity retention, existing SQL, rollback, reopen, backup,
and logical restoration. [query_crud.py](examples/query_crud.py) expands queries,
updates, and conflicts. More examples cover [relationships](examples/dependencies.py),
[schema evolution](examples/schema_evolution.py), [recovery](examples/recovery.py),
and [logical transfer](examples/logical_transfer.py).

Continue through the [User Guide](docs/user-guide/README.md) for a learning
sequence or the [API Reference](docs/api-reference/README.md) for detailed
contracts. The [roadmap](docs/roadmap.md) is separate from
[historical plans](docs/history/README.md) and [test evidence](docs/evidence/README.md).

MeldStore consumes MeldDB's SQL and transaction contracts. Blob storage and
end-to-end consumer qualification belong in MeldStore; MeldDB stays independent.

## License

MeldDB is licensed under [Apache-2.0](LICENSE). Optional dependencies retain
their own licenses. The core remains free of third-party runtime dependencies.

## Development

See the [Contributor Guide](docs/contributor-guide/README.md) for setup,
cross-repository responsibilities and release validation.

```console
uv sync --frozen --extra test
uv run --extra test pytest
uv run --extra test ruff check .
```

PostgreSQL conformance setup is documented in the backend matrix. No package is
published automatically. Existing release artifacts have their own recorded
qualification hashes; documentation changes do not rebuild or requalify them.
