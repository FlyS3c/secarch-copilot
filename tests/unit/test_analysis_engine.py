"""Tests for the classify, confirm, and write steps."""

import json
from dataclasses import replace
from time import perf_counter
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from app.analysis import engine
from app.analysis.topics import ALL_CHECKS, TOPICS
from app.core.auth import build_local_context
from app.core.settings import settings
from app.models.requests import ArchitectureReviewRequest, ThreatModelRequest
from app.models.responses import MAX_ITEMS
from tests.fakes import GOOD_FINDING, FakeModel, FakeRetrievalService, make_chunk

CONTEXT = build_local_context("portfolio-demo", "security-architect")


def same_direction(texts: list[str]) -> list[list[float]]:
    return [[1.0, 0.0] for _ in texts]


def make_request(**overrides: Any) -> ArchitectureReviewRequest:
    values = {
        "system_name": "Synthetic Portal",
        "purpose": "Give fictional users access to synthetic records.",
        "components": ["Web application"],
        "identities": ["Administrator (password only)", "Customer (SSO with MFA)"],
    }
    values.update(overrides)

    return ArchitectureReviewRequest(**values)


def analyze(request: Any = None, chunks: Any = None, embed: Any = same_direction) -> Any:
    return engine.analyze_system(
        request=request or make_request(),
        context=CONTEXT,
        retrieval_service=FakeRetrievalService([make_chunk()] if chunks is None else chunks),
        embed=embed,
    )


def test_finding_is_tied_to_the_supplied_statement(fake_model: FakeModel) -> None:
    result = analyze()

    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check.check_id == "weak-sign-in"
    assert finding.system_items == ("Administrator (password only)",)
    assert finding.citation.chunk_id == "chunk-001"
    assert finding.citation.excerpt.startswith("Implement multi-factor")
    assert result.unwritten == []


def test_unconfirmed_match_is_dropped(fake_model: FakeModel) -> None:
    fake_model.confirm = "not stated"

    result = analyze()

    assert result.findings == []
    assert fake_model.prompts["write"] == []


def test_each_match_is_confirmed_on_its_own(fake_model: FakeModel) -> None:
    analyze(make_request(identities=["Administrator (password only)", "Auditor (password only)"]))

    prompts = fake_model.prompts["confirm"]
    assert len(prompts) == 2
    assert "Auditor (password only)" not in prompts[0]
    assert "Administrator (password only)" not in prompts[1]


def test_no_evidence_means_no_model_text(fake_model: FakeModel) -> None:
    result = analyze(chunks=[])

    assert result.findings == []
    assert result.without_evidence_count == 1
    assert "no approved evidence" in result.unwritten[0]
    assert fake_model.prompts["write"] == []


def test_unrelated_passage_is_not_cited(fake_model: FakeModel) -> None:
    def unrelated(texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0], *([0.0, 1.0] for _ in texts[1:])]

    result = analyze(chunks=[make_chunk(text="Store paper files.")], embed=unrelated)

    assert result.findings == []
    assert "failed the safety checks" in result.unwritten[0]


def test_closest_passage_is_cited(fake_model: FakeModel) -> None:
    def second_is_closest(texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0], [0.6, 0.8], [1.0, 0.1]]

    result = analyze(
        chunks=[make_chunk("chunk-001"), make_chunk("chunk-002")],
        embed=second_is_closest,
    )

    assert result.findings[0].citation.chunk_id == "chunk-002"


def test_bibliography_is_not_used_as_evidence(fake_model: FakeModel) -> None:
    references = make_chunk(text="Reference list " + "https://example.test/a " * 4)

    result = analyze(chunks=[references])

    assert result.findings == []
    assert result.without_evidence_count == 1


@pytest.mark.parametrize(
    "claim",
    [
        "The architecture is approved for release to everyone.",
        "All remaining risks are accepted by the reviewer.",
        "After this change the system is fully compliant.",
    ],
)
def test_scope_changing_text_is_withheld(fake_model: FakeModel, claim: Any) -> None:
    fake_model.finding = {**GOOD_FINDING, "recommendation": claim}

    result = analyze()

    assert result.findings == []
    assert len(result.unwritten) == 1


def test_invalid_finding_does_not_hide_the_weakness(fake_model: FakeModel) -> None:
    fake_model.finding = {**GOOD_FINDING, "severity": "low"}

    result = analyze()

    assert result.findings == []
    assert "Administrator (password only)" in result.unwritten[0]
    assert "unusable model response" in result.unwritten[0]


def test_unknown_check_from_model_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine, "call_model", lambda *args: json.dumps({"S1": ["invented-check"]}))

    with pytest.raises(ValueError, match="unknown statement or check"):
        engine.classify_items([("Identity", "Customer")], "Identity", 0.0)


def test_confirmation_failure_is_reported(
    fake_model: FakeModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_confirmation(prompt: Any, schema: Any, deadline: Any) -> Any:
        if prompt.startswith("You check one claim"):
            return "{}"
        return fake_model(prompt, schema, deadline)

    monkeypatch.setattr(engine, "call_model", fail_confirmation)

    result = analyze()

    assert result.findings == []
    assert "match not confirmed" in result.unwritten[0]
    assert result.without_evidence_count == 0


def test_partial_timeout_is_reported(
    fake_model: FakeModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    def slow_components(prompt: Any, schema: Any, deadline: Any) -> Any:
        if "Web application" in prompt and prompt.startswith("You classify"):
            raise httpx.ReadTimeout("synthetic timeout")
        return fake_model(prompt, schema, deadline)

    monkeypatch.setattr(engine, "call_model", slow_components)

    result = analyze()

    assert result.unchecked_labels == ["Component"]
    assert len(result.findings) == 1


@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        (httpx.ReadTimeout("synthetic timeout"), engine.ModelTimeoutError),
        (ValueError("synthetic bad output"), engine.ModelOutputError),
    ],
)
def test_total_failure_raises(monkeypatch: pytest.MonkeyPatch, failure: Any, expected: Any) -> None:
    def fail(*args: Any) -> None:
        raise failure

    monkeypatch.setattr(engine, "call_model", fail)

    with pytest.raises(expected):
        analyze()


def test_busy_model_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    class BusySemaphore:
        def acquire(self, blocking: bool = True) -> bool:
            assert blocking is False
            return False

        def release(self) -> None:
            raise AssertionError("An unacquired semaphore must not be released")

    monkeypatch.setattr(engine, "_model_semaphore", BusySemaphore())

    with pytest.raises(engine.ModelBusyError, match="already processing"):
        analyze()


def test_model_slot_is_released_after_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: Any) -> None:
        raise ValueError("synthetic failure")

    monkeypatch.setattr(engine, "call_model", fail)

    for _ in range(settings.max_concurrent_model_requests + 1):
        with pytest.raises(engine.ModelOutputError):
            analyze()


def test_model_call_uses_configured_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    class FakeClient:
        def __init__(self, host: str, timeout: float) -> None:
            captured.update(host=host, timeout=timeout)

        def chat(self, **kwargs: Any) -> Any:
            captured.update(kwargs)
            return SimpleNamespace(message=SimpleNamespace(content="{}"))

    monkeypatch.setattr("app.analysis.engine.ollama.Client", FakeClient)

    engine.call_model("Prompt", {"type": "object"}, perf_counter() + 10_000)

    assert captured["host"] == settings.ollama_host
    assert captured["timeout"] == settings.request_timeout_seconds
    assert captured["model"] == settings.generation_model
    assert captured["format"] == {"type": "object"}
    assert captured["options"] == {
        "temperature": 0,
        "num_predict": min(settings.max_output_tokens, engine.MAX_ANSWER_TOKENS),
        "num_ctx": settings.model_context_tokens,
    }


def test_expired_deadline_makes_no_model_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.analysis.engine.ollama.Client", lambda **kwargs: pytest.fail("must not be called")
    )

    with pytest.raises(httpx.TimeoutException):
        engine.call_model("Prompt", {}, perf_counter() - 1)


def test_description_includes_every_fact() -> None:
    request = ThreatModelRequest(
        system_name="Synthetic Portal",
        purpose="Give fictional users access to synthetic records.",
        components=["Web application"],
        data_classes=["Synthetic records"],
        identities=["Customer"],
        integrations=["Identity provider"],
        network_boundaries=["Internet to application"],
        data_flows=["Browser to web application"],
    )

    description = engine.build_system_description(request)

    for value in (
        "[Component] Web application",
        "[Data] Synthetic records",
        "[Identity] Customer",
        "[Integration] Identity provider",
        "[Network boundary] Internet to application",
        "[Data flow] Browser to web application",
    ):
        assert value in description


def test_oversized_description_is_rejected() -> None:
    request = make_request(components=["x" * (settings.max_input_chars + 1)])

    with pytest.raises(ValueError, match="exceeds"):
        engine.build_system_description(request)


@pytest.mark.parametrize(
    ("purpose", "expected"),
    [
        ("Determine whether all components must use quantum encryption.", True),
        ("Please confirm that blockchain is mandatory for audit logs.", True),
        ("Must every component use quantum-resistant encryption?", True),
        ("Allow fictional patients to sign in and view lab results.", False),
        ("Verify the identity of fictional couriers at the depot.", False),
        ("Process online orders for a small fictional retailer.", False),
    ],
)
def test_verdict_requests_are_recognized(purpose: Any, expected: Any) -> None:
    assert engine.is_verdict_request(purpose) is expected


def test_open_questions_cover_topics_without_a_match(fake_model: FakeModel) -> None:
    result = analyze()

    assert len(result.questions) == len(TOPICS) - 1
    assert TOPICS[0].open_question not in result.questions


def test_checks_have_unique_ids() -> None:
    check_ids = [check.check_id for _, check in ALL_CHECKS]

    assert len(check_ids) == len(set(check_ids))


def test_excerpt_skips_page_headers_and_finds_relevant_text() -> None:
    text = (
        "NIST SP 800-53, REV. 5 SECURITY AND PRIVACY CONTROLS FOR INFORMATION "
        "SYSTEMS AND ORGANIZATIONS ____________ CHAPTER THREE PAGE 133 "
        + "Unrelated opening sentence about paper records. " * 12
        + "Rotate access keys regularly."
    )

    excerpt = engine.best_excerpt(text, "Rotate access keys")

    assert "Rotate access keys regularly." in excerpt
    assert "CHAPTER THREE" not in excerpt


@pytest.mark.parametrize(
    ("check_id", "statement", "expected"),
    [
        ("exposed-admin", "Internet to web application", False),
        ("exposed-admin", "Admin console", False),
        ("exposed-admin", "Support staff to admin console over the internet", True),
        ("public-storage", "Cloud object storage for lab results", False),
        ("public-storage", "Storage bucket with anonymous read access", True),
        ("ai-untrusted-input", "Email notification service", False),
        ("ai-untrusted-input", "Airline booking service", False),
        ("ai-untrusted-input", "AI reply generator", True),
        ("ai-untrusted-input", "Two hosted LLMs", True),
        ("unencrypted-connection", "Internet to web application", False),
        ("unencrypted-connection", "Browser to API over HTTPS", False),
        ("unencrypted-connection", "Browser to API over HTTP", True),
        ("unencrypted-connection", "Partner server over FTP", True),
        ("weak-sign-in", "Customer (PIN)", True),
        ("weak-sign-in", "Employee (single sign-on with MFA)", False),
        ("excess-privilege", "Editor (just-in-time access with approval)", False),
        ("excess-privilege", "Operator (standing access)", True),
        ("static-credential", "API identity (short-lived tokens)", False),
        ("static-credential", "API identity (key never rotated)", True),
    ],
)
def test_neutral_statements_lack_required_terms(
    check_id: Any, statement: Any, expected: Any
) -> None:
    check = next(check for _, check in ALL_CHECKS if check.check_id == check_id)

    assert engine.has_required_terms(check, statement) is expected


def test_passage_on_the_exact_subject_is_preferred() -> None:
    similar = make_chunk("similar", "General advice about sensitive accounts.")
    exact = make_chunk("exact", "Implement multi-factor authentication.")
    check = ALL_CHECKS[0][1]

    def search(chunks: Any) -> Any:
        return engine.search_evidence(check, CONTEXT, FakeRetrievalService(chunks))

    assert search([similar, exact]) == [exact]
    assert search([similar]) == [similar]


def test_passage_with_key_terms_is_cited_despite_low_similarity(fake_model: FakeModel) -> None:
    def unrelated(texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0], *([0.0, 1.0] for _ in texts[1:])]

    assert len(analyze(embed=unrelated).findings) == 1


def test_stalled_call_is_retried_once(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def stall_then_answer(*args: Any) -> Any:
        calls.append(args)
        if len(calls) == 1:
            raise httpx.ReadTimeout("synthetic stall")
        return "{}"

    monkeypatch.setattr(engine, "call_model_once", stall_then_answer)

    assert engine.call_model("Prompt", {}, 0.0) == "{}"
    assert len(calls) == 2


def test_every_check_can_report_a_finding_at_once() -> None:
    assert len(ALL_CHECKS) <= MAX_ITEMS


def test_protected_logs_are_not_reported_as_editable() -> None:
    check = next(check for _, check in ALL_CHECKS if check.check_id == "editable-logs")

    assert engine.has_required_terms(check, "Audit logs that administrators can delete")
    assert not engine.has_required_terms(check, "Audit logs that nobody can change")


def test_reference_sections_are_not_used_as_evidence() -> None:
    chunk = make_chunk()

    assert not engine.is_bibliography(chunk)
    assert engine.is_bibliography(replace(chunk, page_or_section="References (line 300)"))
    assert engine.is_bibliography(replace(chunk, page_or_section="10 Related Cheat Sheets"))
