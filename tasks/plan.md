# Implementation plan

## Slice 1: Matching kernel

Define public-shaped inventory and recall records, normalization, exact UPC and
model rules, conservative fuzzy candidates, and unit tests.

## Slice 2: Persistent local workflow

Create the SQLite schema, CSV import, recall upsert, active-match recomputation,
review-state persistence, and integration tests.

## Slice 3: CPSC sync and CLI

Add official JSON parsing, date-bounded HTTP sync, offline file sync, command
output, argument/error contracts, and end-to-end CLI tests.

## Release closure

Add example data, user and maintainer documentation, CI, packaging metadata,
security review, build verification, live API smoke test, Git commits, public
repository, tag, release assets, online verification, and Gmail delivery notice.

