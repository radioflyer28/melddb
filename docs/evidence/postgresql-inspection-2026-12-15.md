# PostgreSQL structural inspection verification, 2026-12-15

Tested the MeldDB change `strengthen-postgresql-structural-inspection` on
base `73af06834f61c6bf3a281f3555798660a6c1142e` with Windows, Python 3.13.15,
pytest 9.1.1 and Psycopg 3.3.5. PostgreSQL remains experimental. See the
[inspection guide](../inspection-and-recovery.md#experimental-postgresql-checks)
for report fields and the [backend matrix](../backend-matrix.md#run-the-proof)
for setup.

## Results

| Full suite | Passed | Skipped | Failed |
| --- | ---: | ---: | ---: |
| SQLite only | 379 | 69 | 0 |
| SQLite and PostgreSQL 17.11 | 658 | 27 | 0 |
| SQLite and PostgreSQL 18.6 | 659 | 26 | 0 |

Run the first two commands without `MELDDB_TEST_POSTGRES`. For the third,
set it separately for each disposable PostgreSQL server.

```console
uv run --frozen --extra test pytest -q --tb=short
uv run --frozen --extra test ruff check .
uv run --frozen --extra test --extra postgres pytest -q --tb=short -rs
```

Ruff passed. The SQLite-only run skipped PostgreSQL cases. The combined
runs each skipped 24 PostgreSQL-specific cases on SQLite and two SQLite
cases on PostgreSQL (managed evolution and SQLite trigger syntax).
PostgreSQL 17 also skipped the PostgreSQL 18 `NOT ENFORCED` case.

Each server ran in a separate Docker container bound to loopback. The
[inspection tests](../../tests/test_postgres_inspection.py) created and dropped
a schema per case. Both containers and their anonymous volumes were removed
after testing. No inspection containers remained.

## Checks exercised

Before the change, PostgreSQL 17 reported success after a managed incoming
index was dropped. Both servers now report `missing_structure` with the
owning table, `type="index"` and the generated index name. A second read-only
check returned the same report and preserved the inspection listing,
migration history and application row.

- Clean controls included all scalar types, quoted identifiers, self-links,
  both delete policies, reordered columns, application tables and an extra
  index. Checking an application-only schema created no metadata.
- Live changes exercised incorrect mappings, a table moved to another schema,
  a replacement view and incorrect column sets, types or nullability.
- Empty tables exposed missing or reversed primary keys, missing or retargeted
  foreign keys, wrong delete actions, deferred or unvalidated keys and altered
  version, object, empty-properties and finite-float checks. PostgreSQL 18
  also rejected an unenforced replacement in the inspection report.
- Index replacements tested ownership, key order, direction, partial coverage,
  operator class, expressions and access method.
- Metadata tests covered malformed declarations, unsupported rules and
  checksum mismatch. A caught ownership error still prevented commit.
- Fault injection simulated an unusable index after an interrupted build,
  a denied catalog read and rollback failure. These cases tested diagnostic
  handling, absence of retries and quarantine without interrupting an actual
  index build or disconnecting the server.

## Limits

The check assumes a stable schema. It compares the documented creation-time
structures and may flag equivalent handwritten checks. It does not scan rows,
audit trigger bodies, establish native storage integrity, validate application
DDL or enable schema evolution. This run qualifies the provider change only.
MeldStore retains its own schema checks and exact dependency revision.
