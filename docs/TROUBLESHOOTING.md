# Troubleshooting and repair flows

Run commands from the repository root unless you installed a release wheel.

## `recallledger` is not recognized or not found

Confirm Python and reinstall the local package:

```console
python --version
python -m pip install -e .
python -m recallledger --version
```

If `python -m recallledger` works but the console command does not, the Python
scripts directory is missing from `PATH`. Continue with `python -m recallledger`
or activate the virtual environment where the package was installed.

## `database does not exist`

Initialize the same path supplied to later commands:

```console
recallledger init --db recallledger.db
recallledger import examples/inventory.csv --db recallledger.db
```

Avoid switching between relative paths from different working directories. Use
an absolute `--db` path when automation changes directories.

## First sync says `--since` is required

An empty database deliberately refuses an unbounded download. Choose the oldest
date relevant to your inventory:

```console
recallledger sync --since 2020-01-01 --db recallledger.db
```

Later runs can omit `--since`. For a network-free diagnosis, verify the local
pipeline first:

```console
recallledger sync --file examples/cpsc-recalls.sample.json --db recallledger.db
```

## CPSC request failed

1. Open the [official CPSC API information page](https://www.cpsc.gov/Recalls/CPSC-Recalls-Application-Program-Interface-API-Information)
   to confirm the service is available.
2. Retry with a recent `--since` date to reduce response size.
3. Check whether a proxy, firewall, or TLS inspection product blocks
   `https://www.saferproducts.gov`.
4. Do not disable TLS verification. Use `sync --file` with a JSON response
   obtained through an approved network path if direct access is unavailable.

No database update is committed when download or parsing fails.

## CSV column or date error

Compare the header with the accepted fields:

```text
item_id,brand,name,model,upc,serial,purchase_date,notes
```

Only `item_id`, `brand`, and `name` are required. Remove accidental extra
columns, save as UTF-8 CSV, and use `YYYY-MM-DD` for nonempty purchase dates.
The error reports the first invalid row so it can be corrected and reimported.

## A known item has no match

1. Add the package UPC when available; it is the strongest supported evidence.
2. Add the exact model printed on the product label.
3. Confirm the relevant CPSC record is inside the chosen sync date range.
4. Search the official CPSC site directly. Some records do not contain machine-
   readable UPCs or models, and RecallLedger intentionally avoids aggressive
   guessing.

## A candidate is wrong

Mark it ignored; the decision survives later checks:

```console
recallledger review MATCH_ID --status ignored --db recallledger.db
```

Candidates are never promoted to `confirmed` automatically.

## Tests, lint, or package build fail

Recreate an isolated environment and run the same gates as CI:

```console
python -m venv .venv
python -m pip install -e ".[dev]"
python -m ruff check .
python -m ruff format --check .
python -m mypy src
python -m unittest discover -s tests -v
python -m build
```

Fix the first failing command before moving to the next. If a failure is
Windows-only, first confirm every SQLite connection in the failing test closes
before its temporary directory is removed.
