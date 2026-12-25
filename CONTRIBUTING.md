# Contributing to Codex Flow

Thanks for helping improve Codex Flow. Keep contributions offline-friendly, predictable for parallel work, and safe to share.

## Before you start

Search existing issues and read the README. Keep changes focused. Exclude credentials, personal paths, logs, generated state, and real model output. The project targets Python 3.11+ and the standard library.

## Development

```sh
python -m pip install -e ".[dev]"
python -m unittest discover -v
ruff check .
ruff format --check .
node --check web/app.js
python -m build
python scripts/smoke_install.py
```

Use `python -m workbench` or `codex-flow`. Exercise features offline and without a real model. Add focused tests for behavior changes. Preserve explicit parallel/write boundaries, inspectable evidence, and safe state handling. Explain CLI or file-format changes.

## Pull requests

Use the pull request template. Explain the problem, approach, compatibility impact, and exact checks run. Redact paths and sensitive data. Do not assume a merge timeline or branch/release process.

## Security issues

Follow the [security policy](SECURITY.md). Include only minimum reproducible details and no secrets.
