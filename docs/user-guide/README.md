# User Guide

[Documentation](../README.md) / User Guide

For application authors: install MeldDB, choose a data model, then verify a
complete write/read/reopen workflow.

1. [Install with uv](installation.md) and check the loaded SQLite runtime.
2. Follow the [first document](../../README.md#first-document-store-query-update-reopen)
   and [mixed table/relationship](../../README.md#tables-and-relationships-in-one-transaction)
   walkthroughs.
3. Read the [transaction rules](../../README.md#transaction-and-connection-rules)
   before combining operations.
4. Use [queries and CRUD](../queries-and-crud.md), [relationships](../relationships.md)
   and [schema migrations](../migrations.md) for managed data.
5. For an existing SQL schema, use [application-owned SQL](../application-owned-sql.md).
   The application owns its DDL, migrations and relationships.
6. Establish [backup and recovery](../inspection-and-recovery.md) before adoption.
   [Logical transfer](../logical-format.md) covers managed data only.
7. Review [SQLite configuration](../sqlite-runtime.md), the
   [backend matrix](../backend-matrix.md) and [beta feedback guide](../beta-testing.md).

## Runnable examples

From a checkout, use fresh output directories:

```console
uv run --frozen python examples/workflows.py .demo-first-run
uv run --frozen python examples/query_crud.py .demo-query-run
```

The [workflow example](../../examples/workflows.py) covers settings, table rows,
relationships, transactions and recovery. Further examples cover
[relationships](../../examples/dependencies.py),
[schema evolution](../../examples/schema_evolution.py),
[recovery](../../examples/recovery.py) and
[logical transfer](../../examples/logical_transfer.py).

Use the [API Reference](../api-reference/README.md) for semantics and limits.
Dated qualification results live in [Verification Evidence](../evidence/README.md).
