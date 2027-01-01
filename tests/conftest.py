"""Shared fakes for tests that must not call Ollama or Chroma."""

import json
import re

import pytest

from app.analysis import engine
from app.retrieval.service import RetrievedChunk

GOOD_FINDING = {
    "weakness": "The administrator signs in with only a password.",
    "impact": "An attacker who steals it could control the system.",
    "severity": "high",
    "recommendation": "Require multifactor authentication for administrators.",
}


def make_chunk(chunk_id: str = "chunk-001", text: str | None = None) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        text=text or "Implement multi-factor authentication for accounts.",
        metadata={},
        distance=0.5,
        source_id="nist-sp-800-53-rev5",
        page_or_section="page 159",
        source_version="Revision 5",
    )


class FakeRetrievalService:
    """Return fixed chunks and record every search."""

    def __init__(self, chunks: list[RetrievedChunk]) -> None:
        self.chunks = chunks
        self.queries: list[str] = []

    def search(self, query, context, top_k):
        del context, top_k
        self.queries.append(query)
        return self.chunks


class FakeModel:
    """Answer each prompt type the way a well-behaved model would.

    `matches` maps a check ID to text that must appear in the statement.
    """

    def __init__(self) -> None:
        self.matches: dict[str, str] = {"weak-sign-in": "password only"}
        self.confirm = "stated"
        self.finding: dict[str, object] = dict(GOOD_FINDING)
        self.prompts: dict[str, list[str]] = {
            "classify": [],
            "confirm": [],
            "write": [],
        }

    def __call__(self, prompt: str, schema: dict, deadline: float) -> str:
        del deadline

        if prompt.startswith("You classify"):
            self.prompts["classify"].append(prompt)
            statements = dict(re.findall(r"^(S\d+): (.*)$", prompt, re.MULTILINE))
            answer = {}

            for key, spec in schema["properties"].items():
                allowed = spec["items"]["enum"]
                answer[key] = [
                    check_id
                    for check_id, text in self.matches.items()
                    if check_id in allowed and text in statements[key]
                ]

            return json.dumps(answer)

        if prompt.startswith("You check one claim"):
            self.prompts["confirm"].append(prompt)
            return json.dumps(dict.fromkeys(schema["properties"], self.confirm))

        self.prompts["write"].append(prompt)
        return json.dumps(self.finding)


@pytest.fixture
def fake_model(monkeypatch: pytest.MonkeyPatch) -> FakeModel:
    model = FakeModel()
    monkeypatch.setattr(engine, "call_model", model)
    # Identical vectors mean every passage counts as related.
    monkeypatch.setattr(
        engine.analyze_system,
        "__defaults__",
        (lambda texts: [[1.0, 0.0] for _ in texts],),
    )

    return model
