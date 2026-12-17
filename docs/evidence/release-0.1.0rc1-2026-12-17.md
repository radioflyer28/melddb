# MeldDB v0.1.0rc1 publication record

[Documentation](../README.md) / [Verification Evidence](README.md)

The [GitHub prerelease](https://github.com/radioflyer28/melddb/releases/tag/v0.1.0rc1)
was published on December 17, 2026 from
[`b4f24b2`](https://github.com/radioflyer28/melddb/commit/b4f24b2608128efd4e8da5161e4421900b280de0).
All 15 Python library modules match the
[MeldDB revision used by MeldStore v0.2.0rc1](https://github.com/radioflyer28/melddb/commit/4eebe57bcb0e3c64669c32917fd79eef608976ad).
See [installation options](../user-guide/installation.md) for standalone and combined use.

## Published artifacts

Both downloaded files matched the original build bytes. Compare the complete
filename and SHA-256 with this table. Earlier [S11 builds](../release-qualification.md)
used the same version number and have different hashes.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| [melddb-0.1.0rc1-py3-none-any.whl](https://github.com/radioflyer28/melddb/releases/download/v0.1.0rc1/melddb-0.1.0rc1-py3-none-any.whl) | 44,425 | `4f268d3a5ea29a138f08fd2167b98d8308e67053b518a1d8df4a5bb7b319220a` |
| [melddb-0.1.0rc1.tar.gz](https://github.com/radioflyer28/melddb/releases/download/v0.1.0rc1/melddb-0.1.0rc1.tar.gz) | 147,201 | `1ab6d1a6d3d11ebc3972ef2332770f61ecfecbaaf771bb17a32b016bdf185d66` |

## Verification scope

- All 12 [release CI jobs](https://github.com/radioflyer28/melddb/actions/runs/50106355639)
  passed, covering Windows, Linux and macOS with Python 3.12–3.14 and
  experimental PostgreSQL 17 and 18 checks.
- On Windows with Python 3.13.15 and SQLite 3.53.1, Ruff passed and the
  checkout ran 379 passing tests with 69 skips. Each installed distribution
  passed six examples and 363 tests with 85 skips.
- Separate uv projects exercised the published downloads, CLI help, SQLite
  insert and reopen, and optional PostgreSQL driver import. Local verification
  omitted the disposable PostgreSQL lab. See the [backend matrix](../backend-matrix.md)
  for support limits.
