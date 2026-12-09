# API Reference

[Documentation](../README.md) / API Reference

This is a hand-maintained map of the public API to its detailed contracts.
The linked topic pages contain examples, return semantics and limitations;
this is not a generated signature catalog.

| API or contract | Reference |
| --- | --- |
| `melddb.open`, `melddb.connect`, connection ownership and transaction lifetime | [Connection and transaction rules](../../README.md#transaction-and-connection-rules), [backend matrix](../backend-matrix.md) |
| Collections, managed tables, `field`, predicates, ordering and pagination | [Queries and CRUD](../queries-and-crud.md) |
| `Ref`, relationship connect/disconnect, neighbors and traversal | [Relationships](../relationships.md) |
| `Migration`, schema declarations, indexes and evolution | [Migrations](../migrations.md) |
| `db.sql`, `tx.sql`, `tx.sql_many`, application-owned objects and shared transactions | [Application-owned SQL](../application-owned-sql.md) |
| `tx.validate_constraints` and dry-run boundaries | [Explicit constraint validation](../constraint-validation.md) |
| `sqlite_runtime`, `maintain_sqlite`, journal selection and read-only transactions | [SQLite runtime](../sqlite-runtime.md) |
| `inspect`, `check`, physical backup and CLI | [Inspection and recovery](../inspection-and-recovery.md) |
| Logical export/import, encoded values, exclusions and checksums | [Logical format](../logical-format.md) |
| PostgreSQL SQL controls, error mapping and disconnect outcomes | [Provider contracts](../postgresql-provider-contracts.md) |

A managed handle does not adopt an existing application table. Physical SQLite
backup includes application-owned SQL objects; logical export does not recreate
them. Neither mechanism includes a consumer's external blob payloads.

For task-oriented walkthroughs use the [User Guide](../user-guide/README.md).
For proof of a behavior on a particular backend use
[Verification Evidence](../evidence/README.md).
