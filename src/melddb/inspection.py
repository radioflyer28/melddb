"""Read-only verification of managed structures against their declarations."""
import hashlib
import json

from .backend import quote
from .errors import MeldDBError, MigrationError, ValidationError
from .values import encode


def _postgres_declarations(objects, errors):
    from .database import physical
    from .migrations import validate_operation

    declarations = {}
    for obj in objects:
        spec = obj["schema"]
        if not isinstance(spec, dict):
            raise ValueError("Invalid managed declaration")
        declaration = {k: v for k, v in spec.items() if k != "constraints"}
        validate_operation(declaration)
        name = obj["name"]
        if declaration["op"] not in ("collection", "table", "relationship"):
            raise ValueError("Expected a managed object declaration")
        if name != declaration["name"] or obj["physical"] != physical(name):
            errors.append({"code": "physical_mapping", "name": name})
            continue
        rules = spec.get("constraints", [])
        if not isinstance(rules, list):
            raise ValueError("Invalid managed constraints")
        for rule in rules:
            validate_operation(rule)
            if rule["name"] != name or rule["op"] not in ("require", "type", "index"):
                raise ValueError("Invalid managed constraint")
        if rules:
            errors.append({"code": "unsupported_check", "name": name, "type": "constraints"})
        declarations[name] = declaration
    for spec in declarations.values():
        if spec["op"] == "relationship":
            for endpoint in (spec["source"], spec["target"]):
                if endpoint not in declarations or declarations[endpoint]["op"] == "relationship":
                    raise ValueError("Invalid relationship endpoint")
    return declarations


def structural_errors(db):
    from .database import META, MIGRATIONS, VERSION, Database, physical
    from .migrations import add_constraint, create, validate_operation

    be = db._backend
    errors = []
    try:
        description = db._inspect()
    except (MeldDBError, ValueError, TypeError, KeyError) as exc:
        if be.pg and isinstance(exc, MeldDBError) and not isinstance(exc, MigrationError):
            raise
        return [{"code": "invalid_metadata", "message": str(exc)}]
    try:
        for revision in description["migrations"]:
            operations = json.loads(revision["operations"])
            if not isinstance(operations, list):
                raise ValueError("Migration operations must be a list")
            for operation in operations:
                validate_operation(operation)
                if be.pg and operation["op"] in ("require", "type", "index"):
                    errors.append({"code": "unsupported_check", "id": revision["id"],
                                   "type": operation["op"]})
            checksum = hashlib.sha256(encode(operations).encode()).hexdigest()
            if checksum != revision["checksum"]:
                errors.append({"code": "migration_checksum", "id": revision["id"]})
        if be.pg:
            declarations = _postgres_declarations(description["objects"], errors)
    except (ValidationError, ValueError, TypeError, KeyError) as exc:
        errors.append({"code": "invalid_metadata", "message": str(exc)})
        return errors
    if be.pg:
        from .postgres_inspection import check_structures

        return errors + check_structures(be, declarations)
    try:
        if not be.exists(META):
            return errors
        # Reuse supported DDL generation in an isolated, empty database. No user
        # rows are copied and no repair is applied to the inspected database.
        with Database(":memory:") as expected:
            with expected.transaction():
                expected._ensure_metadata()
                objects = sorted(description["objects"], key=lambda o: o["schema"]["op"] == "relationship")
                for obj in objects:
                    spec = obj["schema"]
                    if obj["name"] != spec["name"] or obj["physical"] != physical(obj["name"]):
                        errors.append({"code": "physical_mapping", "name": obj["name"]})
                    declaration = {k: v for k, v in spec.items() if k != "constraints"}
                    if spec["op"] == "table":
                        # Canonical metadata JSON sorts column keys. Preserve the
                        # actual order of known columns when regenerating DDL;
                        # definitions and missing/extra columns are still checked.
                        columns = spec["columns"]
                        order = [r["name"] for r in be.execute(
                            f"PRAGMA table_info({quote(physical(obj['name']))})")[0]]
                        declaration["columns"] = {k: columns[k] for k in [*order, *columns] if k in columns}
                    create(expected, declaration)
                for obj in objects:
                    for rule in obj["schema"].get("constraints", []):
                        if rule["name"] != obj["name"]:
                            raise ValueError("Constraint targets a different object")
                        add_constraint(expected, rule)
                        try:
                            add_constraint(db, rule, validate_only=True)
                        except ValidationError as exc:
                            errors.append({"code": "constraint_data", "name": obj["name"],
                                           "message": str(exc), "violations": exc.violations})
            wanted = expected._backend.execute("SELECT name,type,tbl_name,sql FROM sqlite_schema")[0]
        actual = {row["name"]: row for row in be.execute(
            "SELECT name,type,tbl_name,sql FROM sqlite_schema")[0]}
        expected_names = {row["name"] for row in wanted}
        managed = {physical(obj["name"]) for obj in objects} | {META, MIGRATIONS, VERSION}
        for row in wanted:
            found = actual.get(row["name"])
            if found is None:
                errors.append({"code": "missing_structure", "name": row["name"], "type": row["type"]})
            elif found != row:
                errors.append({"code": "changed_structure", "name": row["name"], "type": row["type"]})
        for row in actual.values():
            if row["type"] == "trigger" and row["tbl_name"] in managed and row["name"] not in expected_names:
                errors.append({"code": "unexpected_trigger", "name": row["name"]})
    except (MeldDBError, ValueError, TypeError, KeyError) as exc:
        errors.append({"code": "invalid_metadata", "message": str(exc)})
    return errors
