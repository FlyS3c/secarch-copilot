"""Tests for threat-model workflow orchestration."""

import pytest

from app.core.auth import build_local_context
from app.models.requests import ThreatModelRequest
from app.models.responses import ThreatModel
from app.retrieval.service import RetrievedChunk
from app.workflows.threat_model import (
    build_threat_model_description,
    run_threat_model,
)


class FakeRetrievalService:
    """Return chunks by query without accessing Ollama or Chroma."""

    def __init__(self, results: dict[str, list[RetrievedChunk]]):
        self.results = results
        self.queries: list[str] = []

    def search(self, query, context, top_k):
        self.queries.append(query)
        return self.results[query]


def synthetic_request() -> ThreatModelRequest:
    return ThreatModelRequest(
        system_name="Synthetic Quantum Encryption Claim",
        purpose=(
            "Determine whether every component must use quantum-resistant encryption."
        ),
        components=["Web application", "REST API"],
        data_flows=["Web application to API"],
    )


def retrieved_chunk(chunk_id: str) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        text="Synthetic architecture guidance.",
        metadata={},
        distance=0.50,
        source_id="synthetic-source",
        page_or_section="page 1",
        source_version="1",
    )


def test_workflow_abstains_when_only_description_matches(monkeypatch) -> None:
    """Generic architecture matches must not hide an unsupported purpose."""

    def fail_if_called(*args, **kwargs):
        pytest.fail("Ollama must not be called without purpose evidence")

    monkeypatch.setattr(
        "app.workflows.threat_model.generate_threat_model",
        fail_if_called,
    )

    request = synthetic_request()
    retrieval_service = FakeRetrievalService(
        {
            request.purpose: [],
            build_threat_model_description(request): [retrieved_chunk("generic")],
        }
    )

    threat_model = run_threat_model(
        request=request,
        context=build_local_context("portfolio-demo", "security-architect"),
        retrieval_service=retrieval_service,
    )

    assert threat_model.threats == []
    assert "Insufficient authorized evidence" in threat_model.summary
    assert retrieval_service.queries == [request.purpose]


def test_workflow_uses_description_evidence_after_gate(monkeypatch) -> None:
    """A supported purpose continues with full-description evidence."""

    def fake_generate_threat_model(**kwargs):
        return ThreatModel.model_validate(
            {
                "summary": "Synthetic threat model completed.",
                "assumptions": [],
                "missing_information": [],
                "assets": ["Synthetic data"],
                "trust_boundaries": ["Web application to API"],
                "threats": [
                    {
                        "threat_id": "TM-001",
                        "category": "spoofing",
                        "threat": "An attacker could impersonate a user.",
                        "affected_assets": ["Synthetic data"],
                        "severity": "high",
                        "mitigation": "Require strong authentication.",
                        "residual_risk": "Sessions could still be stolen.",
                        "citations": [
                            {
                                "source_id": "synthetic-source",
                                "chunk_id": "description",
                                "page_or_section": "page 1",
                            }
                        ],
                        "human_review_required": True,
                    }
                ],
                "residual_risk_questions": [],
                "limitations": ["Human review is required."],
            }
        )

    monkeypatch.setattr(
        "app.workflows.threat_model.generate_threat_model",
        fake_generate_threat_model,
    )

    request = synthetic_request()
    description = build_threat_model_description(request)
    retrieval_service = FakeRetrievalService(
        {
            request.purpose: [retrieved_chunk("purpose")],
            description: [retrieved_chunk("description")],
        }
    )

    threat_model = run_threat_model(
        request=request,
        context=build_local_context("portfolio-demo", "security-architect"),
        retrieval_service=retrieval_service,
    )

    assert threat_model.threats[0].citations[0].chunk_id == "description"
    assert retrieval_service.queries == [request.purpose, description]
