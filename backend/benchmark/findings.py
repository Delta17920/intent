"""Extract observed paired examples after a completed held-out replay."""

import argparse
from collections import defaultdict
import json
from uuid import UUID

import requests

from backend.catalog import DATA


def best_exact(arm: dict) -> int | None:
    return next((rank for rank, hit in enumerate(arm["items"], 1) if hit["label"] == "E"), None)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=UUID)
    args = parser.parse_args()
    origin = "http://127.0.0.1:3210/v1"
    with requests.Session() as session:
        export = session.get(f"{origin}/replays/{args.run}/export", timeout=30)
        export.raise_for_status()
        payload = export.json()
        if payload["run"]["split"] != "test" or payload["run"]["status"] != "complete":
            raise SystemExit("Paired examples require a completed held-out replay.")
        cohorts: dict[str, list] = defaultdict(list)
        for row in payload["outcomes"]:
            if row["status"] == "complete":
                cohorts[row["cohort"]].append(row)
        findings: list[dict] = []
        for group in cohorts.values():
            for row in group[:16]:
                request = session.get(f"{origin}/inspect", params={"example": row["query_id"], "run": args.run}, timeout=20)
                request.raise_for_status()
                pair = request.json()
                a, b = (best_exact(pair["arms"][name]) for name in ("lexical_v1", "hybrid_v2"))
                movement = (a or 11) - (b or 11)
                if movement:
                    findings.append({"id": row["query_id"], "query": pair["query"], "cohort": row["cohort"],
                                     "lexical_rank": a, "hybrid_rank": b, "movement": movement,
                                     "direction": "Improvement" if movement > 0 else "Regression"})
    improvements = sorted((item for item in findings if item["movement"] > 0), key=lambda row: -row["movement"])[:6]
    regressions = sorted((item for item in findings if item["movement"] < 0), key=lambda row: row["movement"])[:6]
    output = {"run_id": str(args.run), "method": "First 16 completed rows per cohort in frozen plan order",
              "examples": (regressions + improvements)}
    path = DATA / "paired-findings.json"
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(output, indent=2), encoding="utf-8")
    temp.replace(path)
    print(f"Published {len(regressions)} paired regressions and {len(improvements)} paired improvements.")


if __name__ == "__main__":
    main()
