"""Build a draft architecture review from the system analysis."""

from pathlib import Path

from app.analysis.engine import AnalysisResult, EvidenceSearch
from app.core.auth import UserContext
from app.models.requests import ArchitectureReviewRequest
from app.models.responses import ArchitectureReview, Finding
from app.workflows.common import (
    describe_coverage,
    missing_information,
    run_workflow,
    summarize,
)


def build_abstention_review(limitation: str) -> ArchitectureReview:
    """Return a safe response when no review can be produced."""

    return ArchitectureReview(
        summary=(
            "Insufficient authorized evidence was available to complete the architecture review."
        ),
        assumptions=[],
        missing_information=["A system description that approved reference material can address."],
        findings=[],
        limitations=[limitation],
    )


def run_architecture_review(
    request: ArchitectureReviewRequest,
    context: UserContext,
    retrieval_service: EvidenceSearch | None = None,
    request_id: str | None = None,
    audit_log_path: Path | None = None,
) -> ArchitectureReview:
    """Run the evidence-checked architecture review."""

    def build_result(analysis: AnalysisResult) -> ArchitectureReview:
        return ArchitectureReview(
            summary=summarize(request, analysis),
            assumptions=[],
            missing_information=missing_information(request, analysis),
            findings=[
                Finding(
                    finding_id=f"F-{number:03d}",
                    topic=finding.topic.title,
                    affected_items=list(finding.system_items),
                    risk=finding.risk,
                    severity=finding.severity.level,
                    severity_reason=finding.severity.reason,
                    recommendation=finding.recommendation,
                    citations=[finding.citation],
                )
                for number, finding in enumerate(analysis.findings, start=1)
            ],
            limitations=describe_coverage(analysis),
        )

    return run_workflow(
        workflow="architecture_review",
        request=request,
        context=context,
        build_result=build_result,
        build_abstention=build_abstention_review,
        retrieval_service=retrieval_service,
        request_id=request_id,
        audit_log_path=audit_log_path,
    )
