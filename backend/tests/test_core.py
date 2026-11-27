from datetime import datetime, timezone
import json
from pathlib import Path
from types import SimpleNamespace

import duckdb
import pytest
from fastapi.testclient import TestClient

from backend.benchmark.engine import rank_config
from backend.benchmark.reconcile import reconcile
from backend.catalog import DATA
from backend.evaluation import analyze, evaluate
from backend.ledger import Ledger
from backend import main as api
from backend.native import FEATURE, assign, events_for
from backend.search import Product, ProductRanker, cohort


def test_published_dataset_matches_prepared_inputs_and_split():
    metadata = json.loads((DATA / "dataset.json").read_text())
    assert metadata["locale"] == "us" and metadata["catalog_products"] > 1_000_000
    frozen = rank_config(DATA, metadata["version"])
    assert frozen["split"] == "train" and frozen["tuning_sessions"] == 400
    with duckdb.connect(str(DATA / "catalog.duckdb"), read_only=True) as db:
        assert db.execute("SELECT count(*)-count(DISTINCT canonical) FROM queries").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM queries WHERE split='test' AND eligible_exact").fetchone()[0] >= 8000
        assert "label" not in {column[0] for column in db.execute("DESCRIBE candidates").fetchall()}
        assert "label" in {column[0] for column in db.execute("DESCRIBE judgments").fetchall()}


def test_datasets_have_parquet_markers_and_verified_provenance():
    files = sorted((DATA / "raw").glob("*.parquet"))
    assert len(files) == 2
    for file in files:
        with file.open("rb") as stream:
            assert stream.read(4) == b"PAR1"
            stream.seek(-4, 2)
            assert stream.read() == b"PAR1"
    evidence = (DATA / "raw" / "provenance.json").read_text()
    assert "amazon-science" in evidence and "sha256" in evidence


def test_models_determinism_and_typo_tolerance():
    ranker = ProductRanker()
    items = [Product("a", "Camera X100 accessory case"), Product("b", "Travel Camera X200"), Product("c", "Travel Camera X100")]
    assert ranker.rank("Travel Camera X100", items, "lexical_v1")[0].product.product_id == "c"
    first = ranker.rank("travle camrea X100", items, "hybrid_v2")
    assert first[0].product.product_id == "c" and first[0].signals["model"]
    assert first == ranker.rank("travle camrea X100", items[::-1], "hybrid_v2")
    assert cohort("X100 camera") == "Model number"
    assert cohort("32gb flash card") == "Numeric specification"
    assert cohort("camera case") == "Accessory"


def test_metrics_and_failure_accounting():
    metrics = evaluate(["irrelevant", "exact", "substitute"], {"exact": "E", "substitute": "S", "irrelevant": "I"})
    assert metrics["exact_top3"] == 1 and metrics["exact_top1"] == 0 and metrics["irrelevant_top1"] == 1
    assert metrics["reciprocal_rank"] == .5 and 0 < metrics["ndcg"] < 1
    rows = [{"variant": arm, "cohort": "Accessory", "status": "complete" if n else "search_failed",
             "exact_top3": int(arm == "lexical_v1" and bool(n)), "latency_ms": 5.0, "ndcg": .9}
            for arm in ("lexical_v1", "hybrid_v2") for n in range(80)]
    overall = analyze(rows)["overall"]
    assert overall["control"]["completed"] == 79
    assert overall["control"]["exact_top3"] == 79 / 80
    assert overall["status"] == "Potential regression"


def test_native_assignment_requires_authority_and_stable_value():
    class Remote:
        def get_identity_flags(self, identifier, transient):
            assert identifier == "opaque-id" and transient
            return SimpleNamespace(get_flag=lambda feature: SimpleNamespace(
                experiment=SimpleNamespace(id=9, in_experiment=True), enabled=feature == FEATURE,
                variant="hybrid_v2", value="hybrid_v2"))

    sdk = Remote()
    assert assign(sdk, "opaque-id", 9) == assign(sdk, "opaque-id", 9) == "hybrid_v2"
    with pytest.raises(ValueError, match="not enrolled"):
        assign(sdk, "opaque-id", 15)


def test_event_semantics_and_checkpoint_deduplication(tmp_path: Path):
    ledger = Ledger(tmp_path)
    row = {"position": 0, "identity": "anon", "variant": "hybrid_v2", "status": "complete", "started_ms": 10,
           "finished_ms": 19, "exact_top3": 1, "exact_top1": 0, "irrelevant_top1": 1,
           "ndcg": .9, "reciprocal_rank": .5, "latency_ms": 5.0}
    events = events_for(row, "a")
    assert events[0]["event"] == "$flag_exposure" and events[0]["time"] < events[1]["time"]
    assert "intent_exact_match_top3" in {event["event"] for event in events}
    assert "intent_exact_match_top1" not in {event["event"] for event in events}
    assert len({event["id"] for event in events}) == len(events)
    ledger.add("a", [row])
    ledger.add("a", [row])
    assert len(ledger.rows("a")) == 1
    block = ledger.claim("a", 1)
    assert len(block) == 1
    ledger.receipt("a", block, "uncertain")
    assert not ledger.claim("a", 1)


def test_reconciliation_checks_vendor_counts_before_release():
    now = datetime.now(timezone.utc).isoformat()
    run = {"id": "run", "sessions": 2, "status": "complete", "experiment_id": 7, "environment": "development", "completed_at": now}
    rows = [{"variant": "lexical_v1", "status": "complete", "delivery": "delivered", "exact_top3": 1},
            {"variant": "hybrid_v2", "status": "complete", "delivery": "delivered", "exact_top3": 0}]
    snapshot = {"experiment": {"id": 7, "metrics": [{"metric_name": "Exact product in top three", "metric": 2}]}}
    primary = {"metric_id": 2, "variants": {"control": {"n": 1, "sum": 1}, "hybrid_v2": {"n": 1, "sum": 0}}}
    native = {"experiment_id": 7, "results": {"results": {"as_of": now, "payload": {"metrics": [primary]}}}}
    assert reconcile(run, rows, snapshot, native)["arms"]["hybrid_v2"]["conversions"] == 0
    primary["variants"]["hybrid_v2"]["n"] = 2
    with pytest.raises(ValueError, match="do not reconcile"):
        reconcile(run, rows, snapshot, native)


def test_catalog_import_rejects_unauthorized_and_malformed_uploads(monkeypatch):
    recorded = []
    monkeypatch.setattr(api, "token", "test-token", raising=False)
    monkeypatch.setattr(api, "catalog", SimpleNamespace(product=lambda _: None,
                        import_products=lambda merchant, products, import_id: recorded.append((merchant, products, import_id))),
                        raising=False)
    client = TestClient(api.app, base_url="http://127.0.0.1:3210")
    path = "/v1/catalog/import"
    headers = {"authorization": "Bearer test-token"}
    assert client.post(path, content=b"product_id,title\na,Chair").status_code == 401
    assert client.post(path, headers=headers, content=b"product_id,title\na,Chair\na,Desk").status_code == 422
    assert client.post(path, headers=headers, content=b"product_id,unrecognized\na,Chair").status_code == 422
    valid = client.post(path, headers=headers, content=b"product_id,title,brand\nmerchant-chair,Desk Chair,Intent")
    assert valid.status_code == 200 and valid.json()["records"] == 1
    assert recorded[0][0] == "demo" and recorded[0][1][0].source == "merchant_csv"


def test_storefront_policy_is_separate_from_experiment_assignment():
    from backend.native import STOREFRONT_POLICY, storefront_assignment

    class Remote:
        def get_identity_flags(self, identifier, traits, transient):
            assert identifier == "opaque-storefront" and transient
            return SimpleNamespace(get_flag=lambda feature: SimpleNamespace(
                enabled=True, value="hybrid_v2" if feature == STOREFRONT_POLICY and traits["intent_merchant"] == "intent-beta" else "lexical_v1"))

    assert storefront_assignment(Remote(), "opaque-storefront", "intent-beta") == ("hybrid_v2", "Flagsmith storefront policy")
    assert storefront_assignment(Remote(), "opaque-storefront", "intent-stable") == ("lexical_v1", "Flagsmith storefront policy")
