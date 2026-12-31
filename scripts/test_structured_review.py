"""Run one small synthetic review against the local index and Ollama."""

import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]

if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from app.core.auth import build_local_context
from app.core.settings import settings
from app.models.requests import ArchitectureReviewRequest
from app.workflows.architecture_review import run_architecture_review


def main() -> None:
    """Generate and display one synthetic architecture review."""

    review = run_architecture_review(
        request=ArchitectureReviewRequest(
            system_name="Synthetic File Store",
            purpose="Store public marketing files for a fictional company.",
            components=["Cloud object storage"],
            identities=["Administrator (password only)"],
        ),
        context=build_local_context(settings.secarch_tenant, settings.secarch_role),
    )

    print(review.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
