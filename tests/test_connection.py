"""Connection setup must preserve stable errors and release acquired resources."""
import os
import sqlite3
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import melddb
from melddb.errors import ConnectionError, UnsupportedError


class DriverError(Exception):
    pass


@pytest.mark.skipif(not os.getenv("MELDDB_TEST_POSTGRES"), reason="PostgreSQL not configured")
def test_postgres_json_decoding_across_connections(caplog):
    caplog.set_level("WARNING", logger="psycopg")
    for _ in range(2):
        with melddb.connect(os.environ["MELDDB_TEST_POSTGRES"], readonly=True) as db:
            row = db.sql(
                "SELECT '[9007199254740991]'::json AS exact, '[1e20]'::jsonb AS expanded",
                write=False,
            )[0]
            assert row == {"exact": [2**53 - 1], "expanded": [1e20]}
            assert type(row["exact"][0]) is int
            assert type(row["expanded"][0]) is float
            with pytest.raises(melddb.errors.ValidationError, match="finite floating-point"):
                db.sql("SELECT '1e400'::jsonb", write=False)
    assert not any("closure" in record.message for record in caplog.records
                   if record.name == "psycopg")


def test_sqlite_capability_failure_closes_connection(monkeypatch):
    connection = Mock()
    connection.execute.return_value.fetchone.return_value = (None,)
    monkeypatch.setattr(sqlite3, "connect", Mock(return_value=connection))
    with pytest.raises(UnsupportedError, match="escaped JSON-key"):
        melddb.open(":memory:")
    connection.close.assert_called_once()
    assert all(not call.args[0].startswith("PRAGMA") for call in connection.execute.call_args_list)


@pytest.mark.parametrize("stage", ["connect", "configure"])
def test_postgres_setup_failure(monkeypatch, stage):
    error = DriverError("server unavailable")
    connection = Mock()
    connect = Mock(return_value=connection)
    if stage == "connect":
        connect.side_effect = error
    else:
        connection.execute.side_effect = error
    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(
        Error=DriverError, connect=connect,
    ))
    with pytest.raises(ConnectionError) as caught:
        melddb.connect("postgresql://unused")
    assert caught.value.__cause__ is error
    if stage == "configure":
        connection.close.assert_called_once()
    else:
        connection.close.assert_not_called()
