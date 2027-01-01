# ADR-004: Rate severity with fixed rules

Status: Proposed
Date: 2027-01-01

## Context
The model chose the severity of each finding. In the recorded evaluations with `qwen3:8b` it rated nearly every finding as high, so the rating did not show what to fix first.

## Decision
Code counts three facts for each finding:

1. An attacker can use the weakness directly, without another failure first. This is fixed for each check in `app/analysis/topics.py`.
2. The weakness involves administrator or full access.
3. The system handles data that is not marked as public. If no data types are given, the answer is yes.

Two or three facts give high, one gives medium, and none gives low. The response lists all three answers, so the reviewer can see and question the result.

## Consequences
- The same finding in the same description always gets the same rating.
- The data question covers the whole system. It does not show that the weakness reaches that data.
- Administrator access is recognized by common words, so unusual wording can be missed.
- The rules do not consider existing protections, business impact, or likelihood. The reviewer makes the final decision.
