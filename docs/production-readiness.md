# Production Readiness

Last reviewed: 2026-12-31

**Status: not approved for production.** Better review quality does not change the decision in `docs/evaluation-report.md`. This list tracks what is still needed.

| # | Gap | Why it blocks production | Needed |
|---|---|---|---|
| 1 | One shared API key and one configured user | No individual accountability or access removal | Single sign-on (OIDC), with roles taken from verified tokens |
| 2 | Accepted ChromaDB advisories | The acceptance covers local use only and expires on 2027-01-11 | A fixed release or another vector store |
| 3 | No TLS, managed secrets, or deployment design | The API is designed for `127.0.0.1` only | Reverse proxy, secrets manager, reviewed deployment |
| 4 | Synthetic and public data only | Real architecture descriptions are sensitive | An approved data classification, retention, and access policy |
| 5 | Long synchronous requests, one at a time | Several users would block each other or time out | A job queue, stored results, and GPU or hosted inference |
| 6 | Small evaluation set | A few synthetic systems do not predict real performance | At least 20 varied cases, scored by a qualified reviewer |
| 7 | Citation support is not proven | A related passage can still fail to support a claim | Human-scored support of at least 90% |
| 8 | Limited sources | Secrets, API, logging, and container guidance is thin | More approved sources, for example the OWASP Secrets Management and REST Security cheat sheets |
| 9 | No central monitoring, backup, or recovery | Failures and misuse could go unnoticed | Log shipping, alerts, and tested restores |

Human review stays mandatory even when every gap is closed (ADR-001).
