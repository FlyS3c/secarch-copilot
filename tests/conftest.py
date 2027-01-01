"""Test settings and shared fixtures.

The settings are made up and replace any local `.env`, so results do not depend
on the machine. They must be set before the first import of `app`.
"""

import os
import tempfile

import pytest

os.environ.update(
    SECARCH_DATA_ROOT=tempfile.gettempdir(),
    SECARCH_LOCAL_API_KEY="synthetic-test-key-at-least-24-characters",  # gitleaks:allow
    SECARCH_ACTIVE_COLLECTION="test_collection",
    SECARCH_MAX_DISTANCE="1.207854",
)

from app.analysis import engine
from tests.fakes import FakeModel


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
