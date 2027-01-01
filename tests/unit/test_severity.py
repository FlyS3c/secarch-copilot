"""Tests for the fixed severity rules."""

import pytest

from app.analysis.severity import rate_severity
from app.analysis.topics import ALL_CHECKS

CHECKS = {check.check_id: check for _, check in ALL_CHECKS}
HEALTH = ["Public help pages", "Patient health records"]
PUBLIC = ["Public policy documents"]


@pytest.mark.parametrize(
    ("check_id", "item", "data", "expected"),
    [
        ("exposed-admin", "Admin console over the internet", HEALTH, "high"),
        ("weak-sign-in", "Patient (password, MFA optional)", HEALTH, "high"),
        ("shared-account", "Support agent (shared administrator account)", HEALTH, "high"),
        ("excess-privilege", "Database operator (standing full access)", HEALTH, "high"),
        ("static-credential", "API account (long-lived key)", HEALTH, "medium"),
        ("flat-network", "All servers share one flat network", HEALTH, "medium"),
        ("weak-sign-in", "Reader (password only)", PUBLIC, "medium"),
        ("exposed-admin", "Database port open to the internet", PUBLIC, "high"),
        ("static-credential", "Reader job (long-lived key)", PUBLIC, "low"),
    ],
)
def test_severity_follows_the_rules(
    check_id: str, item: str, data: list[str], expected: str
) -> None:
    assert rate_severity(CHECKS[check_id], [item], data).level == expected


def test_missing_data_types_count_as_sensitive() -> None:
    rating = rate_severity(CHECKS["static-credential"], ["Job (long-lived key)"], [" "])

    assert rating.level == "medium"
    assert "no data types were given" in rating.reason


@pytest.mark.parametrize("name", ["Non-public reports", "Unpublished results", "Not public"])
def test_denied_public_label_is_not_public(name: str) -> None:
    rating = rate_severity(CHECKS["static-credential"], ["Job (long-lived key)"], [name])

    assert rating.level == "medium"


def test_denied_admin_rights_do_not_raise_severity() -> None:
    item = "Reader (long-lived key, no admin rights)"

    assert rate_severity(CHECKS["static-credential"], [item], PUBLIC).level == "low"


def test_reason_names_every_factor() -> None:
    reason = rate_severity(CHECKS["static-credential"], ["Job (static key)"], HEALTH).reason

    assert reason.startswith("1 of 3 risk factors:")
    assert "another failure is needed first" in reason
    assert "no administrator access is mentioned" in reason
    assert '"Patient health records"' in reason
