"""Loopback API for the storefront and evidence console."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
import csv
from dataclasses import asdict
import hmac
import io
import json
import logging
import math
import os
import re
import secrets
from threading import Lock
import time
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.benchmark.engine import make_run, rank_config, run_replay
from backend.catalog import Catalog, DATA, ROOT
from backend.evaluation import analyze, evaluate
from backend.ledger import Ledger
from backend.native import client, scope, storefront_assignment
from backend.search import ALGORITHM_VERSION, Product, ProductRanker

catalog: Catalog
ledger: Ledger
rankers: dict
token: str
runner: ThreadPoolExecutor
admin_lock = Lock()
queued: set[str] = set()
FEATURE = "intent_search_ranking_engine"
ROLLOUT_WIN_PROBABILITY = .95
logger = logging.getLogger("uvicorn.error")


def read_file(name: str):
    path = DATA / name
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global catalog, ledger, rankers, token, runner
    load_dotenv(ROOT / ".env.local")
    catalog, ledger = Catalog(), Ledger()
    frozen = rank_config(DATA, catalog.metadata["version"])
    rankers = {variant: ProductRanker(value["fusion"], value["title_weight"]) for variant, value in frozen["selected"].items()}
    setting = DATA / "admin-token"
    if not setting.exists():
        setting.write_text(secrets.token_urlsafe(36), encoding="ascii")
    token = os.getenv("INTENT_ADMIN_TOKEN") or setting.read_text(encoding="ascii").strip()
    runner = ThreadPoolExecutor(max_workers=1)
    try:
        yield
    finally:
        runner.shutdown()


app = FastAPI(title="INTENT Search API", version="1.0", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


def require_admin(authorization: str) -> None:
    if not hmac.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
        raise HTTPException(401, "A local administrator credential is required.")


def safe_snapshot(environment: str) -> dict:
    source = read_file(f"native-{environment}.json") or {}
    experiment = source.get("experiment") or {}
    results = read_file(f"results-{environment}.json")
    return {"environment": environment, "configured": bool(scope().get(f"{environment}Key")),
            "warehouse": (source.get("warehouse") or {}).get("status"), "id": experiment.get("id"),
            "name": experiment.get("name"), "status": experiment.get("status"), "hypothesis": experiment.get("hypothesis"),
            "allocation": experiment.get("experiment_rollout"), "url": source.get("url"), "metrics": experiment.get("metrics", []),
            "fetched_at": source.get("fetched_at"), "native_results": results}


def run_summary(run: dict) -> dict:
    rows = ledger.rows(run["id"])
    statuses = {state: sum(r["delivery"] == state for r in rows) for state in
                ("delivered", "pending", "sending", "rejected", "uncertain", "skipped")}
    return {**{k: v for k, v in run.items() if k not in ("plan", "selected")},
            "processed": len(rows), "completed": sum(r["status"] == "complete" for r in rows),
            "assigned": sum(r["variant"] is not None for r in rows), "delivery": statuses}


@app.get("/v1/health")
def health():
    metadata = catalog.metadata
    return {"status": "healthy", "storage": "DuckDB", "dataset": metadata, "activity": ledger.activity_summary(),
            "engine_version": ALGORITHM_VERSION, "flagsmith_project": scope().get("projectId"),
            "remote_storage": "verified" if os.getenv("INTENT_SUPABASE_DSN") and read_file("supabase-verification.json") else "unverified",
            "flagsmith": [safe_snapshot(name) for name in ("development", "experiment")]}


@app.get("/v1/suggestions")
def suggestions(q: str = Query(min_length=2, max_length=180)):
    return {"suggestions": catalog.suggestions(q.strip())}


def results(query: str, products: list[Product], variant: str, limit: int = 12) -> tuple[list[dict], float]:
    start = time.perf_counter_ns()
    hits = rankers[variant].rank(query, products, variant)
    elapsed = (time.perf_counter_ns() - start) / 1_000_000
    return [{**asdict(hit), "matched_terms": hit.signals["matched_terms"]} for hit in hits[:limit]], elapsed


@app.get("/v1/search")
def search(response: Response, request: Request, q: str = Query(min_length=1, max_length=180),
           page: int = Query(1, ge=1, le=25), brand: str = Query("", max_length=80),
           merchant: Literal["stable", "beta"] = "stable"):
    if not q.strip():
        raise HTTPException(422, "Enter a search query.")
    identity = request.cookies.get("intent_visitor", "")
    if not re.fullmatch("[a-f0-9]{32}", identity):
        identity = uuid4().hex
        response.set_cookie("intent_visitor", identity, httponly=True, samesite="strict", max_age=86400 * 7)
    key = scope().get("developmentKey")
    provider, variant = "Local fallback", "lexical_v1"
    if key:
        try:
            sdk = client(key)
            variant, provider = storefront_assignment(sdk, f"intent-store-{merchant}-{identity}", f"intent-{merchant}")
        except Exception:
            pass
    products = catalog.search(q, brand.strip())
    hits, latency = results(q, products, variant, len(products))
    ledger.activity(uuid4().hex, variant, latency, len(hits))
    return {"items": hits[(page - 1) * 12:page * 12], "page": page, "total": len(hits), "variant": variant,
            "provider": provider, "latency_ms": latency, "brands": sorted({p.brand for p in products if p.brand})[:15]}


@app.get("/v1/catalog")
def browse(q: str = Query("", max_length=180), offset: int = Query(0, ge=0, le=100000), limit: int = Query(12, ge=1, le=40)):
    products = catalog.search(q) if q.strip() else catalog.browse(offset, limit, "demo")
    return {"items": [asdict(p) for p in products[:limit]], "imports": catalog.imports("demo"), "offset": offset}


@app.get("/v1/products/{product_id}")
def product(product_id: str):
    if not re.fullmatch("[a-zA-Z0-9_-]{1,64}", product_id):
        raise HTTPException(404, "Product unavailable.")
    item = catalog.product(product_id)
    if not item:
        raise HTTPException(404, "Product unavailable.")
    return asdict(item)


@app.post("/v1/catalog/import")
async def import_catalog(request: Request, authorization: str = Header("")):
    require_admin(authorization)
    chunks = bytearray()
    async for chunk in request.stream():
        if len(chunks) + len(chunk) > 1024 * 1024:
            raise HTTPException(413, "CSV uploads must be at most 1 MB.")
        chunks.extend(chunk)
    try:
        reader = csv.DictReader(io.StringIO(chunks.decode("utf-8-sig")), strict=True)
        fields = {"product_id", "title", "brand", "description", "bullets", "color"}
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)) or not {"product_id", "title"} <= set(reader.fieldnames) <= fields:
            raise ValueError("Use product_id and title, with optional brand, description, bullets and color.")
        products = []
        seen = set()
        for row in reader:
            code = (row["product_id"] or "").strip()
            title = (row["title"] or "").strip()
            if None in row or not re.fullmatch("[a-zA-Z0-9_-]{1,64}", code) or not title or len(title) > 500 or code in seen or len(products) >= 2000:
                raise ValueError(f"Invalid product or duplicate product ID on line {reader.line_num}. Limit is 2,000 products.")
            if catalog.product(code) and not code.startswith("merchant-"):
                raise ValueError(f"Use distinct product IDs prefixed with merchant- for updates. Line {reader.line_num} conflicts.")
            seen.add(code)
            products.append(Product(code, title, *((row.get(field) or "").strip()[:4000] for field in ("brand", "description", "bullets", "color")), "merchant_csv"))
        if not products:
            raise ValueError("No products found in the CSV.")
    except (UnicodeError, csv.Error, ValueError) as error:
        raise HTTPException(422, str(error)) from error
    import_id = uuid4().hex
    catalog.import_products("demo", products, import_id)
    return {"id": import_id, "records": len(products)}


def paired(query: str, products: list[Product], labels: dict) -> dict:
    arms = {}
    for variant in ("lexical_v1", "hybrid_v2"):
        found, latency = results(query, products, variant, len(products))
        ids = [hit["product"]["product_id"] for hit in found]
        arms[variant] = {"items": [{**x, "label": labels.get(x["product"]["product_id"])} for x in found[:10]],
                         "latency_ms": latency, "metrics": evaluate(ids, labels) if labels else None}
    return {"query": query, "arms": arms, "judged": bool(labels)}


@app.get("/v1/inspect")
def inspect(q: str = Query("", max_length=180), example: int | None = Query(None, ge=1), run: UUID | None = None,
            examples: str = Query("", max_length=80)):
    if example is not None:
        training_only = True
        if run:
            metadata = ledger.run(str(run))
            if not metadata or metadata["status"] != "complete" or example not in metadata["plan"]:
                raise HTTPException(404, "Diagnostic query unavailable.")
            training_only = False
        sample = catalog.query(example, training_only=training_only)
        if not sample:
            raise HTTPException(404, "Diagnostic query unavailable.")
        return paired(sample[1], catalog.candidates(example), catalog.judgments(example))
    if q.strip():
        return paired(q, catalog.search(q), {})
    return {"examples": [{"id": number, "query": query} for number, query in catalog.training_examples(examples)]}


class ReplayRequest(BaseModel):
    environment: Literal["development", "experiment"] = "development"
    sessions: int = Field(24, ge=2, le=8000)
    seed: int = Field(42, ge=0, le=2147483647)
    resume: UUID | None = None


@app.post("/v1/replays", status_code=202)
def start_replay(payload: ReplayRequest, authorization: str = Header("")):
    require_admin(authorization)
    with admin_lock:
        if queued:
            raise HTTPException(409, "A replay is already running.")
        try:
            if payload.resume:
                run = ledger.run(str(payload.resume))
                if not run or run["status"] == "complete":
                    raise ValueError("The saved run cannot be resumed.")
                current = make_run(catalog, run["environment"], run["sessions"], run["seed"], run["id"])
                if any(current[key] != run[key] for key in ("experiment_id", "manifest_hash", "plan")):
                    raise ValueError("The current snapshot differs from the checkpoint.")
            else:
                if payload.environment == "development" and payload.sessions > 1000:
                    raise ValueError("Development replay is limited to 1,000 sessions.")
                if payload.environment == "experiment" and (payload.sessions != 8000 or payload.seed != 42 or not read_file("development-reconciled.json")):
                    raise ValueError("The held-out run uses the frozen 8,000-query plan after native Development reconciliation.")
                run = make_run(catalog, payload.environment, payload.sessions, payload.seed, str(uuid4()))
                previous_runs = [item for item in ledger.runs() if item["experiment_id"] == run["experiment_id"]]
                if any(item["environment"] == "experiment" or item["status"] != "complete" or
                       any(row["variant"] for row in ledger.rows(item["id"])) for item in previous_runs):
                    raise ValueError("A replay already used this native experiment. Existing incomplete runs must resume from their checkpoint.")
        except (ValueError, FileNotFoundError) as error:
            raise HTTPException(409, str(error)) from error
        ledger.save(run)
        queued.add(run["id"])

    def execute():
        try:
            run_replay(catalog, ledger, run)
        except Exception as error:
            run.update(status="interrupted", failure=type(error).__name__)
            ledger.save(run)
        else:
            if os.getenv("INTENT_SUPABASE_DSN"):
                try:
                    from backend.cloud import sync_run
                    rows = ledger.rows(run["id"])
                    sync_run({"run": run_summary(run), "outcomes": rows, "analysis": analyze(rows)})
                    run["cloud_sync"] = "verified"
                except Exception as error:
                    run["cloud_sync"] = "failed"
                    logger.warning("Optional Supabase mirror failed (%s).", type(error).__name__)
                ledger.save(run)
        finally:
            with admin_lock:
                queued.discard(run["id"])

    runner.submit(execute)
    return {"id": run["id"]}


@app.get("/v1/replays")
def replay_list():
    return {"runs": [run_summary(run) for run in ledger.runs()]}


def existing_run(run_id: UUID) -> dict:
    run = ledger.run(str(run_id))
    if not run:
        raise HTTPException(404, "Run unavailable.")
    return run


@app.get("/v1/replays/{run_id}/analytics")
def replay_analytics(run_id: UUID):
    run = existing_run(run_id)
    rows = ledger.rows(run["id"])
    return {"run": run_summary(run), **analyze(rows)}


@app.get("/v1/replays/{run_id}/export")
def replay_export(run_id: UUID, format: Literal["json", "csv"] = "json"):
    run = existing_run(run_id)
    rows = ledger.rows(run["id"])
    filename = f"intent-{run_id}.{format}"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    if format == "json":
        return Response(json.dumps({"run": run_summary(run), "outcomes": rows, "analysis": analyze(rows)}, indent=2),
                        media_type="application/json", headers=headers)
    columns = ["position", "identity", "query_hash", "cohort", "variant", "status", "delivery", "exact_top1", "exact_top3",
               "ndcg", "reciprocal_rank", "irrelevant_top1", "latency_ms", "end_to_end_ms", "failure"]
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return Response(output.getvalue(), media_type="text/csv", headers=headers)


@app.get("/v1/experiments")
def experiments():
    return {"feature": FEATURE, "environments": [safe_snapshot(name) for name in ("development", "experiment")]}


@app.get("/v1/coverage")
def coverage():
    return {"summary": read_file("exports/full-esci-summary.json")}


@app.get("/v1/coverage/export")
def coverage_export(format: Literal["json", "csv"] = "json"):
    filename = "full-esci-queries.csv" if format == "csv" else "full-esci-summary.json"
    path = DATA / "exports" / filename
    if not path.is_file() or not (DATA / "exports" / "full-esci-summary.json").is_file():
        raise HTTPException(404, "The complete ESCI audit is unavailable.")
    return FileResponse(path, filename=filename, media_type="text/csv" if format == "csv" else "application/json")


@app.get("/v1/regressions")
def regressions():
    run = next((item for item in ledger.runs() if item["split"] == "test" and item["status"] == "complete"), None)
    if not run:
        return {"run": None, "cohorts": [], "examples": [], "guardrails": []}
    rows = ledger.rows(run["id"])
    analysis = analyze(rows)
    control, treatment = (analysis["overall"][arm] for arm in ("control", "treatment"))
    guardrails = []
    if all(x.get("completed") for x in (control, treatment)):
        irrelevant = treatment["irrelevant_top1"] - control["irrelevant_top1"]
        latency = treatment["p95_latency_ms"] - control["p95_latency_ms"]
        guardrails = [{"name": "Irrelevant first results", "passed": irrelevant <= .02, "observed": irrelevant, "unit": "pp"},
                      {"name": "p95 ranking latency", "passed": latency <= 40 or treatment["p95_latency_ms"] <= control["p95_latency_ms"] * 2.5,
                       "observed": latency, "unit": "ms"}]
    artifact = read_file("paired-findings.json")
    examples = artifact["examples"] if artifact and artifact.get("run_id") == run["id"] else []
    return {"run": run_summary(run), **analysis, "examples": examples, "guardrails": guardrails}


@app.get("/v1/release")
def release():
    evidence = regressions()
    native = safe_snapshot("experiment")
    reconciliation = read_file("experiment-reconciled.json")
    raw_results = ((native.get("native_results") or {}).get("results") or {}).get("results") or {}
    payload = raw_results.get("payload") or {}
    primary = next((metric["metric"] for metric in native["metrics"] if metric["metric_name"] == "Exact product in top three"), None)
    metric = next((item for item in payload.get("metrics", []) if item["metric_id"] == primary), {})
    inference = metric.get("inference", {}).get("hybrid_v2") or {}
    probability, lift, low, high = (inference.get(field) for field in ("chance_to_win", "lift", "ci_low", "ci_high"))
    valid = all(isinstance(value, (int, float)) and math.isfinite(value) for value in (probability, lift, low, high))
    primary_evidence = {"win_probability": probability, "relative_lift": lift, "credible_interval": [low, high],
                        "rollout_win_probability": ROLLOUT_WIN_PROBABILITY} if valid and 0 <= probability <= 1 and low <= high else None
    comparable = (reconciliation and evidence["run"] and reconciliation["run_id"] == evidence["run"]["id"]
                  and reconciliation["native_as_of"] == raw_results.get("as_of"))
    recommendation, reason = "Hold current policy", "Wait for native exposure and outcome counts to reconcile with the completed replay."
    if comparable:
        if payload.get("srm_p_value") is not None and payload["srm_p_value"] < .01:
            recommendation, reason = "Investigate the traffic split", "Flagsmith signaled a possible sample-ratio mismatch."
        elif any(not guard["passed"] for guard in evidence["guardrails"]):
            recommendation, reason = "Retain Lexical V1", "The measured treatment breached at least one frozen guardrail."
        elif any(cohort["status"] == "Potential regression" for cohort in evidence["cohorts"]):
            recommendation, reason = "Investigate affected cohorts", "A query cohort has an exploratory loss signal. Review paired examples before proposing a targeted test."
        elif (primary_evidence and evidence["guardrails"] and evidence["overall"]["status"] == "Improvement"
              and low > 0 and probability >= ROLLOUT_WIN_PROBABILITY):
            recommendation, reason = "Ship Hybrid V2", "Native and local primary evidence agree, and all recorded guardrails passed."
        else:
            recommendation = "Retain Lexical V1"
            if primary_evidence and low <= 0 <= high:
                reason = "The primary credible interval crosses zero. Global rollout requires positive lift across that interval and at least 95% win probability."
            else:
                reason = "Keep the baseline until native and local evidence agree on an improvement and the rollout criteria pass."
    return {"policy": read_file("release-policy.json"), "recommendation": recommendation, "guardrails": evidence["guardrails"],
            "reason": reason, "reconciled": bool(comparable), "native": native, "primary_evidence": primary_evidence,
            "history": read_file("rollout-history.json") or []}
