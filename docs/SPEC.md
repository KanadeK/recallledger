# RecallLedger v0.1 Specification

## Problem

People can record what they own in general-purpose home inventory software, and
they can search government recall websites. Those two workflows are rarely
connected. RecallLedger keeps a small local inventory, imports official U.S.
Consumer Product Safety Commission (CPSC) recall records, and identifies which
owned items deserve review.

## Goals

- Run as a real command-line application on Python 3.11 or newer.
- Store household inventory, recall records, matches, and review decisions in a
  local SQLite database.
- Import inventory from a documented CSV format.
- Synchronize CPSC recalls from the official JSON API, incrementally after the
  first explicit date-bounded sync.
- Support deterministic offline sync from a JSON file for demos and testing.
- Treat exact UPC matches as strong evidence and model/name matches as reviewable
  evidence; never turn fuzzy similarity into an automatic recall confirmation.
- Preserve `confirmed`, `ignored`, and `resolved` decisions across later checks.
- Offer human-readable and JSON match output.

## Non-goals for v0.1

- A web or desktop interface.
- A background daemon, scheduled notifications, or multi-user accounts.
- Recall sources outside CPSC.
- Barcode scanning, receipt extraction, warranty tracking, or general asset
  management.
- A legal or product-safety guarantee. Users must verify candidates against the
  linked official recall notice.

## Command contract

```text
recallledger init [--db PATH]
recallledger import FILE [--db PATH]
recallledger sync [--db PATH] (--file FILE | --since YYYY-MM-DD)?
recallledger check [--db PATH] [--json]
recallledger review MATCH_ID --status confirmed|ignored|resolved [--db PATH]
```

- `init` creates or upgrades the v0.1 schema idempotently.
- `import` requires `item_id`, `brand`, and `name`; it accepts optional `model`,
  `upc`, `serial`, `purchase_date`, and `notes`. Rows are upserted by `item_id`.
- `sync --file` imports an official-shaped JSON array without network access.
- `sync --since` downloads records whose CPSC `LastPublishDate` is on or after
  the supplied date. When `--since` is omitted, the newest stored publish date is
  reused. An empty database requires an explicit `--since`.
- `check` recomputes active matches without erasing prior review decisions.
- `review` changes only an active match and fails if the ID does not exist.

All successful commands exit `0`. Input, storage, or network failures exit `1`
with a repair-oriented message. Argument syntax errors use argparse exit `2`.

## Matching contract

The first applicable rule wins:

1. Exact normalized UPC -> `exact`, score `1.00`.
2. Exact normalized model plus aligned brand -> `exact`, score `0.98`.
3. Exact normalized model without aligned brand -> `candidate`, score `0.85`.
4. Aligned brand plus product-name similarity of at least `0.72` ->
   `candidate`, with the measured similarity.
5. Otherwise -> no match.

Identifier normalization applies Unicode NFKC normalization and removes
non-alphanumeric characters. Text normalization is case-insensitive and
whitespace-insensitive. Brand alignment searches CPSC manufacturer, product,
and title text. A system match type is evidence only; only the user can set the
review status to `confirmed`.

## Data and trust boundaries

- Inventory stays local unless the user deliberately shares the database.
- Recall JSON, CSV input, command arguments, filesystem paths, and network
  responses are untrusted boundaries and are validated or allowed to fail fast.
- CPSC recall URLs are stored and displayed, never opened or executed.
- No credentials, analytics, telemetry, or write-capable external API are used.

## Success criteria

From a clean checkout:

1. `python -m pip install -e .` succeeds without runtime dependencies.
2. `python -m unittest discover -s tests -v` passes with no skipped tests.
3. The documented offline example initializes a database, imports two or more
   items, loads sample recall data, finds both exact and candidate evidence, and
   persists a review decision after another check.
4. A live date-bounded CPSC sync succeeds and stores real official records.
5. `python -m build` produces an sdist and wheel.
6. CI passes on Windows and Ubuntu for supported Python versions.
7. The public GitHub repository, `v0.1.0` tag, and GitHub Release are reachable.

