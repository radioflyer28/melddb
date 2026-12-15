"""Live drift checks in a fresh PostgreSQL namespace per case."""
import json
import os
import uuid

import pytest

import melddb
from melddb import Migration
from melddb import schema as s
from melddb.errors import OwnershipError, RollbackError, TransactionError, ValidationError

pytestmark = pytest.mark.skipif(not os.getenv("MELDDB_TEST_POSTGRES"), reason="PostgreSQL proof")


@pytest.fixture
def connect():
    import psycopg
    from psycopg.conninfo import make_conninfo

    dsn = os.environ["MELDDB_TEST_POSTGRES"]
    namespace = "inspect_" + uuid.uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(f'CREATE SCHEMA "{namespace}"')
        try:
            url = make_conninfo(dsn, options=f"-c search_path={namespace}")
            yield lambda **options: melddb.connect(url, **options)
        finally:
            admin.execute(f'DROP SCHEMA "{namespace}" CASCADE')


@pytest.fixture
def mixed(connect):
    with connect() as db:
        db.sql("CREATE TABLE app_log(value text)")
        db.sql("INSERT INTO app_log VALUES ('original')")
        db.migrate(Migration("001", (
            s.collection("docs"),
            s.table("rows", {"z": "integer", "a": "text", "flag": "boolean",
                             "payload": "bytes", 'Cost "USD"': "float"}),
            s.relationship("links", "docs", "rows", on_delete="cascade"),
            s.relationship("peers", "docs", "docs", properties=False),
        )))
        names = {o["name"]: o["physical"] for o in db.inspect()["objects"]}
        db.sql(f'CREATE INDEX app_lookup ON "{names["rows"]}" (z)')
        assert db.check() == {"ok": True, "errors": []}
        yield db, names


def test_external_only(connect):
    with connect() as db:
        db.sql("CREATE TABLE external_only(id integer)")
        assert db.check() == {"ok": True, "errors": []}
        assert db._backend.tables() == ["external_only"]


def test_missing_incoming_index(mixed, connect):
    db, names = mixed
    name = names["links"] + "_incoming"
    db.sql(f'DROP INDEX "{name}"')
    before = db.inspect()
    with connect(readonly=True) as ro:
        report = ro.check()
        assert report == ro.check()
        assert report == {"ok": False, "errors": [
            {"code": "missing_structure", "name": names["links"], "type": "index",
             "component": name}
        ]}
        assert ro.inspect() == before
        assert ro.sql("SELECT * FROM app_log", write=False) == [{"value": "original"}]


def assert_error(db, code, **fields):
    report = db.check()
    assert not report["ok"]
    expected = {"code": code, **fields}
    assert any(expected.items() <= item.items() for item in report["errors"]), report


@pytest.mark.parametrize("spec,code", [
    ("{", "invalid_metadata"),
    ("[]", "invalid_metadata"),
    (json.dumps({**s.collection("docs"), "constraints": "invalid"}), "invalid_metadata"),
    (json.dumps({**s.collection("docs"), "constraints": [s.require("docs", "title")]}),
     "unsupported_check"),
])
def test_bad_declaration(mixed, spec, code):
    db, _ = mixed
    db.sql("UPDATE _melddb_objects SET spec=%s WHERE name='docs'", (spec,))
    assert_error(db, code)


def test_checksum_drift(mixed):
    db, _ = mixed
    db.sql("UPDATE _melddb_migrations SET checksum='bad'")
    assert_error(db, "migration_checksum", id="001")


def test_check_poisoning(mixed):
    db, _ = mixed
    with pytest.raises(TransactionError, match="requires rollback"):
        with db.transaction() as tx:
            tx.sql("DELETE FROM app_log")
            with pytest.raises(OwnershipError):
                db.check()
    assert db.sql("SELECT * FROM app_log") == [{"value": "original"}]


@pytest.mark.parametrize("rollback_fails", [False, True])
def test_catalog_failure(mixed, monkeypatch, rollback_fails):
    db, _ = mixed
    be = db._backend
    original = be.execute
    attempts = []

    def deny(sql, *args, **kwargs):
        if "pg_catalog.pg_attribute" in sql:
            attempts.append("read")
            raise ValidationError("catalog permission denied")
        if sql == "ROLLBACK":
            attempts.append("rollback")
            if rollback_fails:
                raise RuntimeError("lost connection")
        return original(sql, *args, **kwargs)

    monkeypatch.setattr(be, "execute", deny)
    if rollback_fails:
        with pytest.raises(RollbackError) as error:
            db.check()
        assert isinstance(error.value.initiating_error, ValidationError)
        with pytest.raises(TransactionError, match="uncertain"):
            db.check()
    else:
        with pytest.raises(ValidationError, match="permission denied"):
            db.check()
        assert db.sql("SELECT 1 AS n") == [{"n": 1}]
    assert attempts == ["read", "rollback"]


def test_wrong_mapping(mixed):
    db, _ = mixed
    db.sql("UPDATE _melddb_objects SET physical='app_log' WHERE name='docs'")
    assert_error(db, "physical_mapping", name="docs")
    assert db.sql("SELECT * FROM app_log") == [{"value": "original"}]


def test_shadow_in_other_schema(mixed):
    db, names = mixed
    other = "shadow_" + uuid.uuid4().hex
    name = names["links"]
    db.sql(f'CREATE SCHEMA "{other}"')
    try:
        db.sql(f'ALTER TABLE "{name}" SET SCHEMA "{other}"')
        assert_error(db, "missing_table", name=name)
        db.sql(f'CREATE VIEW "{name}" AS SELECT * FROM "{other}"."{name}"')
        assert_error(db, "changed_structure", name=name, type="table")
    finally:
        db.sql(f'DROP SCHEMA "{other}" CASCADE')


@pytest.mark.parametrize("action,component,code", [
    ("DROP COLUMN a", "a", "missing_structure"),
    ("ADD COLUMN surplus text", "surplus", "changed_structure"),
    ("ALTER COLUMN z TYPE integer", "z", "changed_structure"),
    ("ALTER COLUMN a TYPE varchar(4)", "a", "changed_structure"),
    ("ALTER COLUMN flag SET NOT NULL", "flag", "changed_structure"),
    ('DROP COLUMN "Cost ""USD"""', 'Cost "USD"', "missing_structure"),
])
def test_column_drift(mixed, action, component, code):
    db, names = mixed
    db.sql(f'ALTER TABLE "{names["rows"]}" {action}')
    assert_error(db, code, type="column", name=names["rows"], component=component)


def test_reordered_columns_and_dropped_attributes(mixed):
    db, names = mixed
    db.sql(f'ALTER TABLE "{names["rows"]}" DROP COLUMN a')
    db.sql(f'ALTER TABLE "{names["rows"]}" ADD COLUMN a text')
    assert db.check() == {"ok": True, "errors": []}


def test_quote_all_identifiers(mixed):
    db, _ = mixed
    db._backend.conn.execute("SET quote_all_identifiers=on")
    assert db.check() == {"ok": True, "errors": []}


def drop_constraint(db, table, kind, column):
    rows = db.sql("""
        SELECT c.conname FROM pg_catalog.pg_constraint c
        JOIN pg_catalog.pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=c.conkey[1]
        WHERE c.conrelid=%s::regclass AND c.contype=%s AND a.attname=%s
    """, (table, kind, column), write=False)
    name, = [r["conname"].replace('"', '""') for r in rows]
    db.sql(f'ALTER TABLE "{table}" DROP CONSTRAINT "{name}"')


@pytest.mark.parametrize("replacement", ["", "PRIMARY KEY(target_id,source_id)"])
def test_pair_key(mixed, replacement):
    db, names = mixed
    table = names["links"]
    drop_constraint(db, table, "p", "source_id")
    if replacement:
        db.sql(f'ALTER TABLE "{table}" ADD {replacement}')
    assert_error(db, "changed_structure" if replacement else "missing_structure",
                 name=table, type="constraint", component="primary_key")


@pytest.mark.parametrize("role,target,action", [
    ("source", None, ""),
    ("source", "rows", "CASCADE"),
    ("target", "rows", "RESTRICT"),
    ("target", "rows", "CASCADE NOT VALID"),
    ("target", "rows", "CASCADE DEFERRABLE"),
])
def test_endpoint_key(mixed, role, target, action):
    db, names = mixed
    table = names["links"]
    drop_constraint(db, table, "f", role + "_id")
    if target:
        db.sql(f'ALTER TABLE "{table}" ADD FOREIGN KEY({role}_id) '
               f'REFERENCES "{names[target]}"(id) ON DELETE {action}')
    assert_error(db, "changed_structure" if target else "missing_structure",
                 name=table, type="constraint", component=role + "_id_fk")


def test_not_enforced_key(mixed):
    db, names = mixed
    if db._backend.conn.info.server_version < 180000:
        pytest.skip("NOT ENFORCED requires PostgreSQL 18")
    table = names["links"]
    drop_constraint(db, table, "f", "source_id")
    db.sql(f'ALTER TABLE "{table}" ADD FOREIGN KEY(source_id) '
           f'REFERENCES "{names["docs"]}"(id) ON DELETE CASCADE NOT ENFORCED')
    assert_error(db, "changed_structure", type="constraint", component="source_id_fk")


@pytest.mark.parametrize("obj,column,replacement", [
    ("docs", "version", ""),
    ("docs", "version", "CHECK(version>=0)"),
    ("docs", "version", "CHECK(version>0) NOT VALID"),
    ("docs", "body", "CHECK(jsonb_typeof(body)='array')"),
    ("links", "properties", ""),
    ("peers", "properties", "CHECK(jsonb_typeof(properties)='object')"),
    ("rows", 'Cost "USD"', 'CHECK("Cost ""USD""" IS NULL OR "Cost ""USD""" > 0)'),
])
def test_generated_predicate(mixed, obj, column, replacement):
    db, names = mixed
    table = names[obj]
    drop_constraint(db, table, "c", column)
    if replacement:
        db.sql(f'ALTER TABLE "{table}" ADD {replacement}')
    assert_error(db, "changed_structure" if replacement else "missing_structure",
                 name=table, type="check", component=column)


@pytest.mark.parametrize("definition", [
    'ON app_log(value)',
    'ON "{table}"(source_id,target_id)',
    'ON "{table}"(target_id,source_id) WHERE target_id IS NOT NULL',
    'ON "{table}"(target_id DESC,source_id)',
    'ON "{table}"(target_id text_pattern_ops,source_id)',
    'ON "{table}"(lower(target_id),source_id)',
    'ON "{table}" USING hash(target_id)',
])
def test_wrong_incoming_index(mixed, definition):
    db, names = mixed
    table = names["links"]
    index = table + "_incoming"
    db.sql(f'DROP INDEX "{index}"')
    db.sql(f'CREATE INDEX "{index}" ' + definition.format(table=table))
    assert_error(db, "changed_structure", name=table, type="index", component=index)


def test_invalid_index_after_interrupted_build(mixed, monkeypatch):
    from melddb import postgres_inspection

    db, names = mixed
    original = postgres_inspection._incoming_indexes
    index = names["links"] + "_incoming"

    def invalid(be, identifiers):
        facts = original(be, identifiers)
        facts[index]["usable"] = False
        return facts

    monkeypatch.setattr(postgres_inspection, "_incoming_indexes", invalid)
    assert_error(db, "changed_structure", type="index", component=index)
