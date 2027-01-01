## What changed

<!-- What this does, and why. Link the issue: "Closes #123". -->

## How it was verified

<!-- What you actually ran or observed. "Tests pass" is weaker than naming the case you checked. -->

- [ ] `uv run pytest` passes locally
- [ ] New behavior has tests; a bug fix has a test that failed before it

## Security

Tick anything this change touches — these need closer review.

- [ ] Authentication or authorization
- [ ] Secrets, tokens, cryptography
- [ ] Data access, SQL, or tenant scoping
- [ ] Parsing or deserializing external input (uploads, files, API payloads)
- [ ] File paths or subprocesses built from input
- [ ] New or upgraded dependencies (uv.lock changed)
- [ ] CI configuration
- [ ] None of the above
