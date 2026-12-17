# Verification Evidence

[Documentation](../README.md) / Verification Evidence

Evidence records what ran at a particular revision, runtime and scope. It is not
an installation guide, a live support matrix, or proof that every later revision
passed the same checks. Consult the [backend matrix](../backend-matrix.md) for
capability boundaries.

| Record | Evidence |
| --- | --- |
| [Published v0.1.0rc1](release-0.1.0rc1-2026-12-17.md) | GitHub downloads, checksums and installation results. |
| [Local validation history](../validation.md) | Slice checks, transaction hardening and runtime-management results. |
| [S11 qualification and reproduction](../release-qualification.md) | Candidate artifacts, platform coverage, remaining gates and reproduction. |
| [Product comparison](../gate-a.md) | Scoped comparison with direct-driver/application alternatives. |
| [PostgreSQL provider corrections](../postgresql-provider-contracts.md#qualification-boundary) | Provider conformance and downstream qualification boundary. |
| [Explicit constraint validation](../constraint-validation.md) | Dated SQLite/PostgreSQL validation-method checks alongside its contract. |

Machine-readable artifacts include [product comparison](../gate-a-results.json),
[relationship scale](../s07-scale-results.json),
[release performance](../s11-performance.json),
[traversal](../s11-traversal.json), and
[bulk SQL performance](../bulk-sql-performance.json).

Candidate platform reports are
[Windows 3.12](../s11-windows-312.json),
[Windows 3.13](../s11-windows-313.json),
[Windows 3.14](../s11-windows-314.json),
[Linux 3.12](../s11-linux-312.json),
[Linux 3.13](../s11-linux-313.json), and
[Linux 3.14](../s11-linux-314.json).
These reports retain their original versions and limitations. Historical
statements about repository setup or release readiness describe that checkpoint.

Use the [Contributor Guide](../contributor-guide/README.md) to reproduce checks;
do not edit recorded hashes or results to make a new checkout appear qualified.
