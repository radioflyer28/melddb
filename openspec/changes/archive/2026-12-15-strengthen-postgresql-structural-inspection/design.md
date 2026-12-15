# Design

## Context

`Database.check()` enters a read transaction, verifies format metadata and calls
`structural_errors()`. Both adapters already validate migration checksums.
PostgreSQL then tests relation names through `information_schema.tables`, which
can admit a view. SQLite rebuilds declarations in a separate in-memory database.
PostgreSQL implements creation migrations only. The review boundary is the DDL
that MeldDB creates for collections, scalar tables and relationships.

## Goals / Non-Goals

Detect missing or incompatible managed structures, including drift on empty
tables, without changing the report envelope or requiring DDL privileges.
Keep the core free of third-party dependencies and execute catalog queries only
on explicit checks. Leave the inspection listing and open-time checks unchanged.

Exclude native storage integrity, scanning existing rows, auditing trigger
function bodies, validating arbitrary application constraints, automatic repair,
and additional migration operations. Document these limits alongside the
backend matrix. The check assumes a stable schema while it runs.

## Decisions

### Verify declarations against catalog facts

Keep declaration validation, migration checksums and report assembly in shared
code. Factor PostgreSQL column and key expectations from the creation rules
where practical so new DDL cannot quietly escape the test matrix. Keep catalog
SQL and PostgreSQL-specific representations in the adapter. Compare plain
records in memory. Temporary DDL would require a writable transaction and
inappropriate privileges on a read-only handle.

Use the active schema and relation identifiers to scope catalog reads. Validate
each logical name and its derived physical name before following any mapping.
Resolve ordinary managed tables by schema and name, then join structural facts
by object identity. Bind values and use catalog-qualified built-ins. Do not
execute SQL from persisted metadata. Group reads by kind of catalog fact so
cost scales with declared structures and columns, independently of row counts.

### Compare a bounded set of generated structures

| Object | Required facts |
| --- | --- |
| Collection | Non-null text ID primary key, positive non-null bigint version and non-null JSONB object body |
| Scalar table | Non-null text ID primary key, exact nullable user columns using text, bigint, double precision, boolean or bytea, and generated finite-float checks |
| Relationship | Non-null text endpoints, ordered pair primary key, foreign keys to the correct endpoint IDs with declared restrict/cascade behavior, non-null JSONB object properties and the empty-object check when properties are disabled |
| Incoming index | Expected name and owning relation, valid ready non-unique B-tree with plain ordered keys on target then source, no predicate or expressions |

Compare column names, native types including relevant modifiers, nullability
and keys independently of column declaration order. Ignore dropped columns.
Match constraints by role, ordered attributes, target identity, validation,
enforcement where available, and action. Support self-referencing relationships.
Account for PostgreSQL 17/18 differences in how nullability and enforcement
are exposed. Do not depend on server-generated constraint names.

Use a small set of recognized server-rendered forms for generated checks,
tested on both versions with quoted identifiers. Preserve literals, identifier
case and operators. Avoid substring matches or broad SQL normalization.
Reject altered predicates conservatively. A supported check with a different
expression is drift. A valid evolution declaration whose semantics the
adapter cannot inspect yields `unsupported_check`. Document the fixed
exclusions separately so healthy supported declarations still pass.

### Preserve failure and ownership behavior

Retain `missing_table` and the existing checksum and metadata diagnostics.
Use `physical_mapping` for inconsistent mappings. Use `missing_structure`
or `changed_structure` for managed components, naming the owner, component
kind and affected column, constraint role or index. Order findings deterministically
and suppress dependent checks for missing tables. Return detached data without
including connection details or raw SQL.

Keep invalid declarations separate from database failures. Narrow the broad
metadata exception handling on the PostgreSQL path so a failed catalog query
propagates through rollback and quarantine handling. Retain existing
`MigrationError` behavior for incomplete or unsupported format metadata.
Do not add a secondary connection, change isolation or retry. Reject nested
database checks with the existing transaction poisoning behavior.

## Risks / Trade-offs

- Catalog rendering varies by server version. Exercise generated and altered
  checks on real PostgreSQL 17 and 18. Equivalent handwritten expressions may
  be conservatively reported as changed.
- Extra application indexes and same-named objects in other schemas can cause
  false positives. Limit comparisons to declared structures and verify external
  objects and data survive unchanged.
- A concurrent schema edit can make successive reads disagree. Document the
  stable-schema assumption and avoid claiming an atomic audit under concurrent DDL.
- A clean result cannot prove authenticity if both metadata and live structures
  were rewritten together. Document the trust boundary.

## Migration Plan

No storage migration or new dependencies are required. Explain the stronger
diagnostics before deployment. If the checker is reverted, older builds return
to their earlier limited coverage without any data conversion. The shared
metadata-provider contract remains unchanged because MeldStore uses explicit
application SQL and owns its validation. Revisit that decision if a consumer
begins relying on this check for its own catalog.
