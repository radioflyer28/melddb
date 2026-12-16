# Inspection and recovery

[Documentation](README.md) / [API Reference](api-reference/README.md)

`db.inspect()` returns logical-to-physical mappings, managed declarations,
recorded migrations and application-owned table names under `external_tables`.
`db.check()` checks the database
in one read transaction, returning `{"ok": bool, "errors": [...]}`. Neither
operation repairs the inspected database or rewrites application records.

## SQLite checks

SQLite checks cover the following areas.

- Native integrity and foreign-key checks.
- Migration operation validation and checksum verification.
- Recreating declared structures in a separate, empty in-memory database and
  comparing managed tables, indexes and triggers with `sqlite_schema`.
- Logical-to-physical mapping validation and unexpected triggers on managed tables.
- Validating existing data against declared required, primitive-type and
  uniqueness rules, including rules enforced by triggers.

Failures identify structures using `missing_structure`, `changed_structure`,
`physical_mapping` or `unexpected_trigger`. Metadata/checksum errors use
`invalid_metadata` and `migration_checksum`; data violations use `constraint_data`
with bounded violation details. Native integrity/FK failures also appear in
`errors`. Unsupported/incomplete format metadata may prevent opening the database
and raises `MigrationError` instead of returning a check report.

SQLite compares library-generated structures conservatively. Equivalent
handwritten DDL can be reported as changed. Column declaration order is preserved
when comparing tables, since canonical metadata does not retain it. Extra
application indexes are permitted. SQLite reports extra triggers on managed tables because they can alter
write behavior. External tables and their native logic are not audited against
an application schema. Managed physical mappings are diagnostic, not stable
foreign-key targets for application tables. The checker is not authentication against an attacker
who can rewrite both the database and its metadata.

## Experimental PostgreSQL checks

Call `db.check()` on an idle handle, including one opened with `readonly=True`.
It runs in a read transaction. Calling it inside an active transaction raises
`OwnershipError` and prevents that transaction from committing. A database
error during catalog access propagates through the normal rollback rules.
If finalization is uncertain, close the quarantined handle and investigate
the outcome before retrying. MeldDB performs no repairs or retries.

The result keeps the same `ok` and `errors` fields. A successful check returns
`{"ok": True, "errors": []}`, including when only application tables exist.
The check verifies format metadata, migration checksums and managed mappings.
In the active schema it requires ordinary tables with the declared columns,
types and nullability. Physical column order and previously dropped columns
do not matter. Scalar columns are nullable text, bigint, double precision,
boolean or bytea. Record IDs are non-null text. Collection versions are
non-null bigint, endpoints are non-null text, and document bodies and
relationship properties are non-null jsonb.

A missing table retains `missing_table`. An inconsistent mapping produces
`physical_mapping`. For component findings, `name` identifies the physical
owner and `type` and `component` identify the problem. For example, dropping a
declared column named `a` produces `missing_structure` with `type="column"` and
`component="a"`. A different type produces `changed_structure`. Valid evolution
rules outside the creation-only proof produce `unsupported_check` and
`ok=False`. Malformed declarations produce `invalid_metadata`. Incomplete or
unsupported format metadata can still raise `MigrationError`.

The PostgreSQL checker compares the following generated structures even when
the tables contain no rows.

| Structure | Required behavior |
| --- | --- |
| Primary keys | A single `id` on collections and scalar tables, or the ordered pair `(source_id, target_id)` on relationships |
| Foreign keys | Both endpoints reference the declared records' IDs, with the declared restrict or cascade delete action |
| Checks | Positive collection versions, JSON object bodies and properties, empty properties when disabled, and finite nullable floats |
| Incoming relationship index | Valid, ready, non-unique B-tree on `(target_id, source_id)` with default ordering and operator classes, no predicate, expressions or included columns |

Constraint findings use `type="constraint"` with components such as
`primary_key`, `source_id_fk` and `target_id_fk`. A failed generated predicate
uses `type="check"` and the affected column. A missing incoming index uses
`type="index"` and the generated index name. PostgreSQL 18 also exposes
constraint enforcement separately. An unvalidated or unenforced replacement
cannot satisfy a required constraint.

Run the check with a stable schema and access to the managed metadata.
The checker compares server-rendered expressions against the forms MeldDB
generates. Equivalent handwritten predicates can produce a finding. Additional
application lookup indexes are allowed. Application DDL, trigger function
bodies, data rows and native storage integrity remain outside this PostgreSQL
check. A clean report does not establish SQLite-equivalent integrity or
enable additional migration operations.
See the [dated PostgreSQL verification results](evidence/postgresql-inspection-2026-12-15.md)
for examples of drift tested on each server version.

## Read-oriented CLI

```console
uv run melddb inspect application.db
uv run melddb check application.db
uv run melddb backup application.db restored.db
uv run melddb export application.db managed.json
```

All commands open the source read-only. A misspelled path fails without creating
a database. `inspect` and `check` reject destination arguments. Output is JSON;
`check` exits 1 on a failed report. Expected library/filesystem failures print
a concise error to stderr; invalid arguments exit 2. SQLite may create normal
WAL coordination sidecars while opening a live WAL database read-only; no
application data or schema is changed.

## Physical backup and restoration

`db.backup(new_path)` uses SQLite's online backup API while the source may be
open in WAL mode. It captures the complete committed SQL database, including
application-owned tables, records, indexes, views, triggers, constraints, and
foreign-key or junction relationships.
It cannot run inside a library-owned application transaction. PostgreSQL physical
backup remains unsupported.

The resulting file is a complete database snapshot, but not necessarily a complete
application backup. Applications remain responsible for coordinating files,
object-store payloads, secrets, or other external state with database recovery.

The library writes a uniquely named temporary artifact beside the destination,
checks integrity/references, switches the detached copy to DELETE journal mode,
then reopens and checks its managed structures and constraints. Only a passing,
standalone artifact is fsynced and published using a no-overwrite hard link.
The source journal mode stays unchanged. The destination filesystem must support
hard links; filesystem errors are surfaced rather than using an unsafe overwrite.

To restore, choose a fresh path, create the backup there, open that destination,
and call `check()` before using it. The file is already the restored database;
there is no destructive restore-in-place command. See `examples/recovery.py`.
Keep the original until the restored application data has been checked. Subsequent
writes to the restored database are independent of the source.

A pre-existing destination, including one created during backup publication,
is never overwritten. Ordinary failure removes this attempt's temporary file.
Process interruption may leave `.partial-<random>` files; a completed destination
is either absent or fully published. After confirming that no backup attempt is
active, an operator may remove abandoned temporary files. The library does not
delete other attempts' artifacts automatically.

Tests cover process interruption during copying and immediately before/after
publication, live WAL backup, binary values/document versions/relationships,
external data, independent restored writes, invalid structure rejection and
destination races. These are process-crash tests, not a guarantee against every
power-loss or filesystem failure. Managed logical export/import is a different
artifact: it reports application-owned exclusions and does not recreate them.
See [logical format and portability](logical-format.md) and the
[application-owned SQL contract](application-owned-sql.md).
