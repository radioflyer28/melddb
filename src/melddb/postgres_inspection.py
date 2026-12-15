"""Catalog reads for the creation-only PostgreSQL proof. Never execute stored DDL."""
from collections import defaultdict

from .backend import quote
from .database import META, MIGRATIONS, VERSION, physical
from .migrations import POSTGRES_TYPES


def _columns(spec):
    if spec["op"] == "collection":
        return {"id": ("text", True), "version": ("bigint", True), "body": ("jsonb", True)}
    if spec["op"] == "relationship":
        return {"source_id": ("text", True), "target_id": ("text", True),
                "properties": ("jsonb", True)}
    return {"id": ("text", True), **{
        key: (POSTGRES_TYPES[kind], False) for key, kind in spec["columns"].items()
    }}


def _relations(be, names):
    rows, _ = be.execute("""
        SELECT r.relname, r.relkind, r.oid, a.attname, a.attnum, a.attnotnull,
               pg_catalog.quote_ident(a.attname) AS quoted,
               CASE WHEN t.typnamespace = 'pg_catalog'::regnamespace
                    THEN pg_catalog.btrim(pg_catalog.format_type(a.atttypid, a.atttypmod), '"')
               END AS native_type
        FROM pg_catalog.pg_class r
        LEFT JOIN pg_catalog.pg_attribute a
          ON a.attrelid = r.oid AND a.attnum > 0 AND NOT a.attisdropped
        LEFT JOIN pg_catalog.pg_type t ON t.oid = a.atttypid
        WHERE r.relnamespace = pg_catalog.current_schema()::regnamespace
          AND r.relname = ANY(?::name[])
        ORDER BY r.oid, a.attnum
    """, (names,))
    relations = {}
    for row in rows:
        relation = relations.setdefault(row["relname"], {
            "oid": row["oid"], "kind": row["relkind"], "columns": {},
        })
        if row["attname"] is not None:
            relation["columns"][row["attname"]] = row
    return relations


def _finding(table, kind, component, present):
    return {"code": "changed_structure" if present else "missing_structure",
            "name": table, "type": kind, "component": component}


def _column_errors(table, spec, columns):
    expected = _columns(spec)
    for name in sorted(expected.keys() | columns.keys()):
        column = columns.get(name)
        if column is None or (column["native_type"], column["attnotnull"]) != expected.get(name):
            yield _finding(table, "column", name, column is not None)


def _constraints(be, oids):
    # PostgreSQL 18 introduced conenforced and separate NOT NULL entries.
    enforced = "c.conenforced" if be.conn.info.server_version >= 180000 else "true"
    rows, _ = be.execute(f"""
        SELECT c.conrelid, c.contype, c.conkey, c.confrelid, c.confkey,
               c.confdeltype, c.confupdtype, c.confmatchtype,
               c.convalidated AND {enforced} AND NOT c.condeferrable AS usable,
               pg_catalog.pg_get_expr(c.conbin, c.conrelid) AS predicate
        FROM pg_catalog.pg_constraint c
        WHERE c.conrelid = ANY(?::oid[]) AND c.contype IN ('p','f','c','n')
    """, (oids,))
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["conrelid"]].append(row)
    return grouped


def _key_errors(table, spec, relations, constraints):
    columns = relations[table]["columns"]
    link = spec["op"] == "relationship"
    key = ("source_id", "target_id") if link else ("id",)
    primary = [c for c in constraints if c["contype"] == "p"]
    if all(k in columns for k in key):
        numbers = [columns[k]["attnum"] for k in key]
        if not any(c["usable"] and c["conkey"] == numbers for c in primary):
            yield _finding(table, "constraint", "primary_key", bool(primary))

    if not link:
        return
    action = {"restrict": "r", "cascade": "c"}[spec["on_delete"]]
    for role in ("source", "target"):
        field = role + "_id"
        endpoint = relations.get(physical(spec[role]))
        if field not in columns or not endpoint or "id" not in endpoint["columns"]:
            continue  # The missing table or column has its own diagnostic.
        candidates = [c for c in constraints if c["contype"] == "f"
                      and c["conkey"] == [columns[field]["attnum"]]]
        if not any(c["usable"] and c["confrelid"] == endpoint["oid"]
                   and c["confkey"] == [endpoint["columns"]["id"]["attnum"]]
                   and c["confdeltype"] == action and c["confupdtype"] == "a"
                   and c["confmatchtype"] == "s" for c in candidates):
            yield _finding(table, "constraint", field + "_fk", bool(candidates))


def _predicates(spec, columns):
    # Match the complete expressions deparsed by PostgreSQL 17 and 18. Use the
    # server's own quoting for identifiers, including keywords and embedded quotes.
    if spec["op"] in ("collection", "relationship"):
        if spec["op"] == "collection":
            if "version" in columns:
                yield "version", f"({columns['version']['quoted']} > 0)"
            name = "body"
        else:
            name = "properties"
        if name in columns:
            col = columns[name]["quoted"]
            # For these simple built-in names, quoting follows quote_all_identifiers.
            ident = quote if col != name else str
            expr = f"({ident('jsonb_typeof')}({col}) = 'object'::{ident('text')})"
            if name == "properties" and not spec["properties"]:
                expr = f"({expr} AND ({col} = '{{}}'::{ident('jsonb')}))"
            yield name, expr
    else:
        for name, kind in sorted(spec["columns"].items()):
            if kind == "float" and name in columns:
                col = columns[name]["quoted"]
                yield name, (f"(({col} IS NULL) OR (({col} > '-Infinity'::double precision) "
                             f"AND ({col} < 'Infinity'::double precision)))")


def _check_errors(table, spec, columns, rules):
    by_column = defaultdict(list)
    for rule in rules:
        if rule["contype"] in ("c", "n") and len(rule["conkey"] or []) == 1:
            by_column[rule["conkey"][0]].append(rule)
    for name, expr in _predicates(spec, columns):
        if name not in columns:
            continue
        checks = [c for c in by_column[columns[name]["attnum"]] if c["contype"] == "c"]
        if not any(c["usable"] and c["predicate"] == expr for c in checks):
            yield _finding(table, "check", name, bool(checks))
    for name, column in sorted(columns.items()):
        if any(c["contype"] == "n" and not c["usable"] for c in by_column[column["attnum"]]):
            yield _finding(table, "constraint", name + "_not_null", True)


def _incoming_indexes(be, names):
    rows, _ = be.execute("""
        SELECT r.relname, i.indrelid, i.indkey::smallint[] AS keys,
               i.indisvalid AND i.indisready AND i.indislive AND NOT i.indisunique
               AND am.amname = 'btree' AND i.indpred IS NULL AND i.indexprs IS NULL
               AND i.indnatts = 2 AND i.indnkeyatts = 2
               AND i.indoption[0] = 0 AND i.indoption[1] = 0
               AND NOT EXISTS (
                   SELECT 1 FROM pg_catalog.generate_series(0, 1) AS k(pos)
                   LEFT JOIN pg_catalog.pg_opclass op ON op.oid = i.indclass[k.pos]
                   LEFT JOIN pg_catalog.pg_attribute a
                     ON a.attrelid = i.indrelid AND a.attnum = i.indkey[k.pos]
                   WHERE op.opcdefault IS NOT TRUE
                      OR i.indcollation[k.pos] IS DISTINCT FROM a.attcollation
               ) AS usable
        FROM pg_catalog.pg_class r
        JOIN pg_catalog.pg_index i ON i.indexrelid = r.oid
        JOIN pg_catalog.pg_am am ON am.oid = r.relam
        WHERE r.relnamespace = pg_catalog.current_schema()::regnamespace
          AND r.relname = ANY(?::name[])
    """, (names,))
    return {r["relname"]: r for r in rows}


def _index_errors(table, relation, indexes):
    name = table + "_incoming"
    index = indexes.get(name)
    columns = relation["columns"]
    if not index:
        yield _finding(table, "index", name, False)
    elif (not index["usable"] or index["indrelid"] != relation["oid"]
          or index["keys"] != [columns[k]["attnum"] for k in ("target_id", "source_id")
                               if k in columns]):
        yield _finding(table, "index", name, True)


def check_structures(be, declarations):
    tables = {physical(name): spec for name, spec in declarations.items()}
    if not tables:
        # information_schema hides tables when the role has no privileges.
        private = [META, MIGRATIONS, VERSION]
        if _relations(be, private) and not set(private).issubset(be.tables()):
            return [{"code": "invalid_metadata", "message": "Inaccessible managed metadata"}]
        return []
    relations = _relations(be, list(tables))
    oids = [r["oid"] for r in relations.values() if r["kind"] == "r"]
    constraints = _constraints(be, oids) if oids else {}
    incoming = [t + "_incoming" for t, spec in tables.items() if spec["op"] == "relationship"]
    indexes = _incoming_indexes(be, incoming) if incoming else {}
    errors = []
    for table, spec in tables.items():
        relation = relations.get(table)
        if relation is None:
            errors.append({"code": "missing_table", "name": table})
        elif relation["kind"] != "r":
            errors.append(_finding(table, "table", table, True))
        else:
            errors.extend(_column_errors(table, spec, relation["columns"]))
            rules = constraints[relation["oid"]]
            errors.extend(_key_errors(table, spec, relations, rules))
            errors.extend(_check_errors(table, spec, relation["columns"], rules))
            if spec["op"] == "relationship":
                errors.extend(_index_errors(table, relation, indexes))
    return errors
