# Install MeldDB with uv

[Documentation](../README.md) / [User Guide](README.md) / Installation

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and use
Python 3.12 or newer. The core has no third-party runtime dependencies.
These instructions use a source checkout or a supplied beta artifact; they do
not assume an index release.

## Work in the MeldDB checkout

From the repository root:

```console
uv sync --frozen
uv run --frozen python -c "import melddb, sqlite3; print(melddb.__file__); print(sqlite3.sqlite_version)"
uv run --frozen python examples/workflows.py .demo-first-run
```

uv creates and manages the project environment; shell activation is unnecessary.
Use a fresh output directory for each example run. The committed lockfile controls
dependency resolution. For tests and builds, use the
[Contributor Guide](../contributor-guide/README.md).

## Add MeldDB to an application

From an existing uv application project, add a local checkout. This example
assumes the application and the MeldDB checkout are sibling directories:

```console
uv add ../melddb
uv run python -c "import melddb; print(melddb.__file__)"
```

Alternatively, add a supplied wheel. Adjust the path to the actual artifact:

```console
uv add ../melddb/dist/melddb-0.1.0rc1-py3-none-any.whl
uv run python -c "import melddb; print(melddb.__file__)"
```

These commands record the dependency in the application's project and lockfile.
A wheel path requires an existing artifact; it does not build or download one.
Record its provenance and use documentation matching its revision.
See [uv dependency sources](https://docs.astral.sh/uv/concepts/projects/dependencies/)
for other project layouts.

## Optional PostgreSQL dependency

In the MeldDB checkout:

```console
uv sync --frozen --extra postgres
uv run --frozen --extra postgres python -c "import melddb, psycopg"
```

Keep `--extra postgres` on subsequent checkout commands that need that extra.
In a separate application, request the extra on its dependency instead:

```console
uv add "../melddb[postgres]"
```

Supply the connection URL to `melddb.connect(url)` from application configuration.
PostgreSQL remains experimental; read the [backend matrix](../backend-matrix.md)
and [provider contracts](../postgresql-provider-contracts.md).

## SQLite runtime requirements

Python's version does not determine its SQLite capabilities. MeldDB requires
SQLite 3.38+ and checks the required JSON-path behavior when opening a database.
An otherwise compatible runtime also needs the WAL-reset fix to use writable WAL.
Unqualified WAL runtimes default new files to DELETE mode; explicit unsupported
WAL requests fail.

Read the [runtime policy](../sqlite-runtime.md) for accepted versions and
backports, and the [qualification record](../release-qualification.md) for tested
environments. Installation alone does not establish backend qualification.
