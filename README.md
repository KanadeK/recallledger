# RecallLedger

[![CI](https://github.com/KanadeK/recallledger/actions/workflows/ci.yml/badge.svg)](https://github.com/KanadeK/recallledger/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB.svg)](https://www.python.org/downloads/)
[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)

**Know when something you own appears in an official product recall.**

RecallLedger is a local-first command-line tool that imports a household
inventory, synchronizes official U.S. Consumer Product Safety Commission (CPSC)
recalls, and keeps a durable review history. Exact UPC and brand-aligned model
matches are highlighted; name similarity can only produce a candidate for human
review.

No account, server, telemetry, or runtime dependency is required.

## Why it is different

General home inventory tools record possessions. Recall search tools look up a
product on demand. RecallLedger connects those workflows and preserves what you
decided:

```text
inventory.csv -> local SQLite ledger <- official CPSC JSON
                         |
                         v
             exact/candidate evidence
                         |
                         v
          confirmed / ignored / resolved
```

See the [overlap research](docs/RESEARCH.md) for comparisons with adjacent
GitHub projects and the [v0.1 specification](docs/SPEC.md) for the precise
contract.

## 60-second offline demo

Requirements: Python 3.11 or newer.

```console
python -m pip install .
recallledger init --db demo.db
recallledger import examples/inventory.csv --db demo.db
recallledger sync --file examples/cpsc-recalls.sample.json --db demo.db
recallledger check --db demo.db
```

The sample produces one `EXACT` UPC match and one `CANDIDATE` name match. Every
result links back to the official notice. Record a decision using the displayed
match ID:

```console
recallledger review 2 --status ignored --db demo.db
recallledger check --json --db demo.db
```

The actual match ID is printed by `check`; use that value if it is not `2`.
Running `check` again recomputes evidence but preserves the review status.

## Use real CPSC data

The first network sync must be bounded explicitly:

```console
recallledger sync --since 2026-08-01 --db recallledger.db
```

Later syncs can omit the date. RecallLedger reuses the newest stored CPSC
`LastPublishDate`, including that date again so updated records are safely
upserted:

```console
recallledger sync --db recallledger.db
```

The source is the public [CPSC Recalls API](https://www.cpsc.gov/Recalls/CPSC-Recalls-Application-Program-Interface-API-Information).
RecallLedger does not scrape recall pages and never writes to CPSC.

## Inventory CSV

Required columns are `item_id`, `brand`, and `name`. Optional columns are
`model`, `upc`, `serial`, `purchase_date`, and `notes`.

```csv
item_id,brand,name,model,upc,serial,purchase_date,notes
fan-bedroom,Hampton Bay,Halwin 52-inch Ceiling Fan,,840059614922,,2024-05-01,Bedroom
```

- `item_id` is your stable local identifier. Reimporting it updates that item.
- `purchase_date`, when present, must be `YYYY-MM-DD`.
- Import is additive/upserting; items absent from a later CSV are not deleted.
- UPC punctuation and spacing are ignored for matching.

## Matching and review semantics

| Evidence | System type | Score | Meaning |
| --- | --- | ---: | --- |
| Exact normalized UPC | `exact` | 1.00 | Strong identifier evidence |
| Exact model plus aligned brand | `exact` | 0.98 | Strong combined evidence |
| Exact model without aligned brand | `candidate` | 0.85 | Model collision needs review |
| Aligned brand plus name similarity >= 0.72 | `candidate` | measured | Discovery hint only |

`exact` still does not mean “officially confirmed for this physical unit.” Check
the model, serial/date range, images, remedy, and other conditions on the linked
CPSC notice. Only a user can set `confirmed`.

Review states are:

- `unreviewed`: new evidence.
- `confirmed`: the user verified the official notice applies.
- `ignored`: the evidence does not apply to this item.
- `resolved`: the applicable recall was handled.

## Command reference

```text
recallledger init [--db PATH]
recallledger import FILE [--db PATH]
recallledger sync [--db PATH] [--file FILE | --since YYYY-MM-DD]
recallledger check [--db PATH] [--json]
recallledger review MATCH_ID --status confirmed|ignored|resolved [--db PATH]
```

Successful commands return exit code `0`, including `check` when matches exist.
Boundary failures return `1`; argument syntax errors return `2`. Automation
should consume `check --json`, not parse the human-readable layout.

## Local data and architecture

All inventory, recall snapshots, matches, and reviews live in the SQLite file
selected by `--db`. The application sends only a date filter and a descriptive
User-Agent to the CPSC endpoint; inventory data never leaves the machine.

The runtime is Python standard library only:

- `argparse` for the CLI
- `sqlite3` for transactions and durable state
- `urllib` for read-only CPSC requests
- `csv` and `json` for boundary formats
- `difflib` for conservative candidate similarity

The rationale is recorded in [ADR 0001](docs/decisions/0001-cli-sqlite.md).

## Acceptance and development

```console
python -m pip install -e ".[dev]"
python -m ruff check .
python -m ruff format --check .
python -m mypy src
python -m unittest discover -s tests -v
python -m build
```

The automated tests include the full offline CLI flow and never depend on the
live CPSC service. Before a release, also run one recent date-bounded live sync.

If a command fails, follow the exact repair paths in
[Troubleshooting](docs/TROUBLESHOOTING.md). See [Contributing](CONTRIBUTING.md)
for patch scope and test expectations.

## Safety notice

RecallLedger is an aid, not a complete recall or legal-safety service. CPSC data
can omit identifiers, and a product name can be ambiguous. Always use the linked
official notice as the authority and follow the manufacturer's/CPSC remedy.

## License

[MITNC-1.0](LICENSE)
