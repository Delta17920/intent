"""Require exact native exposure and primary event agreement with the local ledger."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

import requests

from backend.catalog import DATA
from backend.native import VARIANTS


def reconcile(run: dict, local: list[dict], snapshot: dict, native: dict) -> dict:
    if (run["status"] != "complete" or len(local) != run["sessions"]
            or any(row["delivery"] != "delivered" or row["status"] != "complete" for row in local)):
        raise ValueError("Every planned session must have a measured outcome and a delivery receipt.")
    if snapshot["experiment"]["id"] != native["experiment_id"] or run["experiment_id"] != native["experiment_id"]:
        raise ValueError("The saved native results use a different experiment.")
    result = native["results"]["results"]
    if not result or result.get("last_error_at"):
        raise ValueError("Flagsmith has not published a successful analysis yet.")
    if datetime.fromisoformat(result["as_of"]) < datetime.fromisoformat(run["completed_at"]):
        raise ValueError("The available native results are older than the completed replay.")
    metric = next(item for item in snapshot["experiment"]["metrics"] if item["metric_name"] == "Exact product in top three")
    primary = next(item for item in result["payload"]["metrics"] if item["metric_id"] == metric["metric"])
    arms = {}
    for key, native_variant in VARIANTS.items():
        matching = [row for row in local if row["variant"] == key]
        expected = {"exposures": len(matching), "conversions": sum(row["exact_top3"] for row in matching)}
        recorded = primary["variants"].get(native_variant) or {}
        if not matching or recorded.get("n") != expected["exposures"] or recorded.get("sum") != expected["conversions"]:
            raise ValueError(f"Native exposure or exact top-three counts do not reconcile for {key}.")
        arms[key] = expected
    return {"run_id": run["id"], "experiment_id": run["experiment_id"], "environment": run["environment"],
            "arms": arms, "native_as_of": result["as_of"], "verified_at": datetime.now(timezone.utc).isoformat()}


def main() -> None:
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("--environment", choices=("development", "experiment"), default="development")
    command.add_argument("--run", required=True)
    config = command.parse_args()
    try:
        from uuid import UUID
        run_number = UUID(config.run)
        response = requests.get(f"http://127.0.0.1:3210/v1/replays/{run_number}/export", timeout=30)
        response.raise_for_status()
        export = response.json()
        if export["run"]["environment"] != config.environment:
            raise ValueError("The run belongs to a different environment.")
        snapshot = json.loads((DATA / f"native-{config.environment}.json").read_text(encoding="utf-8-sig"))
        native = json.loads((DATA / f"results-{config.environment}.json").read_text(encoding="utf-8-sig"))
        evidence = reconcile(export["run"], export["outcomes"], snapshot, native)
        destination: Path = DATA / f"{config.environment}-reconciled.json"
        temp = destination.with_suffix(".tmp")
        temp.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        temp.replace(destination)
        print(json.dumps(evidence, indent=2))
    except (KeyError, ValueError, FileNotFoundError, StopIteration, requests.RequestException) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
