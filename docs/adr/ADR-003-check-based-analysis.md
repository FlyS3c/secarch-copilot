# ADR-003: Analyze systems with fixed checks

Status: Proposed
Date: 2026-12-31

## Context
The first design made one search over the whole description and one model call. For a system with an AI feature, every retrieved passage came from the OWASP LLM guide, so identity, network, and secrets problems were missed. On two scenarios with planted weaknesses it found 1 of 19 (two reviews and one threat model).

The purpose-only evidence gate also refused ordinary systems. Measured distances for valid purposes (1.17 to 1.50) overlapped those for unsupported requests (1.08 to 1.56), so no threshold could separate them.

## Decision
1. **Classify.** The model matches each supplied statement against fixed conditions in `app/analysis/topics.py`.
2. **Confirm.** Word rules drop statements without any weakness wording. The model then confirms each remaining match in its own prompt (changed 2027-01-01, because shared prompts gave unstable answers).
3. **Write.** Each confirmed check gets its own evidence search and one model call.

Code, not the model, sets the affected items, threat category, assets, trust boundaries, summary, and citation. The citation is the retrieved passage closest to the finding, and a finding with no close passage is withheld. Requests for a ruling ("Determine whether...") abstain through an explicit rule that replaces the distance gate. The evidence threshold still applies to every check.

## Consequences
- Every subject is checked, whatever the system is mostly about.
- Only weaknesses that the user states can be found. Topics with no match become open questions.
- Weaknesses outside the fixed checks are not found. Adding a check needs an evaluation case.
- One request makes several model calls, so it takes minutes on a CPU.
- The verdict rule recognizes common phrasings, not every possible one.
- Similarity shows that a citation is on the same subject. It does not prove support, so the excerpt is shown to the reviewer.
