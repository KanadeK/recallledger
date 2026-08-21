# ADR 0001: Standard-library Python CLI with SQLite

- Status: Accepted
- Date: 2026-08-21

## Context

The first release must prove a useful end-to-end workflow, run on Windows and
Linux, keep household data local, and remain easy to package. It does not need a
server or concurrent users.

## Decision

Use Python 3.11+ with a `src` package layout, `argparse` for the CLI, `sqlite3`
for persistence, `urllib` for CPSC requests, and `unittest` for tests. Runtime
dependencies remain empty. Public behavior is defined by the CLI and CSV/JSON
formats in the specification.

## Consequences

- Installation and offline verification need only Python and setuptools.
- SQLite transactions preserve review state without operating a service.
- Network and JSON parsing remain explicit and testable boundaries.
- v0.1 has no browser interface, background scheduler, or plugin system.
- A future incompatible CLI or schema change must be versioned and documented;
  it is not anticipated in the v0.1 implementation.

