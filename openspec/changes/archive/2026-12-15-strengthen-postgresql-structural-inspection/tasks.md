# Tasks

## 1. Establish the inspection boundary

- [x] 1.1 Add disposable PostgreSQL fixtures for mixed managed and application schemas. Reproduce a false clean result after dropping a managed incoming index and verify an application-only database gains no metadata.
- [x] 1.2 Separate malformed declarations from failed catalog operations. Test invalid metadata, checksum drift, unsupported evolution and denied reads, including rollback failure, quarantine and absence of retries.
- [x] 1.3 Exercise read-only handles and active transaction rejection. Confirm a caught ownership error prevents commit and repeated checks leave schema, rows and history unchanged. Document the report shape and error boundary in the inspection guide.

## 2. Compare managed relations and columns

- [x] 2.1 Read schema-scoped relation and column facts in the PostgreSQL adapter. Demonstrate correct handling of a missing table, a shadow in a second schema, a replacement view and an invalid physical mapping.
- [x] 2.2 Compare the supported declarations for every scalar type, collection and relationship. Test extra, missing, mistyped and wrongly nullable columns, quoted identifiers and reordered declarations against clean controls.
- [x] 2.3 Document the covered column types and finding fields. Check the guide's examples against actual reports and confirm unrelated application tables remain outside managed validation.

## 3. Compare managed keys, checks and indexes

- [x] 3.1 Check primary keys and endpoint foreign keys by role, target, order and delete action. Test self-links, both deletion policies, missing keys, reversed pairs and unvalidated constraints on empty tables.
- [x] 3.2 Verify generated version, object, empty-properties and finite-float predicates. Test altered and missing predicates and clean server renderings on PostgreSQL 17 and 18.
- [x] 3.3 Validate the incoming index definition and usability. Test missing, wrong-owner, partial, reversed and invalid index facts, plus an unrelated application index that must be tolerated.
- [x] 3.4 Update the inspection guide and backend matrix with exact coverage and exclusions. Verify diagnostic examples, links and the experimental status against the supported cases.

## 4. Qualify the integrated check

- [x] 4.1 Run `uv run --frozen --extra test pytest` and `uv run --frozen --extra test ruff check .`. Confirm the SQLite inspection, backup, transfer and transaction suites retain their existing behavior.
- [x] 4.2 Run `uv run --frozen --extra test --extra postgres pytest` with MELDDB_TEST_POSTGRES set separately to disposable PostgreSQL 17 and 18 databases. Record versions, skips, drift cases, cleanup and remaining limits in dated verification evidence.
- [x] 4.3 Validate the change with `openspec validate strengthen-postgresql-structural-inspection --strict` and review the shared metadata-provider contract against the final behavior. Confirm no application SQL or transaction guarantee changed before closing the provider work.
