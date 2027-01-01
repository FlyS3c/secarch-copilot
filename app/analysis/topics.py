"""Security checks that every review and threat model works through.

The model only classifies what the user wrote against these conditions. The
subject, evidence search, and threat category of each check are fixed here, so
one dominant subject cannot crowd out the others.
"""

from dataclasses import dataclass
from typing import Literal

from app.models.responses import ThreatCategory

ItemLabel = Literal[
    "Component",
    "Data",
    "Identity",
    "Integration",
    "Network boundary",
    "Data flow",
]


@dataclass(frozen=True)
class SecurityCheck:
    check_id: str
    # Completes the sentence "The statement says that ...".
    condition: str
    labels: tuple[ItemLabel, ...]
    category: ThreatCategory
    # True when the weakness alone gives an attacker a way in or exposes data.
    # False when something else must fail first, such as a leaked key.
    directly_usable: bool
    # Searched against the approved corpus. Fixed text, never user input.
    evidence_query: str
    # Passages with one of these terms are preferred over merely similar ones.
    evidence_terms: tuple[str, ...]
    # A match must contain a term from every group. This stops the model from
    # reading a weakness into a neutral statement.
    required_terms: tuple[tuple[str, ...], ...]
    # A statement with one of these terms describes a protection, not the weakness.
    excluded_terms: tuple[str, ...] = ()
    # True when the check itself is about administrator access.
    affects_admin_access: bool = False


AI_TERMS = (
    "ai",
    "llm",
    "llms",
    "gpt",
    "genai",
    "language model",
    "generative",
    "chatbot",
    "copilot",
    "machine learning",
    "assistant",
    "summarizer",
)


@dataclass(frozen=True)
class SecurityTopic:
    title: str
    # Asked when nothing in the description triggered a check for this topic.
    open_question: str
    checks: tuple[SecurityCheck, ...] = ()


TOPICS: tuple[SecurityTopic, ...] = (
    SecurityTopic(
        title="Authentication and accounts",
        open_question="How does each type of user sign in, and is MFA enforced?",
        checks=(
            SecurityCheck(
                check_id="weak-sign-in",
                condition=(
                    "people can sign in with only a password, or that MFA is optional or missing"
                ),
                labels=("Identity",),
                category="spoofing",
                directly_usable=True,
                evidence_query=(
                    "Implement multi-factor authentication for access to user accounts"
                ),
                evidence_terms=("multi-factor", "multifactor", "mfa"),
                required_terms=(
                    (
                        "password",
                        "passcode",
                        "pin",
                        "username",
                        "single-factor",
                        "single factor",
                        "one-factor",
                        "optional",
                        "no mfa",
                        "no multi",
                        "no 2fa",
                        "without mfa",
                        "without multi",
                        "without 2fa",
                        "mfa not",
                        "mfa off",
                        "mfa disabled",
                        "mfa missing",
                        "not enforced",
                        "not required",
                        "basic auth",
                    ),
                ),
            ),
            SecurityCheck(
                check_id="shared-account",
                condition="one account is shared by several people",
                labels=("Identity",),
                category="repudiation",
                directly_usable=False,
                evidence_query=(
                    "Shared or group accounts: require users to be individually "
                    "authenticated and uniquely identified"
                ),
                evidence_terms=(
                    "shared or group",
                    "shared group",
                    "shared account",
                    "group account",
                    "uniquely identif",
                    "individually authenticated",
                ),
                required_terms=(
                    (
                        "shared",
                        "share",
                        "sharing",
                        "generic",
                        "common",
                        "same account",
                        "same login",
                        "group account",
                        "team account",
                        "joint",
                        "whole",
                        "entire",
                        "everyone",
                    ),
                ),
            ),
        ),
    ),
    SecurityTopic(
        title="Privileges and account lifecycle",
        open_question=("How is privileged access approved, limited, reviewed, and removed?"),
        checks=(
            SecurityCheck(
                check_id="excess-privilege",
                condition=("an identity has full, unrestricted, or permanent (standing) access"),
                labels=("Identity",),
                category="elevation-of-privilege",
                directly_usable=False,
                evidence_query=(
                    "Restrict privileged accounts to specific personnel and review the privileges "
                    "assigned to them"
                ),
                evidence_terms=("privileged account",),
                required_terms=(
                    (
                        "full",
                        "unrestricted",
                        "unlimited",
                        "permanent",
                        "standing",
                        "always",
                        "all",
                        "any",
                        "every",
                        "everything",
                        "broad",
                        "wildcard",
                        "root",
                        "superuser",
                        "super user",
                        "owner",
                        "global admin",
                        "domain admin",
                        "administrator access",
                        "admin access",
                        "admin rights",
                    ),
                ),
            ),
            SecurityCheck(
                check_id="stale-account",
                condition="an account stays active after it is no longer needed",
                labels=("Identity",),
                category="elevation-of-privilege",
                directly_usable=False,
                evidence_query=(
                    "Disable accounts when users are terminated or accounts are "
                    "no longer associated with a user"
                ),
                evidence_terms=(
                    "disable accounts",
                    "no longer associated",
                    "no longer required",
                    "remove accounts",
                    "terminated",
                ),
                required_terms=(
                    (
                        "active",
                        "remain",
                        "stays",
                        "still",
                        "never removed",
                        "never disabled",
                        "never deleted",
                        "not removed",
                        "not disabled",
                        "not deleted",
                        "former",
                        "ex-employee",
                        "dormant",
                        "orphan",
                        "inactive",
                        "unused",
                        "left the",
                        "leavers keep",
                    ),
                ),
            ),
        ),
    ),
    SecurityTopic(
        title="Application and API access",
        open_question=(
            "How does each API check who is calling and whether they may use that record?"
        ),
        checks=(
            SecurityCheck(
                check_id="unauthenticated-api",
                condition=(
                    "an API, endpoint, or service can be used without signing in or "
                    "proving who is calling"
                ),
                labels=(
                    "Component",
                    "Integration",
                    "Network boundary",
                    "Data flow",
                ),
                category="spoofing",
                directly_usable=True,
                evidence_query=(
                    "Unauthenticated API endpoints: require authentication and authorization "
                    "for all API requests"
                ),
                evidence_terms=(
                    "broken authentication",
                    "authentication tokens",
                    "missing, incorrect",
                ),
                required_terms=(
                    (
                        "without authentication",
                        "without signing",
                        "without sign-in",
                        "without login",
                        "without logging in",
                        "without a login",
                        "without credentials",
                        "no authentication",
                        "no login",
                        "no sign-in",
                        "no credentials",
                        "unauthenticated",
                        "not authenticated",
                        "anonymous",
                        "anyone",
                        "does not check who",
                        "open to all",
                    ),
                ),
            ),
            SecurityCheck(
                check_id="missing-permission-check",
                condition=(
                    "users can reach records or functions that are not theirs, or "
                    "permissions are not checked"
                ),
                labels=(
                    "Component",
                    "Identity",
                    "Data flow",
                    "Data",
                ),
                category="elevation-of-privilege",
                directly_usable=True,
                evidence_query=(
                    "Authorization: validate permissions on every request and check access "
                    "to each object"
                ),
                evidence_terms=(
                    "*specific* object",
                    "permissions on every request",
                    "permission on every request",
                ),
                required_terms=(
                    (
                        "other users",
                        "another user",
                        "other customers",
                        "another customer",
                        "other patients",
                        "any record",
                        "any user",
                        "any customer",
                        "any account",
                        "all records",
                        "without checking",
                        "without a permission",
                        "without permission",
                        "without authorization",
                        "no authorization",
                        "no permission",
                        "permissions are not",
                        "permission is not",
                        "not checked",
                        "does not check",
                        "not authorized",
                        "of other",
                        "other people",
                        "changing the",
                        "editing the",
                        "guess",
                    ),
                ),
            ),
            SecurityCheck(
                check_id="shared-tenant-data",
                condition=(
                    "data of different customers or tenants is stored together without "
                    "being separated"
                ),
                labels=(
                    "Component",
                    "Network boundary",
                    "Data",
                    "Data flow",
                ),
                category="information-disclosure",
                directly_usable=False,
                evidence_query=(
                    "Multi-tenant data isolation: prevent one tenant from reading the data "
                    "of another tenant"
                ),
                evidence_terms=("tenant",),
                required_terms=(
                    (
                        "shared",
                        "same",
                        "together",
                        "mixed",
                        "common",
                        "not separated",
                        "no separation",
                        "without separation",
                        "not isolated",
                        "no isolation",
                        "without isolation",
                        "no tenant",
                        "one table",
                        "one database",
                    ),
                    ("tenant", "customer", "client", "compan", "organi", "subscriber", "partner"),
                ),
            ),
        ),
    ),
    SecurityTopic(
        title="Service credentials and secrets",
        open_question=("Where are service credentials stored, and how often are they replaced?"),
        checks=(
            SecurityCheck(
                check_id="static-credential",
                condition=("a key, token, or credential is long-lived, static, or not rotated"),
                labels=("Identity", "Component", "Integration"),
                category="spoofing",
                directly_usable=False,
                evidence_query=(
                    "Automated rotation of long-lived secrets and short-lived dynamic credentials"
                ),
                evidence_terms=("rotat", "refreshing authenticators"),
                required_terms=(
                    (
                        "long-lived",
                        "long lived",
                        "long-term",
                        "static",
                        "permanent",
                        "not rotated",
                        "never rotated",
                        "unrotated",
                        "no rotation",
                        "without rotation",
                        "never change",
                        "not changed",
                        "unchanged",
                        "never expire",
                        "not expire",
                        "no expiry",
                        "no expiration",
                        "without expiry",
                        "non-expiring",
                        "years",
                    ),
                ),
            ),
            SecurityCheck(
                check_id="embedded-credential",
                condition=(
                    "a password, key, or credential is stored inside code, a "
                    "code repository, a script, or a configuration file"
                ),
                labels=("Identity", "Component", "Integration"),
                category="information-disclosure",
                directly_usable=False,
                evidence_query=(
                    "No embedded static authenticators: never hardcode passwords, keys, or secrets "
                    "in applications, scripts, or source code"
                ),
                evidence_terms=("embedded unencrypted", "hardcod", "hard-cod", "hard cod"),
                required_terms=(
                    (
                        "embedded",
                        "hard-coded",
                        "hardcoded",
                        "hard coded",
                        "script",
                        "code",
                        "source",
                        "config",
                        "file",
                        "plaintext",
                        "plain text",
                        "repository",
                        "repo",
                        "environment variable",
                        "image",
                    ),
                ),
            ),
        ),
    ),
    SecurityTopic(
        title="Network exposure and segmentation",
        open_question=(
            "Which services are reachable from the internet, and what separates "
            "the internal networks?"
        ),
        checks=(
            SecurityCheck(
                check_id="exposed-admin",
                condition=(
                    "an admin console, database, or management interface is "
                    "reachable over the public internet"
                ),
                labels=("Network boundary", "Component", "Data flow"),
                category="elevation-of-privilege",
                directly_usable=True,
                affects_admin_access=True,
                evidence_query=(
                    "Route remote administrative access through managed access "
                    "control points and isolate management interfaces from the "
                    "internet"
                ),
                evidence_terms=(
                    "remote access",
                    "managed interface",
                    "management interface",
                    "managed access control",
                ),
                required_terms=(
                    (
                        "admin",
                        "manage",
                        "database",
                        "console",
                        "ssh",
                        "rdp",
                    ),
                    ("internet", "public", "remote", "exposed", "anywhere"),
                ),
            ),
            SecurityCheck(
                check_id="flat-network",
                condition=("different systems share one flat or unsegmented internal network"),
                labels=("Network boundary", "Component"),
                category="elevation-of-privilege",
                directly_usable=False,
                evidence_query=(
                    "Boundary protection: isolate system components in separate "
                    "subnetworks and limit lateral movement"
                ),
                evidence_terms=(
                    "boundary protection",
                    "subnetwork",
                    "segment",
                    "isolat",
                ),
                required_terms=(
                    (
                        "flat",
                        "unsegmented",
                        "not segmented",
                        "no segment",
                        "without segment",
                        "share",
                        "same network",
                        "same subnet",
                        "same vlan",
                        "single network",
                        "single subnet",
                        "one network",
                        "one subnet",
                        "no firewall",
                        "without firewall",
                        "not separated",
                        "no separation",
                    ),
                ),
            ),
        ),
    ),
    SecurityTopic(
        title="Data protection",
        open_question=(
            "How is sensitive data encrypted in transit and at rest, and how long is it kept?"
        ),
        checks=(
            SecurityCheck(
                check_id="unencrypted-connection",
                condition=("a connection is unencrypted, or uses plain FTP, HTTP, or Telnet"),
                labels=("Integration", "Network boundary", "Component", "Data flow"),
                category="information-disclosure",
                directly_usable=True,
                evidence_query=(
                    "Transmission confidentiality and integrity: cryptographic "
                    "protection to prevent disclosure during transmission"
                ),
                evidence_terms=("cryptographic", "encrypt", "tls"),
                required_terms=(
                    (
                        "unencrypted",
                        "not encrypted",
                        "without encryption",
                        "no encryption",
                        "without tls",
                        "no tls",
                        "cleartext",
                        "clear text",
                        "plain",
                        "http",
                        "ftp",
                        "telnet",
                    ),
                ),
            ),
            SecurityCheck(
                check_id="public-storage",
                condition="stored data or a storage service is open to the public",
                labels=("Component", "Network boundary", "Data flow"),
                category="information-disclosure",
                directly_usable=True,
                evidence_query=(
                    "Object storage access: avoid public access to stored "
                    "objects and serve them through authorized requests"
                ),
                evidence_terms=("object storage", "public access", "publicly"),
                required_terms=(
                    ("public", "anonymous", "open", "unauthenticated", "anyone"),
                    (
                        "storage",
                        "bucket",
                        "blob",
                        "container",
                        "file",
                        "folder",
                        "share",
                        "drive",
                        "database",
                        "backup",
                        "archive",
                        "data",
                        "document",
                        "record",
                        "image",
                        "photo",
                        "object",
                    ),
                ),
            ),
            SecurityCheck(
                check_id="unencrypted-storage",
                condition=("stored data, a disk, or a backup is not encrypted"),
                labels=(
                    "Component",
                    "Data",
                    "Data flow",
                ),
                category="information-disclosure",
                directly_usable=False,
                evidence_query=(
                    "Protection of information at rest: encrypt stored data and backups"
                ),
                evidence_terms=("at rest",),
                required_terms=(
                    (
                        "unencrypted",
                        "not encrypted",
                        "without encryption",
                        "no encryption",
                        "cleartext",
                        "clear text",
                        "plain text",
                        "plaintext",
                    ),
                ),
            ),
            SecurityCheck(
                check_id="outdated-encryption",
                condition=(
                    "a connection uses an old or weak encryption version such as SSL, TLS "
                    "1.0, or TLS 1.1"
                ),
                labels=(
                    "Integration",
                    "Network boundary",
                    "Component",
                    "Data flow",
                ),
                category="information-disclosure",
                directly_usable=False,
                evidence_query=(
                    "TLS protocol versions: support only strong protocols and disable "
                    "deprecated TLS versions"
                ),
                evidence_terms=(
                    "tls 1.3",
                    "tls 1.2",
                ),
                required_terms=(
                    (
                        "ssl",
                        "sslv2",
                        "sslv3",
                        "tls 1.0",
                        "tls 1.1",
                        "tls1.0",
                        "tls1.1",
                        "tlsv1.0",
                        "tlsv1.1",
                        "weak cipher",
                        "old cipher",
                        "outdated encryption",
                        "old encryption",
                        "weak encryption",
                    ),
                ),
            ),
        ),
    ),
    SecurityTopic(
        title="Third parties and component support",
        open_question=("What security terms, reviews, and exit plans cover each outside service?"),
        checks=(
            SecurityCheck(
                check_id="unsupported-component",
                condition=("a component is out of support, end of life, or no longer gets updates"),
                labels=("Component", "Integration"),
                category="tampering",
                directly_usable=False,
                evidence_query=(
                    "Unsupported system components: replace components when "
                    "support is no longer available from the vendor"
                ),
                evidence_terms=(
                    "unsupported system component",
                    "support for the components",
                    "no longer available",
                    "vendor support",
                    "in-house support",
                ),
                required_terms=(
                    (
                        "support",
                        "unsupported",
                        "end of life",
                        "end-of-life",
                        "eol",
                        "legacy",
                        "outdated",
                        "obsolete",
                        "deprecated",
                        "discontinued",
                        "unpatched",
                        "no longer",
                        "no updates",
                        "without updates",
                        "no patches",
                        "not patched",
                        "not updated",
                    ),
                ),
            ),
        ),
    ),
    SecurityTopic(
        title="Artificial intelligence",
        open_question=("Does any feature use an AI model, and what data does it receive?"),
        checks=(
            SecurityCheck(
                check_id="ai-untrusted-input",
                condition=(
                    "a language model (LLM), chatbot, or AI feature reads "
                    "messages, questions, documents, or other text that users supply"
                ),
                labels=("Component", "Data flow"),
                category="prompt-injection",
                directly_usable=True,
                evidence_query=(
                    "Prompt injection vulnerability in a large language model "
                    "from direct or indirect user input"
                ),
                evidence_terms=("prompt injection", "prompt-injection"),
                required_terms=(AI_TERMS,),
            ),
            SecurityCheck(
                check_id="ai-external-provider",
                condition=(
                    "data goes to a language model (LLM) or AI service that is "
                    "hosted or run by an outside provider"
                ),
                labels=("Integration", "Network boundary", "Data flow"),
                category="information-disclosure",
                directly_usable=False,
                evidence_query=(
                    "Sensitive information disclosure when an LLM-integrated "
                    "system exposes confidential data"
                ),
                evidence_terms=(
                    "sensitive information disclosure",
                    "external provider",
                ),
                required_terms=(AI_TERMS,),
            ),
        ),
    ),
    SecurityTopic(
        title="Logging and monitoring",
        open_question=(
            "Which security events are logged, who reviews them, and what triggers an alert?"
        ),
        checks=(
            SecurityCheck(
                check_id="missing-logging",
                condition=("a sign-in, event, or action is not logged, or nobody reviews the logs"),
                labels=(
                    "Component",
                    "Identity",
                    "Data",
                    "Data flow",
                ),
                category="repudiation",
                directly_usable=False,
                evidence_query=(
                    "Which events to log: authentication failures, authorization failures, and "
                    "use of administrative privileges"
                ),
                evidence_terms=(
                    "event logging",
                    "failures are logged",
                    "administrative privileges",
                    "log review",
                ),
                required_terms=(
                    (
                        "no log",
                        "no audit",
                        "no monitoring",
                        "no alert",
                        "not logged",
                        "not log",
                        "not monitored",
                        "not recorded",
                        "not reviewed",
                        "never reviewed",
                        "nobody reviews",
                        "no one reviews",
                        "nobody checks",
                        "logging is off",
                        "logging off",
                        "logging disabled",
                        "logging turned off",
                        "without logging",
                        "without audit",
                        "without monitoring",
                        "unmonitored",
                        "unlogged",
                    ),
                ),
            ),
            SecurityCheck(
                check_id="editable-logs",
                condition=("someone is able to change or delete log entries"),
                labels=(
                    "Component",
                    "Identity",
                    "Data",
                    "Data flow",
                ),
                category="repudiation",
                directly_usable=False,
                evidence_query=(
                    "Protection of audit information: protect logs from unauthorized "
                    "access, modification, and deletion"
                ),
                evidence_terms=(
                    "protection of audit",
                    "tamper",
                    "modification, and deletion",
                    "modification and deletion",
                ),
                excluded_terms=("nobody can", "no one can", "write-once", "immutable"),
                required_terms=(
                    (
                        "can edit",
                        "can change",
                        "can delete",
                        "can modify",
                        "can alter",
                        "can clear",
                        "can erase",
                        "can overwrite",
                        "can be edited",
                        "can be changed",
                        "can be deleted",
                        "can be modified",
                        "can be altered",
                        "can be cleared",
                        "can be erased",
                        "can be overwritten",
                        "editable",
                        "writable",
                        "delete access",
                        "write access",
                        "not protected",
                        "unprotected",
                    ),
                ),
            ),
        ),
    ),
    SecurityTopic(
        title="Resilience and recovery",
        open_question=(
            "How are backups tested, and how does the system handle overload or "
            "the loss of a dependency?"
        ),
        checks=(
            SecurityCheck(
                check_id="untested-backup",
                condition=("backups are missing or untested"),
                labels=(
                    "Component",
                    "Data",
                    "Data flow",
                ),
                category="denial-of-service",
                directly_usable=False,
                evidence_query=(
                    "Test backup information to verify media reliability and information "
                    "integrity by restoring it"
                ),
                evidence_terms=("backup",),
                required_terms=(
                    (
                        "no backup",
                        "not backed up",
                        "never backed up",
                        "without backup",
                        "without a backup",
                        "backups off",
                        "backup off",
                        "backups disabled",
                        "backups missing",
                        "not tested",
                        "never tested",
                        "untested",
                        "no restore test",
                        "never restored",
                        "not been tested",
                        "restore never",
                        "restores never",
                    ),
                ),
            ),
            SecurityCheck(
                check_id="single-point-of-failure",
                condition=("a component runs as a single copy with no failover or spare"),
                labels=(
                    "Component",
                    "Integration",
                    "Network boundary",
                ),
                category="denial-of-service",
                directly_usable=False,
                evidence_query=(
                    "High availability: redundancy and failover for critical servers and databases"
                ),
                evidence_terms=(
                    "redundancy and failover",
                    "redundant components",
                    "redundancy in critical",
                ),
                required_terms=(
                    (
                        "single",
                        "only one",
                        "one server",
                        "one instance",
                        "one copy",
                        "no failover",
                        "no replica",
                        "no redundan",
                        "no standby",
                        "no spare",
                        "not redundant",
                        "without failover",
                        "without redundan",
                        "without a spare",
                        "without standby",
                    ),
                ),
            ),
        ),
    ),
)

ALL_CHECKS: tuple[tuple[SecurityTopic, SecurityCheck], ...] = tuple(
    (topic, check) for topic in TOPICS for check in topic.checks
)
