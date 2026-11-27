"""Run the planned workload, then drain the checkpointed SDK outbox."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from threading import local
import time

from backend.catalog import Catalog
from backend.evaluation import evaluate
from backend.ledger import Ledger
from backend.native import assign, audited_experiment, client, events_for, publish, scope
from backend.search import ALGORITHM_VERSION, ProductRanker, cohort


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def rank_config(root: Path, dataset: str) -> dict:
    frozen = json.loads((root / "frozen.json").read_text(encoding="utf-8"))
    source = {key: value for key, value in frozen.items() if key != "manifest_hash"}
    if frozen["manifest_hash"] != hashlib.sha256(json.dumps(source, sort_keys=True).encode()).hexdigest():
        raise ValueError("Ranker freeze manifest failed its verification")
    if frozen["dataset_version"] != dataset or frozen["algorithm_version"] != ALGORITHM_VERSION or frozen["split"] != "train":
        raise ValueError("Frozen configuration does not match the training data and ranker version")
    return frozen


def make_run(catalog: Catalog, environment: str, sessions: int, seed: int, run_id: str) -> dict:
    frozen = rank_config(catalog.root, catalog.metadata["version"])
    snapshot = audited_experiment(environment, catalog.root)
    split = "train" if environment == "development" else "test"
    query_plan = catalog.sample(split, sessions, seed)
    if len(query_plan) != sessions:
        raise ValueError(f"Only {len(query_plan)} unique eligible queries are available in this split")
    return {
        "id": run_id, "environment": environment, "split": split, "sessions": sessions, "seed": seed,
        "experiment_id": snapshot["experiment"]["id"], "provider": "Flagsmith native", "status": "pending",
        "dataset_version": catalog.metadata["version"], "algorithm_version": frozen["algorithm_version"],
        "manifest_hash": frozen["manifest_hash"], "selected": frozen["selected"],
        "created_at": utc(), "plan": [item[0] for item in query_plan],
        "configuration": {"assignment": snapshot["experiment"]["experiment_rollout"], "eligibility": "exact candidate", "query_count": sessions},
    }


def run_replay(catalog: Catalog, ledger: Ledger, run: dict) -> None:
    key = scope(catalog.root)[f"{run['environment']}Key"]
    worker = local()
    rankers = {variant: ProductRanker(configuration["fusion"], configuration["title_weight"]) for variant, configuration in run["selected"].items()}
    previous = {row["position"] for row in ledger.rows(run["id"])}

    def execute(item: tuple[int, int]) -> dict:
        position, query_id = item
        _, query, split = catalog.query(query_id, training_only=False)
        if split != run["split"]:
            raise ValueError("Query split did not match the frozen run plan")
        identity = "intent-replay-" + hashlib.sha256(f"{run['id']}/{query_id}".encode()).hexdigest()[:36]
        row = {"identity": identity, "query_hash": hashlib.sha256(f"{run['id']}/{query}".encode()).hexdigest(),
               "query_id": query_id, "position": position, "cohort": cohort(query, catalog.brands, catalog.vocabulary),
               "variant": None, "status": "assignment_failed", "exact_top3": 0,
               "started_ms": time.time_ns() // 1_000_000, "finished_ms": time.time_ns() // 1_000_000}
        start = time.perf_counter_ns()
        try:
            if not hasattr(worker, "sdk"):
                worker.sdk = client(key)
            row["variant"] = assign(worker.sdk, identity, run["experiment_id"])
            row["started_ms"] = time.time_ns() // 1_000_000
            products = catalog.candidates(query_id)
            if not products:
                raise ValueError("Candidate set unavailable")
            timer = time.perf_counter_ns()
            ranking = rankers[row["variant"]].rank(query, products, row["variant"])
            row["latency_ms"] = (time.perf_counter_ns() - timer) / 1_000_000
            ids = [hit.product.product_id for hit in ranking]
            row.update(evaluate(ids, catalog.judgments(query_id)), status="complete", top_ids=ids[:10])
        except Exception as exc:
            row["status"] = "search_failed" if row["variant"] else "assignment_failed"
            row["failure"] = type(exc).__name__
        row["end_to_end_ms"] = (time.perf_counter_ns() - start) / 1_000_000
        row["finished_ms"] = max(row["started_ms"], time.time_ns() // 1_000_000)
        return row

    run["status"] = "running"
    ledger.save(run)
    work = [(index, identity) for index, identity in enumerate(run["plan"]) if index not in previous]
    with ThreadPoolExecutor(max_workers=10) as pool:
        for offset in range(0, len(work), 50):
            ledger.add(run["id"], list(pool.map(execute, work[offset:offset + 50])))
    run["status"] = "publishing"
    ledger.save(run)
    batch_size = 30
    for _ in range(3 * ((run["sessions"] + batch_size - 1) // batch_size) + 1):
        block = ledger.claim(run["id"], batch_size)
        if not block:
            break
        receipt = publish(key, [event for row in block for event in events_for(row, run["id"])])
        ledger.receipt(run["id"], block, receipt)
        if receipt == "rate_limited":
            time.sleep(12)
        elif receipt == "rejected":
            break
    run["status"] = "complete"
    run["completed_at"] = utc()
    ledger.save(run)
