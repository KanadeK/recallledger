# Contributing

Small, focused fixes and evidence-backed matching improvements are welcome.

## Development setup

```console
python -m venv .venv
python -m pip install -e ".[dev]"
```

Activate the environment using your shell's normal command, then run:

```console
python -m ruff check .
python -m ruff format --check .
python -m mypy src
python -m unittest discover -s tests -v
python -m build
```

## Change rules

- Start behavior changes with a failing test.
- Keep fuzzy results as `candidate`; do not auto-confirm from text similarity.
- Validate CSV, filesystem, network, and CPSC JSON only at their boundaries.
- Do not add telemetry, credentials, or an inventory upload path.
- Keep tests deterministic. Live CPSC requests belong in a manual release smoke
  check, not the unit suite.
- Update the specification and changelog when public CLI behavior changes.

## Pull requests

Explain the user-visible outcome, the reason for the change, and the commands
you ran. Keep unrelated cleanup out of the same pull request. CI must pass on
Windows and Ubuntu before merge.

Security reports must follow [SECURITY.md](SECURITY.md), not a public issue.
