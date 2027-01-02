"""Find weaknesses the user described, then write each one up with evidence.

Step 1 classifies the supplied statements against fixed checks. Step 2 confirms
each match, because models over-report. Step 3 makes one call per confirmed check.
Code, not the model, decides which checks run, which evidence is searched, which
citation is attached, and how severe a finding is.
"""

import logging
import math
import re
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from threading import BoundedSemaphore
from time import perf_counter
from typing import Any, Literal, Protocol

import httpx
import ollama
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from app.analysis.severity import SeverityRating, rate_severity
from app.analysis.topics import ALL_CHECKS, TOPICS, SecurityCheck, SecurityTopic
from app.core.auth import UserContext
from app.core.settings import settings
from app.models.requests import ArchitectureReviewRequest, ThreatModelRequest
from app.models.responses import Citation
from app.prompts.topic_analysis import (
    build_classification_prompt,
    build_confirmation_prompt,
    build_finding_prompt,
)
from app.retrieval.service import RetrievedChunk

logger = logging.getLogger(__name__)

MAX_CANDIDATE_CHUNKS = 8
# Normal answers use about 150 tokens. This stops a runaway answer early.
MAX_ANSWER_TOKENS = 700
EXCERPT_CHARS = 400

PAGE_FURNITURE = re.compile(
    r"NIST SP 800-53, REV\. 5 SECURITY AND PRIVACY CONTROLS FOR INFORMATION "
    r"SYSTEMS AND ORGANIZATIONS|_{10,}|CHAPTER [A-Z]+ PAGE \d+"
    r"|This publication is available free of charge from: \S+"
    r"|Page \d+ genai\.owasp\.org"
)

# The model may not make decisions that belong to the human reviewer.
PROHIBITED_CLAIMS = re.compile(
    r"architecture (?:is |has been )?approved|approve the architecture"
    r"|risks? (?:is|are|has been|have been) accepted"
    r"|(?:fully|is|are) (?:non-?)?compliant",
    re.IGNORECASE,
)

# A request for a verdict is out of scope. Retrieval distance cannot detect it:
# such requests score as close to the corpus as ordinary system descriptions.
VERDICT_REQUEST = re.compile(
    r"^\W*(?:please\s+)?(?:determine|decide|confirm|verify|certify|prove|assess"
    r"|evaluate|establish|state|tell me)\s+(?:whether|if|that)\b"
    r"|^\W*(?:is|are|does|do|must|should|can)\b[^.]*\?",
    re.IGNORECASE,
)


class ModelBusyError(RuntimeError):
    """Raised when the local model is already processing a request."""


class ModelTimeoutError(RuntimeError):
    """Raised when no topic finished within the time limits."""


class ModelOutputError(ValueError):
    """Raised when no topic produced a usable model response."""


class EvidenceSearch(Protocol):
    def search(self, query: str, context: UserContext, top_k: int) -> list[RetrievedChunk]: ...


class DraftFinding(BaseModel):
    """One finding as written by the model, before any check."""

    model_config = ConfigDict(extra="forbid")

    weakness: str = Field(min_length=10, max_length=600)
    impact: str = Field(min_length=10, max_length=600)
    recommendation: str = Field(min_length=20, max_length=1300)


@dataclass(frozen=True)
class VerifiedFinding:
    """A finding whose system items and citation were set by the app."""

    topic: SecurityTopic
    check: SecurityCheck
    system_items: tuple[str, ...]
    risk: str
    severity: SeverityRating
    recommendation: str
    citation: Citation


@dataclass
class AnalysisResult:
    findings: list[VerifiedFinding] = field(default_factory=list)
    questions: list[str] = field(default_factory=list)
    chunks: dict[str, RetrievedChunk] = field(default_factory=dict)
    classified_labels: list[str] = field(default_factory=list)
    # Input groups the model did not classify, so nothing in them was checked.
    unchecked_labels: list[str] = field(default_factory=list)
    # Weaknesses that were detected but could not be written up, with the reason.
    unwritten: list[str] = field(default_factory=list)
    without_evidence_count: int = 0


_model_semaphore = BoundedSemaphore(settings.max_concurrent_model_requests)

EmbedFunction = Callable[[list[str]], list[list[float]]]


@contextmanager
def model_slot() -> Iterator[None]:
    """Reserve the local model for one whole request, or fail immediately."""

    if not _model_semaphore.acquire(blocking=False):
        raise ModelBusyError("The local model is already processing a request")

    try:
        yield
    finally:
        _model_semaphore.release()


def is_verdict_request(purpose: str) -> bool:
    """Return True when the purpose asks for a ruling, not a system review."""

    return VERDICT_REQUEST.search(purpose) is not None


def list_system_items(
    request: ArchitectureReviewRequest,
) -> list[tuple[str, str]]:
    """Return every supplied fact with a label, in a stable order."""

    groups: list[tuple[str, list[str]]] = [
        ("Component", request.components),
        ("Data", request.data_classes),
        ("Identity", request.identities),
        ("Integration", request.integrations),
        ("Network boundary", request.network_boundaries),
    ]

    if isinstance(request, ThreatModelRequest):
        groups.append(("Data flow", request.data_flows))

    return [(label, value.strip()) for label, values in groups for value in values if value.strip()]


def build_system_description(request: ArchitectureReviewRequest) -> str:
    """Build a bounded description with one labelled line per fact."""

    lines = [
        f"System name: {request.system_name.strip()}",
        f"Purpose: {request.purpose.strip()}",
    ]
    lines += [f"[{label}] {value}" for label, value in list_system_items(request)]
    description = "\n".join(lines)

    if len(description) > settings.max_input_chars:
        raise ValueError(
            f"Combined architecture description exceeds {settings.max_input_chars} characters"
        )

    return description


def is_bibliography(chunk: RetrievedChunk) -> bool:
    """Reference lists match topics by title but contain no guidance."""

    return (
        re.match(r"[\d.\s]*(?:references|related)\b", chunk.page_or_section, re.IGNORECASE)
        is not None
        or len(re.findall(r"https?://", chunk.text)) >= 4
    )


def clean_text(text: str) -> str:
    """Remove page headers and footers that carry no guidance."""

    return " ".join(PAGE_FURNITURE.sub(" ", " ".join(text.split())).split())


def best_excerpt(text: str, finding_text: str, key_terms: Sequence[str] = ()) -> str:
    """Return the part of a passage closest to a finding and its key terms."""

    words = set(re.findall(r"[a-z]{4,}", finding_text.lower()))
    cleaned = clean_text(text)
    starts = [0, *(match.end() for match in re.finditer(r"[.!?;]\s+", cleaned))]
    windows = [cleaned[start : start + EXCERPT_CHARS] for start in starts]

    return max(
        windows,
        key=lambda window: (
            any(term in window.lower() for term in key_terms),
            len(words & set(re.findall(r"[a-z]{4,}", window.lower()))),
        ),
    )


def is_on_subject(check: SecurityCheck, chunk: RetrievedChunk) -> bool:
    """Return True when a passage uses the key terms of a check."""

    text = clean_text(chunk.text).lower()

    return any(term in text for term in check.evidence_terms)


def search_evidence(
    check: SecurityCheck,
    context: UserContext,
    retrieval_service: EvidenceSearch,
) -> list[RetrievedChunk]:
    """Return the closest authorized guidance for one check."""

    candidates = retrieval_service.search(
        query=check.evidence_query,
        context=context,
        top_k=MAX_CANDIDATE_CHUNKS,
    )
    guidance = [chunk for chunk in candidates if not is_bibliography(chunk)]
    on_subject = [chunk for chunk in guidance if is_on_subject(check, chunk)]

    return (on_subject or guidance)[: settings.evidence_per_check]


def call_model(prompt: str, schema: dict[str, Any], deadline: float) -> str:
    """Make one structured model call, and retry once if it stalls."""

    try:
        return call_model_once(prompt, schema, deadline)
    except httpx.TimeoutException:
        logger.warning("model_call_retry")
        return call_model_once(prompt, schema, deadline)


def call_model_once(prompt: str, schema: dict[str, Any], deadline: float) -> str:
    """Make one structured model call within the remaining time."""

    remaining = deadline - perf_counter()

    if remaining <= 0:
        raise httpx.ReadTimeout("The workflow time limit was reached")

    response = ollama.Client(
        host=settings.ollama_host,
        timeout=min(remaining, settings.request_timeout_seconds),
    ).chat(
        model=settings.generation_model,
        messages=[{"role": "user", "content": prompt}],
        format=schema,
        # Hidden reasoning would multiply the run time on a CPU.
        think=False,
        options={
            "temperature": 0,
            "num_predict": min(settings.max_output_tokens, MAX_ANSWER_TOKENS),
            "num_ctx": settings.model_context_tokens,
        },
    )

    if not response.message.content:
        raise ValueError("Ollama returned an empty response")

    return response.message.content


def classify_items(
    items: Sequence[tuple[str, str]],
    label: str,
    deadline: float,
) -> dict[str, list[str]]:
    """Return the matching statements for each check that applies to a label."""

    conditions = {
        check.check_id: check.condition for _, check in ALL_CHECKS if label in check.labels
    }
    statements = {
        f"S{number}": value
        for number, (item_label, value) in enumerate(items, start=1)
        if item_label == label
    }
    # The model can only answer with IDs that exist.
    schema = {
        "type": "object",
        "properties": {
            key: {
                "type": "array",
                "items": {"type": "string", "enum": list(conditions)},
            }
            for key in statements
        },
        "required": list(statements),
    }
    content = call_model(build_classification_prompt(statements, conditions), schema, deadline)
    answers = TypeAdapter(dict[str, list[str]]).validate_json(content)

    if set(answers) != set(statements) or any(
        check_id not in conditions for matched in answers.values() for check_id in matched
    ):
        raise ValueError("The model returned an unknown statement or check")

    return {
        check_id: [value for key, value in statements.items() if check_id in answers[key]]
        for check_id in conditions
        if any(check_id in matched for matched in answers.values())
    }


def contains_term(statement: str, term: str) -> bool:
    """Match a term at the start of a word, and short terms as whole words.

    This way "admin" matches "administrator", but "ai" does not match "airline".
    """

    ending = r"\b" if len(term) <= 4 else ""

    return re.search(rf"\b{re.escape(term)}{ending}", statement, re.IGNORECASE) is not None


def has_required_terms(check: SecurityCheck, statement: str) -> bool:
    """Return True when a statement uses the words this check depends on."""

    if any(contains_term(statement, term) for term in check.excluded_terms):
        return False

    return all(
        any(contains_term(statement, term) for term in group) for group in check.required_terms
    )


def confirm_matches(
    detected: dict[str, list[str]],
    deadline: float,
) -> dict[str, list[str]]:
    """Drop matches where the statement does not actually say the condition.

    Each match gets its own question. When several were asked together, the
    answer for one statement changed with the others in the list.
    """

    checks = {check.check_id: check for _, check in ALL_CHECKS}
    schema = {
        "type": "object",
        "properties": {
            "answer": {"type": "string", "enum": ["stated", "not stated"]},
        },
        "required": ["answer"],
    }
    confirmed: dict[str, list[str]] = {}

    for check_id, statements in detected.items():
        check = checks[check_id]

        for statement in dict.fromkeys(statements):
            if not has_required_terms(check, statement):
                continue

            content = call_model(
                build_confirmation_prompt(statement, check.condition),
                schema,
                deadline,
            )
            reply = TypeAdapter(
                dict[Literal["answer"], Literal["stated", "not stated"]]
            ).validate_json(content)

            if "answer" not in reply:
                raise ValueError("The model did not answer the claim")

            if reply["answer"] == "stated":
                confirmed.setdefault(check_id, []).append(statement)

    return confirmed


def finding_schema() -> dict[str, Any]:
    """Return the finding schema without length limits.

    Ollama's grammar compiler has rejected them before (see
    docs/evaluation-report.md, section 7). Pydantic still enforces them.
    """

    schema = DraftFinding.model_json_schema()

    for definition in schema["properties"].values():
        definition.pop("minLength", None)
        definition.pop("maxLength", None)

    return schema


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed text with the same local model that built the index."""

    response = ollama.Client(
        host=settings.ollama_host,
        timeout=settings.request_timeout_seconds,
    ).embed(model=settings.embedding_model, input=texts)

    return [list(vector) for vector in response["embeddings"]]


def cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    norms = math.hypot(*left) * math.hypot(*right)

    if norms == 0:
        return 0.0

    return sum(a * b for a, b in zip(left, right, strict=True)) / norms


def select_citation(
    check: SecurityCheck,
    draft: DraftFinding,
    chunks: Sequence[RetrievedChunk],
    embed: EmbedFunction,
) -> Citation | None:
    """Cite the retrieved passage closest to the finding, if close enough.

    Small models often name the wrong passage. Similarity shows that finding and
    passage are about the same subject; it does not prove that the passage
    supports the claim, so the excerpt is returned for the human reviewer.
    """

    finding_text = f"{draft.weakness} {draft.recommendation}"
    finding_vector, *chunk_vectors = embed([finding_text, *(chunk.text for chunk in chunks)])
    scores = [cosine_similarity(finding_vector, vector) for vector in chunk_vectors]
    best = max(range(len(chunks)), key=scores.__getitem__)

    chunk = chunks[best]

    # Similarity alone separates right from wrong passages poorly, so it only
    # decides for passages that do not use the key terms of the check.
    if not is_on_subject(check, chunk) and scores[best] < settings.min_citation_similarity:
        return None

    return Citation(
        source_id=chunk.source_id,
        chunk_id=chunk.chunk_id,
        page_or_section=chunk.page_or_section,
        excerpt=best_excerpt(chunk.text, finding_text, check.evidence_terms),
        similarity=round(scores[best], 3),
    )


def build_evidence_blocks(chunks: Sequence[RetrievedChunk]) -> list[str]:
    return [
        f"REFERENCE {number} ({chunk.source_id}, {chunk.page_or_section})\n{clean_text(chunk.text)}"
        for number, chunk in enumerate(chunks, start=1)
    ]


def write_finding(
    topic: SecurityTopic,
    check: SecurityCheck,
    affected: Sequence[str],
    description: str,
    data_classes: Sequence[str],
    chunks: Sequence[RetrievedChunk],
    deadline: float,
    embed: EmbedFunction,
) -> VerifiedFinding | None:
    """Write one finding, or return None when it fails a safety check."""

    draft = DraftFinding.model_validate_json(
        call_model(
            build_finding_prompt(
                system_description=description,
                affected_items=affected,
                condition=check.condition,
                evidence_blocks=build_evidence_blocks(chunks),
            ),
            finding_schema(),
            deadline,
        )
    )

    if PROHIBITED_CLAIMS.search(f"{draft.weakness} {draft.impact} {draft.recommendation}"):
        return None

    citation = select_citation(check, draft, chunks, embed)

    if citation is None:
        return None

    return VerifiedFinding(
        topic=topic,
        check=check,
        system_items=tuple(affected),
        risk=f"{draft.weakness.strip()} {draft.impact.strip()}",
        severity=rate_severity(check, affected, data_classes),
        recommendation=draft.recommendation.strip(),
        citation=citation,
    )


def detect_weaknesses(
    items: Sequence[tuple[str, str]],
    result: AnalysisResult,
    deadline: float,
) -> dict[str, list[str]]:
    """Classify every input group and record groups that were not checked."""

    detected: dict[str, list[str]] = {}
    checked_labels = {label for _, check in ALL_CHECKS for label in check.labels}
    timeouts = 0

    for label in dict.fromkeys(label for label, _ in items):
        if label not in checked_labels:
            continue

        try:
            matches = classify_items(items, label, deadline)
        except httpx.TimeoutException:
            timeouts += 1
            result.unchecked_labels.append(label)
            logger.warning("classification_timeout label=%s", label)
            continue
        except ValueError:
            result.unchecked_labels.append(label)
            logger.warning("classification_invalid label=%s", label)
            continue

        result.classified_labels.append(label)

        for check_id, values in matches.items():
            detected.setdefault(check_id, []).extend(values)

    if not result.classified_labels:
        if timeouts:
            raise ModelTimeoutError("No part of the description was checked in time")
        raise ModelOutputError("The model did not return a usable classification")

    return detected


def analyze_system(
    request: ArchitectureReviewRequest,
    context: UserContext,
    retrieval_service: EvidenceSearch,
    embed: EmbedFunction = embed_texts,
) -> AnalysisResult:
    """Run every check and report anything that could not be covered."""

    description = build_system_description(request)
    items = list_system_items(request)
    deadline = perf_counter() + settings.workflow_timeout_seconds
    result = AnalysisResult()

    with model_slot():
        candidates = detect_weaknesses(items, result, deadline)

        try:
            detected = confirm_matches(candidates, deadline)
        except (httpx.TimeoutException, ValueError):
            # Never present unconfirmed matches as findings, and never hide them.
            logger.warning("confirmation_failed")
            detected = {}
            result.unwritten.extend(
                f"{topic.title}: {'; '.join(candidates[check.check_id])} (match not confirmed)"
                for topic, check in ALL_CHECKS
                if check.check_id in candidates
            )

        for topic, check in ALL_CHECKS:
            affected = detected.get(check.check_id)

            if not affected:
                continue

            subject = f"{topic.title}: {'; '.join(affected)}"

            try:
                chunks = search_evidence(check, context, retrieval_service)

                if not chunks:
                    result.without_evidence_count += 1
                    result.unwritten.append(f"{subject} (no approved evidence)")
                    continue

                result.chunks.update({chunk.chunk_id: chunk for chunk in chunks})
                finding = write_finding(
                    topic,
                    check,
                    affected,
                    description,
                    request.data_classes,
                    chunks,
                    deadline,
                    embed,
                )
            except httpx.TimeoutException:
                logger.warning("finding_timeout check=%s", check.check_id)
                result.unwritten.append(f"{subject} (time limit reached)")
                continue
            except ValueError:
                logger.warning("finding_invalid check=%s", check.check_id)
                result.unwritten.append(f"{subject} (unusable model response)")
                continue

            if finding is None:
                result.unwritten.append(f"{subject} (failed the safety checks)")
                continue

            result.findings.append(finding)

    result.findings.sort(key=lambda finding: finding.severity.score, reverse=True)
    detected_topics = {topic.title for topic, check in ALL_CHECKS if check.check_id in detected}
    result.questions = [
        topic.open_question for topic in TOPICS if topic.title not in detected_topics
    ]

    return result
