# portability-and-recovery Specification

## Purpose
Defines inspection, integrity checking, backup, and logical transfer boundaries so recovery actions remain explicit and verifiable.

## Requirements

### Requirement: Inspection and structural checks
The system SHALL report managed and external database structures and SHALL expose a backend-appropriate structural check with explicit limitations. The check SHALL preserve the `ok` and `errors` report shape and SHALL perform no repairs.

#### Scenario: SQLite database is checked
- **WHEN** a caller runs the structural check on SQLite
- **THEN** the result includes integrity, foreign-key, managed-schema, and migration consistency findings

#### Scenario: PostgreSQL database is checked
- **WHEN** a caller checks the experimental PostgreSQL backend
- **THEN** the result covers the documented managed structure subset as well as metadata version and migration checksums
- **AND** a successful report does not establish native integrity, row validity or support for schema evolution

#### Scenario: No managed schema exists
- **WHEN** a PostgreSQL database contains only application tables and no MeldDB metadata
- **THEN** checking returns `{"ok": true, "errors": []}` without initializing metadata or validating the application schema

### Requirement: PostgreSQL managed relations and columns
The PostgreSQL check SHALL compare each managed collection, scalar table and relationship with its declaration in the active schema. It SHALL verify the physical mapping, ordinary table kind, exact column set, declared types and nullability. Any mismatch SHALL make `ok` false and identify the affected object.

#### Scenario: A table is missing or shadowed
- **WHEN** the expected table is absent in the active schema but a table of the same name exists elsewhere
- **THEN** the report retains the `missing_table` finding for the absent managed table

#### Scenario: A relation has the wrong kind or column definition
- **WHEN** a view replaces a managed table, a column is added or removed, or a type or nullability changes
- **THEN** the report identifies the missing or changed structure and names the column when applicable

#### Scenario: An inconsistent mapping points to an application object
- **WHEN** a registered physical name disagrees with the expected name for its logical declaration
- **THEN** the report includes `physical_mapping` without adopting the referenced object

### Requirement: PostgreSQL generated constraints and indexes
The check SHALL verify primary keys, generated positive-version, JSON object, empty-properties and finite-float checks, relationship endpoint foreign keys and delete actions, and the generated incoming relationship index. Missing, invalid or incompatible required structures SHALL produce `missing_structure` or `changed_structure` with the owning relation and affected component.

#### Scenario: A required constraint changes
- **WHEN** a key is missing or reordered, a generated check is weakened or unvalidated, or a foreign key targets another relation or has a different deletion action
- **THEN** the report fails and identifies the affected constraint role even when the table has no rows

#### Scenario: An incoming index is unusable
- **WHEN** the generated incoming index is missing, invalid, partial, or has its key columns reversed
- **THEN** the report fails even if another index has a similar name or serves some of the same queries

#### Scenario: Application objects coexist
- **WHEN** supported declarations are intact alongside external tables, their native objects and additional application lookup indexes
- **THEN** those additions alone do not cause drift findings or change the managed object set

### Requirement: PostgreSQL inspection boundaries
The check SHALL run under existing read transaction ownership and failure rules. A valid but unsupported managed declaration SHALL yield an explicit `unsupported_check` finding. Malformed metadata, inaccessible required evidence and failed catalog reads MUST NOT yield success. The check MUST NOT automatically retry, reconnect or mutate the inspected database.

#### Scenario: Caller owns an active transaction
- **WHEN** a caller attempts a database-level check during its explicit transaction
- **THEN** an ownership error marks the active transaction failed without starting a nested check
- **AND** catching that error cannot allow the failed transaction to commit

#### Scenario: The checker cannot establish coverage
- **WHEN** a valid declaration requires evolution outside the PostgreSQL proof
- **THEN** the report has `ok=false` and identifies the unsupported check

#### Scenario: Catalog access fails
- **WHEN** PostgreSQL rejects a required catalog read
- **THEN** the operation fails under the existing provider error and rollback rules without returning a partial success
- **AND** an uncertain finalization quarantines the handle

#### Scenario: A read-only check finds drift
- **WHEN** a read-only handle detects damage and the caller runs the check again without intervening changes
- **THEN** both reports identify the same damage and leave the schema, data and migration history unchanged

### Requirement: Fresh-destination SQLite backup
The system SHALL create physical SQLite backups through the database backup mechanism, SHALL include the complete committed database state including managed data, application-owned SQL tables, and native objects, and SHALL refuse to overwrite an existing destination.

#### Scenario: Active WAL database is backed up
- **WHEN** a caller backs up a live SQLite database to a fresh destination
- **THEN** the destination contains one consistent snapshot including committed WAL content, managed data, application-owned tables, and their native database objects

#### Scenario: Application relationships are restored
- **WHEN** a physical backup contains application-owned tables related by database-enforced foreign keys
- **THEN** the restored database preserves those tables, rows, constraints, and relationships as part of the same database snapshot

#### Scenario: Destination exists
- **WHEN** the requested backup destination already exists
- **THEN** the operation fails without replacing it

### Requirement: Versioned logical transfer
The system SHALL export only managed data in a checksummed, versioned logical format, SHALL report application-owned tables and excluded native objects as outside that artifact, and SHALL import managed data only into a compatible new or empty destination after validation without recreating application-owned schema or records.

#### Scenario: Logical artifact is corrupted
- **WHEN** an artifact checksum or declared structure does not match its contents
- **THEN** import fails before publishing partial managed data

#### Scenario: External SQL is present
- **WHEN** a database contains application-owned SQL tables or excluded native objects
- **THEN** logical export reports them as exclusions and does not represent the artifact as a complete database backup

#### Scenario: Managed logical artifact is imported
- **WHEN** a valid logical artifact from a mixed database is imported into a compatible new or empty destination
- **THEN** the managed data is restored and the application-owned schema and records remain absent for the application to provision or recover separately

### Requirement: Backend support is not overstated
The system MUST identify physical backup as SQLite-only and PostgreSQL as experimental until full migration, structural checking, and cutover acceptance are complete.

#### Scenario: PostgreSQL physical backup is requested
- **WHEN** a caller requests the SQLite physical-backup operation from PostgreSQL
- **THEN** the system returns an unsupported-operation error
