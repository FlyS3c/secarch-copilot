# Review guidance

## Project

SecArch Copilot: a local, read-only RAG application (FastAPI, Chroma, Ollama) that drafts security
architecture reviews and threat models with citations. The model is an **untrusted drafting
component**; authorization, source trust and decisions never depend on it. Design references:
`docs/threat-model.md`, `docs/architecture.md`, `docs/adr/`.

## What to prioritize

Report findings with a concrete failure scenario (the input or state that makes the code wrong).
In order:

1. **Retrieval authorization** (TM-01, TM-03): role/tenant must come from the authenticated
   context (`app/core/auth.py`, `app/api/dependencies.py`), never from the request body, and the
   filter must be applied *before* the similarity search, not to its results.
2. **Prompt injection and output handling** (TM-04, TM-06): retrieved text and user descriptions
   stay inside the untrusted-context delimiters in `app/prompts/`; model output is validated
   (Pydantic, citation IDs checked against what was actually retrieved) before it reaches the UI;
   no new tool, network or write capability for the model.
3. **Ingestion integrity** (TM-02): manifest approval and SHA-256 checks in `app/ingestion/` are
   not bypassed or weakened; unapproved or mismatched sources are rejected, not warned about.
4. **Resource limits** (TM-05): input size, token, timeout, rate and concurrency limits
   (`app/api/limits.py`) still apply to any new endpoint.
5. **Secrets and logging**: no secrets in code, tests, or eval fixtures; audit events stay
   metadata-only (no prompt text, document content, or model output in logs).
6. **Dependencies**: `uv.lock` is hash-locked and generated from `pyproject.toml`;
   a dependency change touches both. Exceptions belong in `docs/dependency-risk-register.md`
   and `.pip-audit-ignore`, with an expiry.
7. **GitHub Actions**: actions pinned by full SHA, least `permissions:`, no `${{ github.event.* }}`
   interpolated into `run:`.
8. Correctness bugs, and missing tests or eval cases for failure paths.

## What to skip

Formatting and import order (ruff enforces them), and type annotations mypy already checks.
Do not suggest adding autonomous actions, approvals, or cloud calls; ADR-001 makes the
application read-only by design.
