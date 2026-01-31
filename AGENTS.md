# Repository Guidelines

## Project Structure & Module Organization
- `src/voiceai/`: Main application code (modules, pipelines, CLI).
- `tests/`: Unit/integration tests mirroring `src/` layout.
- `scripts/`: Developer utilities (data prep, profiling, maintenance).
- `models/`: Model weights or adapters (use Git LFS; keep small).
- `assets/`: Sample audio, prompts, and static files.
- `configs/`: YAML/JSON configs for local and CI runs.

## Build, Test, and Development Commands
- `make setup`: Create/refresh virtual env and install dependencies.
- `make run`: Start the local app/CLI (see `Makefile` for args).
- `make test`: Run test suite with coverage.
- `make lint`: Lint + format check.
- `make format`: Auto-format code.
- If no Makefile: `python -m pip install -e .[dev]`, `pytest -q`, `ruff check .`, `ruff format .`.

## Coding Style & Naming Conventions
- Python 3.11+, 4-space indentation, 100-char line limit.
- Naming: `snake_case` for functions/vars, `PascalCase` for classes, `UPPER_CASE` for constants, package names are `snake_case`.
- Imports: standard → third-party → local, separated by blank lines.
- Use type hints; avoid dynamic patterns where static types suffice.
- Tools: `ruff` (lint/format); run `make lint` and `make format` before PRs.

## Testing Guidelines
- Framework: `pytest` with `pytest-cov`.
- Layout: tests mirror modules, e.g., `tests/pipeline/test_transcriber.py` for `src/voiceai/pipeline/transcriber.py`.
- Names: files `test_*.py`, tests `test_*`.
- Coverage: aim ≥ 85% on new/changed code; add edge-case tests for audio/latency paths.
- Run: `make test` or `pytest --maxfail=1 --disable-warnings -q`.

## Commit & Pull Request Guidelines
- Commits: Conventional Commits (e.g., `feat: add VAD to recorder`, `fix(transcribe): handle empty frames`).
- Scope small and logical; include rationale in body when behavior changes.
- PRs: clear description, linked issue, checklist (tests, lint, docs), and sample command/output screenshot when relevant.

## Security & Configuration Tips
- Secrets: use `.env` and commit a sanitized `.env.example`. Never commit keys or model tokens.
- Data: large audio/models via Git LFS; avoid committing raw datasets.
- Config: prefer `configs/*.yml` with sane defaults; no absolute paths.
- Privacy: scrub PII from sample audio before sharing.
