"""Rate each finding with fixed rules, so that a reviewer can check the result.

The model rated almost every finding as high, which did not help anyone decide what
to fix first. Three yes-or-no facts are counted instead: 2 or 3 give high, 1 gives
medium, and 0 gives low. Missing information counts toward a higher rating.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from app.analysis.topics import SecurityCheck
from app.models.responses import Severity

PRIVILEGED_ACCESS = re.compile(
    r"\b(?:admin\w*|root|super ?users?|dba|owner|unrestricted|unlimited"
    r"|full(?: \w+)? (?:access|control|rights|permissions))\b",
    re.IGNORECASE,
)
DENIED_PRIVILEGE = re.compile(
    r"\b(?:no|non|not|without)[ -](?:an? )?(?:admin\w*|root|full(?: \w+)? \w+)",
    re.IGNORECASE,
)
PUBLIC_DATA = re.compile(r"\b(?:public|published)\b", re.IGNORECASE)
NOT_PUBLIC = re.compile(
    r"\b(?:non|not|never|un)[ -]?(?:yet )?(?:public|published)\b", re.IGNORECASE
)


@dataclass(frozen=True)
class SeverityRating:
    level: Severity
    score: int
    reason: str


def find_sensitive_data(data_classes: Sequence[str]) -> str | None:
    """Return the first data type that is not marked as public."""

    for name in data_classes:
        if NOT_PUBLIC.search(name) or not PUBLIC_DATA.search(name):
            return name

    return None


def rate_severity(
    check: SecurityCheck,
    affected: Sequence[str],
    data_classes: Sequence[str],
) -> SeverityRating:
    """Count the facts that raise the severity and explain each one."""

    stated_data = [name.strip() for name in data_classes if name.strip()]
    sensitive = find_sensitive_data(stated_data)
    privileged = check.affects_admin_access or any(
        PRIVILEGED_ACCESS.search(DENIED_PRIVILEGE.sub("", item)) for item in affected
    )
    facts = [
        (
            check.directly_usable,
            "an attacker can use it directly",
            "another failure is needed first",
        ),
        (
            privileged,
            "it involves administrator or full access",
            "no administrator access is mentioned",
        ),
        (
            sensitive is not None or not stated_data,
            f'the system handles data not marked as public ("{sensitive}")'
            if sensitive
            else "no data types were given, so the data is treated as sensitive",
            "all listed data is marked as public",
        ),
    ]
    score = sum(applies for applies, _, _ in facts)
    level: Severity = "high" if score >= 2 else "medium" if score == 1 else "low"
    details = "; ".join(raises if applies else lowers for applies, raises, lowers in facts)

    return SeverityRating(
        level=level,
        score=score,
        reason=f"{score} of 3 risk factors: {details}.",
    )
