# secarch-copilot

Local, read-only assistant that drafts security architecture reviews and threat models with citations.

## Commands

```bash
uv sync --all-groups                 # install from uv.lock
uv run ruff check . && uv run ruff format --check .
uv run mypy .
uv run pytest --cov=app --cov-fail-under=80
uv run uvicorn app.main:app          # local API on :8000
uv run python scripts/check_detection.py   # quick detection test, needs Ollama
```

CI runs the same checks (see `.github/workflows/ci.yml`, which calls reusable workflows in
`eastarc-security/repo-template-python`). Do not inline CI steps into `ci.yml`.

## Rules

- Dependencies: change `pyproject.toml`, then `uv lock`, and commit both. Never edit `uv.lock` by hand.
- mypy is `strict`; ruff includes the `S` (bandit) security rules. Fix findings rather than
  suppressing them; a suppression needs a comment explaining why.
- Tests: pytest treats warnings as errors. A bug fix comes with a test that failed before it.
- Changes to prompts, checks, retrieval or model settings need a new model evaluation and an
  updated `docs/evaluation-report.md` (see `CONTRIBUTING.md`).
- The tool stays read-only (ADR-001). Do not describe it as production-ready.
- Never read or commit `.env`.
- Work on a branch and open a pull request; do not push to `main`.
