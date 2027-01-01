"""Build a draft threat model from the system analysis."""

from pathlib import Path

from app.analysis.engine import AnalysisResult, EvidenceSearch
from app.core.auth import UserContext
from app.models.requests import ThreatModelRequest
from app.models.responses import Threat, ThreatModel
from app.workflows.common import (
    describe_coverage,
    missing_information,
    run_workflow,
    summarize,
)

RESIDUAL_RISK = "Not assessed. The reviewer must judge the risk left after mitigation."


def build_abstention_threat_model(limitation: str) -> ThreatModel:
    """Return a safe result when no threat model can be produced."""

    return ThreatModel(
        summary=("Insufficient authorized evidence was available to complete the threat model."),
        assumptions=[],
        missing_information=["A system description that approved reference material can address."],
        assets=[],
        trust_boundaries=[],
        threats=[],
        residual_risk_questions=[],
        limitations=[limitation],
    )


def run_threat_model(
    request: ThreatModelRequest,
    context: UserContext,
    retrieval_service: EvidenceSearch | None = None,
    request_id: str | None = None,
    audit_log_path: Path | None = None,
) -> ThreatModel:
    """Run the evidence-checked threat model."""

    def build_result(analysis: AnalysisResult) -> ThreatModel:
        return ThreatModel(
            summary=summarize(request, analysis),
            assumptions=[],
            missing_information=missing_information(request, analysis),
            # Copied from the request, so the model cannot omit or invent them.
            assets=[*request.data_classes, *request.components],
            trust_boundaries=list(request.network_boundaries),
            threats=[
                Threat(
                    threat_id=f"TM-{number:03d}",
                    category=finding.check.category,
                    threat=finding.risk,
                    affected_assets=list(finding.system_items),
                    severity=finding.severity.level,
                    severity_reason=finding.severity.reason,
                    mitigation=finding.recommendation,
                    residual_risk=RESIDUAL_RISK,
                    citations=[finding.citation],
                )
                for number, finding in enumerate(analysis.findings, start=1)
            ],
            residual_risk_questions=[
                f"Who owns the remaining risk for: {'; '.join(finding.system_items)}?"
                for finding in analysis.findings
                if finding.severity.level == "high"
            ][:20],
            limitations=describe_coverage(analysis),
        )

    return run_workflow(
        workflow="threat_model",
        request=request,
        context=context,
        build_result=build_result,
        build_abstention=build_abstention_threat_model,
        retrieval_service=retrieval_service,
        request_id=request_id,
        audit_log_path=audit_log_path,
    )
