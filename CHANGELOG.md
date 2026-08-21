# Changelog

All notable user-facing changes are documented here.

## [0.1.0] - 2026-08-21

### Added

- Local SQLite inventory and durable recall review states.
- Strict CSV import with stable item upserts.
- Date-bounded and incremental official CPSC JSON synchronization.
- Exact UPC/model evidence and conservative name-based candidates.
- Human-readable and JSON match output.
- Offline example data, troubleshooting paths, tests, packaging, and
  cross-platform CI.

### Fixed

- Reject malformed CPSC publish dates and noncanonical inventory purchase dates
  before they can affect incremental sync state.

### Security

- Encode non-printable characters in human-readable terminal output.
