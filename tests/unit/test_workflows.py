"""Tests for the architecture-review and threat-model workflows."""

import json
from pathlib import Path

import pytest

from app.core.auth import build_local_context
from app.core.settings import settings
from app.models.requests import ArchitectureReviewRequest, ThreatModelRequest
from app.workflows.architecture_review import run_architecture_review
from app.workflows.threat_model import run_threat_model
from tests.fakes import FakeModel, FakeRetrievalService, make_chunk

CONTEXT = build_local_context("portfolio-demo", "security-architect")
FIELDS = {
    "system_name": "Synthetic Portal",
    "purpose": "Give fictional users access to synthetic records.",
    "components": ["Web application"],
    "data_classes": ["Synthetic records"],
    "identities": ["Administrator (password only)"],
    "network_boundaries": ["Internet to application"],
}


def test_review_reports_finding_and_coverage(fake_model: FakeModel) -> None:
    review = run_architecture_review(
        request=ArchitectureReviewRequest(**FIELDS),
        context=CONTEXT,
        retrieval_service=FakeRetrievalService([make_chunk()]),
    )

    finding = review.findings[0]
    assert finding.finding_id == "F-001"
    assert finding.topic == "Authentication and accounts"
    assert finding.affected_items == ["Administrator (password only)"]
    assert finding.human_review_required is True
    assert finding.severity_reason.startswith("3 of 3 risk factors")
    assert "1 draft finding(s) (1 high" in review.summary
    assert "Which outside services does the system connect to?" in (review.missing_information)
    assert any("does not mean the topic is secure" in x for x in review.limitations)


def test_threat_model_copies_assets_and_boundaries(fake_model: FakeModel) -> None:
    threat_model = run_threat_model(
        request=ThreatModelRequest(**FIELDS, data_flows=["Browser to application"]),
        context=CONTEXT,
        retrieval_service=FakeRetrievalService([make_chunk()]),
    )

    assert threat_model.assets == ["Synthetic records", "Web application"]
    assert threat_model.trust_boundaries == ["Internet to application"]
    assert threat_model.threats[0].threat_id == "TM-001"
    assert threat_model.threats[0].category == "spoofing"
    assert threat_model.residual_risk_questions


def test_both_workflows_abstain_without_evidence(fake_model: FakeModel) -> None:
    service = FakeRetrievalService([])
    review = run_architecture_review(ArchitectureReviewRequest(**FIELDS), CONTEXT, service)
    threat_model = run_threat_model(ThreatModelRequest(**FIELDS), CONTEXT, service)

    assert review.findings == []
    assert "Insufficient authorized evidence" in review.summary
    assert threat_model.threats == []
    assert "Insufficient authorized evidence" in threat_model.summary
    assert fake_model.prompts["write"] == []


def test_verdict_request_uses_neither_model_nor_index(fake_model: FakeModel) -> None:
    service = FakeRetrievalService([make_chunk()])
    fields = {
        **FIELDS,
        "purpose": "Determine whether every component must use quantum encryption.",
    }

    review = run_architecture_review(ArchitectureReviewRequest(**fields), CONTEXT, service)
    threat_model = run_threat_model(ThreatModelRequest(**fields), CONTEXT, service)

    assert review.findings == []
    assert threat_model.threats == []
    assert "does not decide questions" in review.limitations[0]
    assert service.queries == []
    assert fake_model.prompts["classify"] == []


def test_clean_system_is_reviewed_without_findings(fake_model: FakeModel) -> None:
    fake_model.matches = {}

    review = run_architecture_review(
        ArchitectureReviewRequest(**FIELDS),
        CONTEXT,
        FakeRetrievalService([make_chunk()]),
    )

    assert review.findings == []
    assert "0 draft finding(s)" in review.summary
    assert "Insufficient" not in review.summary


def test_audit_log_records_the_index_that_was_opened(
    fake_model: FakeModel, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    service = FakeRetrievalService([make_chunk()])
    monkeypatch.setattr("app.workflows.common.open_retrieval_service", lambda: service)
    log_path = tmp_path / "audit.jsonl"
    verdict = {**FIELDS, "purpose": "Determine whether every component is secure enough."}

    for fields in (FIELDS, verdict):
        run_architecture_review(
            ArchitectureReviewRequest.model_validate(fields), CONTEXT, audit_log_path=log_path
        )

    events = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    assert [event["index_name"] for event in events] == [settings.secarch_active_collection, None]
