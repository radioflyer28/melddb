# Proposal

## Why

A PostgreSQL relationship can lose its incoming index or an endpoint foreign key and still pass `db.check()` because its table exists. Operators need a way to detect this drift before relying on a restored database or expanding managed migrations.

## What Changes

- Extend the existing explicit, read-only PostgreSQL check to compare managed declarations with the physical tables, columns, keys, generated checks and indexes in the active schema.
- Keep the existing report shape and missing-table finding. Report incompatible structures, inconsistent mappings and unsupported declarations without attempting repairs.
- Document the exact coverage for PostgreSQL 17 and 18 and test both clean and deliberately altered disposable databases.
- Keep PostgreSQL experimental. Leave SQLite checking, managed migrations, application-owned tables and public identity types unchanged.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `portability-and-recovery` — extend the experimental PostgreSQL structural check and define the limits of a successful result.

## Impact

MeldDB owns the checker, PostgreSQL catalog access, conformance tests and backend matrix. Previously undetected drift can now produce `ok=false`. There is no schema upgrade, new runtime dependency or automatic check on open.

MeldStore owns its catalog and application SQL. It does not use managed inspection to validate those objects. The shared metadata-provider guarantees for SQL, transaction outcomes and recovery remain unchanged. No MeldStore pin change or shared-store edit is needed.
