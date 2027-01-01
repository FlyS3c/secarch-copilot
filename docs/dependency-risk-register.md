# Dependency Risk Register

## ChromaDB 1.5.9

| Field | Value |
|---|---|
| Dependency | `chromadb==1.5.9` |
| Status | Temporarily accepted |
| Scope | Controlled local portfolio demonstrations only |
| Decision date | 2026-09-15 |
| Original review deadline | 2026-10-15 |
| Actual review date | 2026-11-09 |
| Next review deadline | 2026-11-15, or sooner if a patched release ships or deployment scope changes |
| Owner | Project maintainer |

### Vulnerabilities

| Identifier | Severity | Description |
|---|---|---|
| CVE-2026-45829 / PYSEC-2026-311 | Critical | Pre-authentication code injection through the ChromaDB Python FastAPI collection-creation endpoint |
| CVE-2026-45833 / PYSEC-2026-3814 | Critical | Authenticated code injection through the ChromaDB Python FastAPI collection-update endpoint |
| CVE-2026-45830 / PYSEC-2026-3813 | High | Insufficient tenant authorization validation |
| CVE-2026-45831 / PYSEC-2026-3815 | High | SimpleRBACAuthorizationProvider does not enforce resource scope |

### Applicability

SecArch Copilot uses `chromadb.PersistentClient` as an embedded local database. It does not run or expose ChromaDB's Python FastAPI server or its collection-management HTTP endpoints.

The application does not accept user-controlled embedding-function configurations or enable `trust_remote_code`. The supported container deployment exposes the application only through a localhost-bound port and runs as a non-root user.

The authorization vulnerabilities apply to ChromaDB server and multi-tenant authorization paths that are not used by the current architecture.

### Decision

The dependency remains genuinely vulnerable, so these findings are not classified as false positives. Risk is temporarily accepted because no patched ChromaDB release is currently available and the vulnerable server paths are not exposed by the supported deployment.

Production deployment is not approved while these exceptions remain active.

### Compensating Controls

- Use embedded `PersistentClient` mode only.
- Do not start or expose the ChromaDB Python FastAPI server.
- Bind the SecArch Copilot API to localhost for demonstrations.
- Do not accept user-controlled ChromaDB collection or embedding configuration.
- Do not enable `trust_remote_code`.
- Run the container as the non-root `secarch` user.
- Retain application-layer tenant, role, classification, and source-approval filters.
- Use controlled synthetic or public demonstration data only.

### 2026-11-09 review

All four project lockfiles pin `chromadb==1.5.9`. The Windows runtime
audit, run without exceptions, reported the four Chroma advisories listed
above. `PYSEC-2026-311` appeared twice. No patched stable version was
identified. All five application and script client sites use embedded
`PersistentClient`, and all four targeted tests passed.

The maintainer renewed the exception for controlled local demonstrations
only. The vulnerabilities are not fixed. Production and multi-user use
remain excluded. Findings in other packages are not covered by this decision.

### Review Triggers

Review this decision immediately if:

- ChromaDB publishes a patched version.
- The project moves to Chroma client/server mode.
- Any ChromaDB endpoint becomes network-accessible.
- User input can influence collection or embedding configuration.
- The application is considered for production use.
- The review deadline is reached.

### Scanner Treatment

`pip-audit` exceptions are explicitly listed in the CI workflow. Semgrep Supply Chain reported eight records representing two vulnerabilities repeated across four lockfiles. Those records were triaged as temporarily accepted risk with the same architectural restrictions documented here.

### References

- [CVE-2026-45829](https://github.com/advisories/GHSA-f4j7-r4q5-qw2c)
- [CVE-2026-45833](https://github.com/advisories/GHSA-36p7-vc44-83pf)
- [PYSEC-2026-3813](https://osv.dev/vulnerability/PYSEC-2026-3813)
- [PYSEC-2026-3815](https://osv.dev/vulnerability/PYSEC-2026-3815)
- [ChromaDB on PyPI](https://pypi.org/project/chromadb/)

## 2026-12-12 review

| Field | Value |
|---|---|
| Actual review date | 2026-12-12 |
| Previous review deadline | 2026-11-15 |
| Overdue | Yes |
| Owner | Project maintainer |
| Proposed next review deadline | 2027-01-11 |
| ChromaDB locked version | `1.5.9` |
| filelock locked version | `4.2.10` before review; `4.5.1` after review |
| orjson locked version | `3.12.0` before review; `3.13.0` after review |

### Dependency audit findings

Before remediation, Windows and Linux runtime and development lockfiles
reported 39 known vulnerability records across `chromadb`, `filelock`, and
`orjson`.

The remediated set contains:

- `filelock==4.5.1` in all four lockfiles, closing the audited filelock findings.
- `orjson==3.13.0` in all four lockfiles, but pip-audit still reports four
  unresolved advisories and no fixed version.

After remediation, Windows and Linux runtime and development lockfiles each
report 9 finding records from 8 unique advisories: 4 ChromaDB advisories and
4 orjson advisories. The two additional ChromaDB records in the runtime count
are duplicate scanner records for `PYSEC-2026-311`.

Temporary exceptions were approved on 2026-12-12 for this repository's
controlled local demonstration scope. They expire on 2027-01-11 and must be
renewed only after an explicit review. The exceptions do not approve
production or internet-facing deployment.

| Dependency | Package state | PYSEC IDs | Suppression scope |
|---|---|---|---|
| `chromadb==1.5.9` | Genuine vulnerability; no patched release | `PYSEC-2026-311`, `PYSEC-2026-3813`, `PYSEC-2026-3814`, `PYSEC-2026-3815` | Embedded `PersistentClient` only |
| `orjson==3.13.0` | Genuine vulnerability; no patched release | `PYSEC-2026-4403`, `PYSEC-2026-4404`, `PYSEC-2026-4405`, `PYSEC-2026-4406` | Local demo; no untrusted direct serializer or memoryview input |

### ChromaDB reassessment

Live review on 2026-12-12 found the latest GitHub release and PyPI release
for `chromadb` remain `1.5.9`. GitHub and OSV state that all four advisories
affect `chromadb<=1.5.9` and list no patched version.

| Advisory | Severity | Affected range | Patched release |
|---|---|---|---|
| CVE-2026-45829 / PYSEC-2026-311 / GHSA-f4j7-r4q5-qw2c | Critical | `>=1.0.0, <=1.5.9` | None |
| CVE-2026-45833 / PYSEC-2026-3814 / GHSA-36p7-vc44-83pf | Critical | `>=0.4.17, <=1.5.9` | None |
| CVE-2026-45830 / PYSEC-2026-3813 / GHSA-2wm9-hf6c-p5cr | High | `>=0.4.17, <=1.5.9` | None |
| CVE-2026-45831 / PYSEC-2026-3815 / GHSA-xph7-9rjv-w5fr | High | `>=0.5.0, <=1.5.9` | None |

The application uses embedded `chromadb.PersistentClient` mode. It does not
start or expose the ChromaDB HTTP server, has no `HttpClient` or cloud-client
paths, and does not enable `trust_remote_code`. Product telemetry is disabled
through `app/core/chroma.py`, and five application/script client sites use
the centralized settings function.

All ChromaDB server and multi-tenant authorization vulnerabilities remain
genuine and unpatched. Embedded mode and application controls reduce exposure
but do not eliminate the package risk.

### orjson reassessment

The latest published `orjson` release remains `3.13.0`. The four current
advisories affect the serializer or decoder used by application dependencies
and have no reported fixed version:

| Advisory | Risk |
|---|---|
| `PYSEC-2026-4403` / `CVE-2026-111182` / `GHSA-8w9h-qcf8-jg86` | Hash collisions can overwrite authorization or other fields |
| `PYSEC-2026-4404` / `CVE-2026-111186` / `GHSA-gxwc-9pfr-x84p` | Heap buffer overflow when serializing attacker-controlled lists or tuples |
| `PYSEC-2026-4405` / `CVE-2026-111189` / `GHSA-xx49-6mph-j9xm` | Use-after-free when decoding a released `memoryview` |
| `PYSEC-2026-4406` / `CVE-2026-120506` / `GHSA-x24x-6cph-g679` | Heap buffer corruption when serializing deeply nested arrays |

The application must not expose direct `orjson.dumps()` or `orjson.loads()`
input surfaces to untrusted users. The temporary exception is limited to the
controlled local demonstration scope and does not cover processing attacker-
controlled data that can trigger these paths.

### Verified compensating controls

Code-inspection evidence confirmed:

- Embedded `PersistentClient` use and no `HttpClient` or cloud-client paths.
- Centralized ChromaDB settings with `anonymized_telemetry=False`.
- No `trust_remote_code` enablement.
- Fixed collection/embedding use in application workflows.
- FastAPI loopback deployment documentation and Docker localhost port publishing.
- Non-root `secarch` container user.
- Application-layer tenant, role, classification, and source-approval authorization.
- Public or synthetic data scope and production/multi-user prohibitions.

Executable evidence:

- `101` tests passed on Windows Python 3.14.7.
- `101` tests passed on Linux Python 3.12.14.
- Windows and Linux application coverage remained above `80%`.
- The focused ChromaDB and retrieval authorization suite passed `4` tests.

### Remaining residual risk and maintainer decisions

The ChromaDB and orjson temporary acceptance is approved through
2027-01-11 for controlled local demonstrations only. It requires explicit
renewal after the deadline or immediately after a relevant risk trigger.
Production, internet-facing, autonomous, and multi-user use remain prohibited.

Immediate reconsideration triggers:

- A patched ChromaDB or orjson release becomes available.
- The deployment changes to ChromaDB client/server or multi-user mode.
- A ChromaDB endpoint or arbitrary collection/embedding configuration becomes reachable.
- `trust_remote_code`, network exposure, or unapproved data ingestion is enabled.
- The 2027-01-11 review deadline is reached.

### Authoritative references

- [ChromaDB PyPI](https://pypi.org/project/chromadb/)
- [ChromaDB releases](https://github.com/chroma-core/chroma/releases)
- [GHSA-f4j7-r4q5-qw2c](https://github.com/advisories/GHSA-f4j7-r4q5-qw2c)
- [GHSA-36p7-vc44-83pf](https://github.com/advisories/GHSA-36p7-vc44-83pf)
- [GHSA-2wm9-hf6c-p5cr](https://github.com/advisories/GHSA-2wm9-hf6c-p5cr)
- [GHSA-xph7-9rjv-w5fr](https://github.com/advisories/GHSA-xph7-9rjv-w5fr)
- [PYSEC-2026-311](https://osv.dev/vulnerability/PYSEC-2026-311)
- [PYSEC-2026-3813](https://osv.dev/vulnerability/PYSEC-2026-3813)
- [PYSEC-2026-3814](https://osv.dev/vulnerability/PYSEC-2026-3814)
- [PYSEC-2026-3815](https://osv.dev/vulnerability/PYSEC-2026-3815)

## 2027-01-01 review

**Decision: renewed.** On 2027-01-01 the maintainer approved renewing the
ChromaDB and orjson exceptions to 2027-01-31, for controlled local
demonstrations only.

| Field | Value |
|---|---|
| Review date | 2027-01-01 |
| Previous deadline | 2027-01-11 |
| Next review deadline | 2027-01-31 |
| Overdue | No |
| Owner | Project maintainer |
| ChromaDB | `1.5.9`, still the latest release (2026-05-05) |
| orjson | `3.13.0`, still the latest release (2026-10-07) |
| Decision | Renewed to 2027-01-31 |

### Findings

- PyPI and GitHub list no newer release of either package. GitHub lists no
  fixed version for any of the eight advisories.
- `pip-audit` reports the same eight advisories in all four lockfiles, and
  nothing else. With the CI exceptions applied, it reports nothing.
- `pypdf` was updated to `7.3.1` in all lockfiles in pull request #7 and needs
  no exception.

### Does the application reach the vulnerable code?

| Advisories | Vulnerable code | Reached by this application? |
|---|---|---|
| Four ChromaDB advisories | ChromaDB HTTP server and its authorization | No. The code uses only `PersistentClient`. The server module was not loaded in the trace below. |
| Four orjson advisories | `orjson.loads()` and `orjson.dumps()` | Not seen. No call was made in the trace below, and the application code does not use `orjson`. |

The trace counted `orjson` calls while the application was loaded and an
embedded collection was created, written, queried, read and deleted. ChromaDB
is the only runtime package that requires `orjson`. In the installed version,
its calls are in the ChromaDB HTTP server and HTTP client modules.

Limits: the trace ran on Windows with Python 3.14 and covered only those
operations. It does not prove that the code can never be reached. Both packages
stay installed and vulnerable, so these findings are not false positives.

### Checks run

- 126 tests passed, including the 3 indexer and retrieval authorization tests.
- No `HttpClient`, `CloudClient`, `trust_remote_code` or `orjson` use was found
  in `app` or `scripts`.
- The container still runs as the non-root `secarch` user.

### Options considered

1. **Renew for 30 days, to 2027-01-31 (chosen).** Same scope: controlled
   local demonstrations with public or synthetic data. Production,
   internet-facing and multi-user use stay prohibited.
2. **Let the exceptions expire** and stop using the application until fixes
   are released.
3. **Replace ChromaDB.** This would also remove `orjson` from the runtime
   dependencies. It is the lasting solution if no fix is released.

The reconsideration triggers from the 2026-12-12 review still apply, with the
new deadline of 2027-01-31.
