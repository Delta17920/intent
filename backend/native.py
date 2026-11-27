"""Flagsmith controls assignments, with explicit exposure and outcome delivery."""

import json
from pathlib import Path
import time
from typing import cast

from flagsmith import EventProcessorConfig, Flagsmith
from flagsmith.exceptions import FlagsmithFeatureDoesNotExistError
import requests
from urllib3.util.retry import Retry

from backend.catalog import DATA
from backend.search import Variant

FEATURE = "intent_search_ranking_engine"
STOREFRONT_POLICY = "intent_storefront_policy"
EDGE = "https://edge.api.flagsmith.com/api/v1/"
EVENTS = "https://events.api.flagsmith.com/v1/events"
VARIANTS = {"lexical_v1": "control", "hybrid_v2": "hybrid_v2"}
METRICS = (
    ("intent_exact_match_top3", "Exact product in top three", "occurrence", "up"),
    ("intent_ndcg_at_10", "nDCG at ten", "mean", "up"),
    ("intent_irrelevant_top1", "Irrelevant first result", "occurrence", "down"),
    ("intent_exact_match_top1", "Exact first result", "occurrence", "up"),
    ("intent_search_latency_ms", "Ranking latency", "mean", "down"),
    ("intent_reciprocal_rank", "Exact reciprocal rank", "mean", "up"),
    ("intent_search_failure", "Search failure", "occurrence", "down"),
)


def scope(root: Path = DATA) -> dict:
    file = root / "flagsmith-scope.json"
    return json.loads(file.read_text(encoding="utf-8-sig")) if file.exists() else {}


def audited_experiment(environment: str, root: Path = DATA) -> dict:
    config = scope(root)
    path = root / f"native-{environment}.json"
    if not config or not path.exists():
        raise ValueError("Verify the INTENT warehouse and experiment using the Flagsmith setup scripts")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    planned = data["experiment"]
    rollout = planned.get("experiment_rollout")
    variants = planned["feature"].get("multivariate_options", [])
    real = next((item for item in variants if item.get("key") == "hybrid_v2" and item.get("string_value") == "hybrid_v2"), None)
    if not (data["environment"] == environment and data["project_id"] == config["projectId"]
            and data["warehouse"].get("status") == "connected" and planned["status"] == "running"
            and planned["feature"]["name"] == FEATURE and real and rollout and rollout.get("enabled")
            and rollout["rollout_percentage"] == 100 and rollout["feature_state_value"]["value"] == "lexical_v1"
            and not (rollout.get("audience") or {}).get("segments")
            and rollout["multivariate_feature_state_values"] == [{"multivariate_feature_option": real["id"], "percentage_allocation": 50.0}]):
        raise ValueError("Native experiment does not match the frozen 100% enrollment and 50/50 plan")
    return data


def client(key: str, events: bool = False, maximum: int = 1000) -> Flagsmith:
    return Flagsmith(environment_key=key, api_url=EDGE, request_timeout_seconds=7, retries=Retry(total=1, backoff_factor=.4),
                    enable_events=events, event_processor_config=EventProcessorConfig(max_buffer_items=maximum,
                    flush_interval_seconds=300) if events else None)


def assign(flagsmith: Flagsmith, identity: str, experiment_id: int | None = None) -> Variant:
    flag = flagsmith.get_identity_flags(identity, transient=True).get_flag(FEATURE)
    if not flag.enabled or flag.value not in VARIANTS:
        raise ValueError("Flagsmith did not serve a recognized ranking strategy")
    if experiment_id is not None and (
        not flag.experiment or flag.experiment.id != experiment_id or not flag.experiment.in_experiment
        or flag.variant != VARIANTS[flag.value]
    ):
        raise ValueError("Identity was not enrolled in the requested native experiment")
    return cast(Variant, flag.value)


def storefront_assignment(flagsmith: Flagsmith, identity: str, merchant: str) -> tuple[Variant, str]:
    flags = flagsmith.get_identity_flags(identity, {"intent_merchant": merchant}, transient=True)
    try:
        policy = flags.get_flag(STOREFRONT_POLICY)
    except FlagsmithFeatureDoesNotExistError:
        policy = None
    if policy and policy.enabled:
        if policy.value not in VARIANTS:
            raise ValueError("Flagsmith storefront policy returned an unknown ranker.")
        return cast(Variant, policy.value), "Flagsmith storefront policy"
    ranker = flags.get_flag(FEATURE)
    if not ranker.enabled or ranker.value not in VARIANTS:
        raise ValueError("Flagsmith Development did not serve a recognized ranker.")
    return cast(Variant, ranker.value), "Flagsmith Development"


def events_for(row: dict, run_id: str) -> list[dict]:
    if row["variant"] not in VARIANTS:
        return []
    exposure = row["started_ms"]
    measured = row["finished_ms"]
    items = [("$flag_exposure", VARIANTS[row["variant"]], exposure)]
    if row["status"] == "complete":
        if row["exact_top3"]:
            items.append(("intent_exact_match_top3", None, measured))
        if row["exact_top1"]:
            items.append(("intent_exact_match_top1", None, measured))
        if row["irrelevant_top1"]:
            items.append(("intent_irrelevant_top1", None, measured))
        items.extend((key, row[field], measured) for key, field in (
            ("intent_ndcg_at_10", "ndcg"), ("intent_search_latency_ms", "latency_ms"), ("intent_reciprocal_rank", "reciprocal_rank")
        ))
    else:
        items.append(("intent_search_failure", None, measured))
    return [{"identity": row["identity"], "event": name, "value": value, "time": timestamp, "id": f"{run_id}/{row['position']}/{index}"}
            for index, (name, value, timestamp) in enumerate(items)]


def publish(key: str, events: list[dict]) -> str:
    """Use the pinned SDK envelope and observe the one upstream HTTP receipt.

    The scoped transport supplies observed timestamps and disables SDK resends.
    A timeout may have succeeded upstream and is therefore marked uncertain.
    """
    if not events:
        return "skipped"
    sdk = client(key, events=True, maximum=len(events) + 1)
    transport = sdk._event_processor._session
    original = transport.post
    timestamp = {event["id"]: event["time"] for event in events}
    receipt = "uncertain"

    def send(url, **kwargs):
        nonlocal receipt
        try:
            if url != EVENTS:
                raise ValueError("Unexpected Flagsmith events origin")
            body = json.loads(kwargs["data"])
            batch = body["events"]
            if len(batch) != len(events) or {part["metadata"]["intent_event_id"] for part in batch} != set(timestamp):
                raise ValueError("The SDK did not serialize the complete event batch")
            for part in batch:
                part["timestamp"] = timestamp[part["metadata"]["intent_event_id"]]
                if part["event"] in {"intent_ndcg_at_10", "intent_search_latency_ms", "intent_reciprocal_rank"}:
                    part["value"] = float(part["value"])
            kwargs["data"] = json.dumps(body, separators=(",", ":"))
            kwargs["timeout"] = 10
            response = original(url, allow_redirects=False, **kwargs)
            if 200 <= response.status_code < 300 and response.status_code != 207:
                details = response.json() if response.content else {}
                receipt = "delivered" if details.get("accepted", len(events)) == len(events) and not details.get("rejected") else "uncertain"
            elif response.status_code == 429:
                receipt = "rate_limited"
            elif response.status_code in (400, 401, 403, 404, 413, 422):
                receipt = "rejected"
            response.close()
        except (requests.RequestException, ValueError, KeyError, TypeError):
            pass
        result = requests.Response()
        result.status_code = 204
        result._content = b""
        return result

    transport.post = send
    try:
        for event in events:
            metadata = {"intent_event_id": event["id"], "workload": "historical_esci_replay"}
            if event["event"] == "$flag_exposure":
                sdk.track_exposure_event(FEATURE, identifier=event["identity"], value=event["value"], metadata=metadata)
            else:
                sdk.track_event(event["event"], identifier=event["identity"], value=event["value"], metadata=metadata)
        sdk.flush_events()
    finally:
        sdk.close()
    return receipt


def smoke_warehouse(environment: str) -> str:
    key = scope()[f"{environment}Key"]
    return publish(key, [{"event": "intent_warehouse_check", "id": f"{environment}/bootstrap",
                          "identity": "intent-warehouse-verification", "value": None, "time": time.time_ns() // 1_000_000}])
