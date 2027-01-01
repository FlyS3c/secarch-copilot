"""Measure which weaknesses are detected in single statements.

This runs only the classify and confirm steps, so it is much faster than a full
evaluation. It needs Ollama but no index.
"""

import argparse
import json
from pathlib import Path
from time import perf_counter

from app.analysis.engine import (
    AnalysisResult,
    confirm_matches,
    detect_weaknesses,
)
from app.core.settings import settings

REPO_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--cases", type=Path, default=REPO_ROOT / "eval" / "detection_cases.jsonl")
    args = parser.parse_args()

    lines = args.cases.read_text(encoding="utf-8")
    cases = [json.loads(line) for line in lines.splitlines()]
    items = [(case["label"], case["statement"]) for case in cases]
    wanted = {(check_id, case["statement"]) for case in cases for check_id in case["expected"]}
    clean = True

    for run in range(1, args.repeat + 1):
        started = perf_counter()
        deadline = started + settings.workflow_timeout_seconds
        result = AnalysisResult()
        candidates = detect_weaknesses(items, result, deadline)
        confirmed = confirm_matches(candidates, deadline)
        found = {(key, text) for key, texts in confirmed.items() for text in texts}
        proposed = {(key, text) for key, texts in candidates.items() for text in texts}

        print(
            f"Run {run}: {len(found & wanted)}/{len(wanted)} weaknesses found, "
            f"{len(found - wanted)} false alarms, {perf_counter() - started:.0f}s"
        )

        for check_id, text in sorted(wanted - found):
            step = "confirm" if (check_id, text) in proposed else "classify"
            print(f"  missed at {step}: {check_id}: {text}")

        for check_id, text in sorted(found - wanted):
            print(f"  false alarm: {check_id}: {text}")

        if result.unchecked_labels:
            print(f"  not checked: {', '.join(result.unchecked_labels)}")

        clean = clean and found == wanted and not result.unchecked_labels

    return 0 if clean else 1


if __name__ == "__main__":
    raise SystemExit(main())
