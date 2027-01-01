"""Tests for planted-weakness scoring."""

from scripts.run_model_evaluation import matched_weaknesses

WEAKNESSES = [{"id": "shared-admin", "terms": [["shared"], ["admin", "support"]]}]


def test_one_finding_must_contain_every_term_group() -> None:
    assert matched_weaknesses(["Shared ADMIN account"], WEAKNESSES) == {
        "shared-admin": True
    }
    # Terms spread over two findings do not count.
    assert matched_weaknesses(["shared network", "admin MFA"], WEAKNESSES) == {
        "shared-admin": False
    }
