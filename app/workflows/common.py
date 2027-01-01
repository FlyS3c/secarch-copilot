"""Shared orchestration, abstention, and auditing for both workflows."""

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Literal
from uuid import UUID, uuid4

import chromadb

from app.analysis.engine import (
    AnalysisResult,
    EvidenceSearch,
    ModelBusyError,
    ModelTimeoutError,
    analyze_system,
    is_verdict_request,
)
from app.analysis.topics import ALL_CHECKS
from app.core.audit import AuditEvent, write_audit_event
from app.core.auth import UserContext
from app.core.chroma import build_chroma_settings
from app.core.settings import settings
from app.models.requests import ArchitectureReviewRequest
from app.retrieval.service import RetrievalService

logger = logging.getLogger(__name__)

WorkflowName = Literal["architecture_review", "threat_model"]

VERDICT_LIMITATION = (
    "The purpose asks for a ruling instead of describing a system. This tool "
    "drafts findings and does not decide questions. Describe what the system "
    "does and who uses it."
)
EVIDENCE_LIMITATION = "The evidence threshold was not met for any detected weakness."

OPTIONAL_FIELDS = {
    "data_classes": "Which types of data does the system handle?",
    "identities": "Which people and services sign in, and how?",
    "integrations": "Which outside services does the system connect to?",
    "network_boundaries": "Which networks and trust boundaries exist?",
    "data_flows": "How does data move between the components?",
}


def open_retrieval_service() -> RetrievalService:
    """Open the configured, access-filtered evidence collection."""

    client = chromadb.PersistentClient(
        path=str(settings.chroma_path),
        settings=build_chroma_settings(),
    )

    return RetrievalService(
        collection=client.get_collection(
            name=settings.secarch_active_collection,
            embedding_function=None,
        ),
        embedding_model=settings.embedding_model,
        max_distance=settings.secarch_max_distance,
        ollama_host=settings.ollama_host,
        request_timeout_seconds=settings.request_timeout_seconds,
    )


def missing_information(
    request: ArchitectureReviewRequest,
    analysis: AnalysisResult,
) -> list[str]:
    """Ask about empty fields and about topics the description did not settle."""

    empty = [
        question
        for name, question in OPTIONAL_FIELDS.items()
        if hasattr(request, name) and not getattr(request, name)
    ]

    return empty + analysis.questions


def describe_coverage(analysis: AnalysisResult) -> list[str]:
    """State exactly what the draft does and does not cover."""

    lines = [
        (
            "Only weaknesses stated in the description can be found. No finding "
            "on a topic does not mean the topic is secure."
        ),
        "Citations show related guidance. Check that each excerpt supports the claim.",
    ]

    if analysis.unchecked_labels:
        lines.append(
            "Not checked, because the model did not finish: "
            + ", ".join(analysis.unchecked_labels)
            + "."
        )

    lines += [f"Possible weakness without a finding: {entry}." for entry in analysis.unwritten]

    return lines


def summarize(request: ArchitectureReviewRequest, analysis: AnalysisResult) -> str:
    """Build the summary from counted facts, not from model text."""

    severities = [finding.severity.level for finding in analysis.findings]
    counts = ", ".join(f"{severities.count(level)} {level}" for level in ("high", "medium", "low"))

    return (
        f"{request.system_name.strip()}: {len(severities)} draft finding(s) "
        f"({counts}). {len(ALL_CHECKS)} security checks were compared with the "
        "description. Severity follows fixed rules and is a starting point for the reviewer."
    )


def run_workflow[ResultT](
    *,
    workflow: WorkflowName,
    request: ArchitectureReviewRequest,
    context: UserContext,
    build_result: Callable[[AnalysisResult], ResultT],
    build_abstention: Callable[[str], ResultT],
    retrieval_service: EvidenceSearch | None,
    request_id: str | None,
    audit_log_path: Path | None,
) -> ResultT:
    """Analyze a system and always record a metadata-only audit event."""

    started_at = perf_counter()
    audit_request_id = UUID(request_id) if request_id else uuid4()
    analysis = AnalysisResult()
    index_name: str | None = None
    audit_result: Literal["success", "abstained", "error"] = "error"
    error_category: str | None = "unhandled_error"

    try:
        if is_verdict_request(request.purpose):
            result = build_abstention(VERDICT_LIMITATION)
            audit_result = "abstained"
        else:
            if retrieval_service is None:
                retrieval_service = open_retrieval_service()
                index_name = settings.secarch_active_collection

            analysis = analyze_system(
                request=request,
                context=context,
                retrieval_service=retrieval_service,
            )

            # Weaknesses were detected, but the corpus supports none of them.
            if analysis.unwritten and len(analysis.unwritten) == analysis.without_evidence_count:
                result = build_abstention(EVIDENCE_LIMITATION)
                audit_result = "abstained"
            else:
                result = build_result(analysis)
                audit_result = "success"

        error_category = None
        logger.info(
            "workflow_finished workflow=%s result=%s evidence_count=%d "
            "finding_count=%d unwritten_count=%d",
            workflow,
            audit_result,
            len(analysis.chunks),
            len(analysis.findings),
            len(analysis.unwritten),
        )

        return result

    except ModelBusyError:
        error_category = "model_busy"
        raise
    except ModelTimeoutError:
        error_category = "model_timeout"
        raise
    except ValueError:
        audit_result = "error"
        error_category = "validation_error"
        raise
    finally:
        if audit_log_path is not None:
            try:
                write_audit_event(
                    AuditEvent(
                        request_id=audit_request_id,
                        timestamp_utc=datetime.now(UTC),
                        workflow=workflow,
                        tenant=context.tenant,
                        role=context.role,
                        policy_decision="allowed",
                        source_ids=sorted({chunk.source_id for chunk in analysis.chunks.values()}),
                        index_name=index_name,
                        retrieved_chunk_count=len(analysis.chunks),
                        latency_ms=int((perf_counter() - started_at) * 1000),
                        result=audit_result,
                        error_category=error_category,
                    ),
                    audit_log_path,
                )
            except OSError:
                logger.exception(
                    "audit_event_write_failed request_id=%s",
                    audit_request_id,
                )
