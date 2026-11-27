# INTENT architecture

The interactive workspace runs Next.js on 127.0.0.1:3200 and FastAPI on 127.0.0.1:3210. The app’s allowlisted proxy forwards requests to FastAPI. The showcase is a separate, dependency-free static build that reads the checked-in aggregate evidence.

## Interactive search and release

```mermaid
flowchart LR
  U["Next.js storefront and inspector"] --> P["Allowlisted loopback proxy"]
  P --> A["FastAPI"]
  A --> C["DuckDB catalog and merchant index"]
  C --> R["Full-catalog shortlist retrieval"]
  F["Flagsmith Development storefront policy"] --> R
  R --> S["Lexical V1 or Hybrid V2"]
  S --> U
  D["Regression Radar and release review"] --> M["Authorized operator and CLI"]
  M --> F
```

The storefront uses an independently retrieved candidate shortlist and the currently served ranker. The inspector can rank the same candidate list with both engines and expose signals and relevance labels where available. Catalog imports require a loopback request and the local admin token. Merchant imports use a separate transactional local index. The demo bag operates on local UI state.

## Historical replay and evidence

```mermaid
flowchart LR
  ESCI["Amazon ESCI published Parquet"] --> CAT["DuckDB catalog and official split"]
  CAT --> TUNE["Train-only calibration"]
  TUNE --> PLAN["Frozen config and held-out query plan"]
  PLAN --> SDK["Flagsmith identity assignment"]
  SDK --> RANK["Assigned ranker on label-free candidates"]
  CAT --> LABEL["Independent judgments"]
  RANK --> EVAL["Relevance evaluator"]
  LABEL --> EVAL
  EVAL --> LEDGER["DuckDB checkpoint ledger and event outbox"]
  LEDGER -->|Exposure and observed metric events| W["Flagsmith managed warehouse"]
  W --> FS["Native Bayesian metrics"]
  FS --> REVIEW["Reconciliation and release review"]
  LEDGER --> REVIEW
  LEDGER --> SB["Optional private Supabase mirror"]
  CAT --> OFF["Paired full-release coverage audit"]
  FS --> JSON["Recorded public aggregates"]
  REVIEW --> JSON
  OFF --> JSON
  JSON --> STATIC["Static read-only showcase"]
```

The DuckDB ledger keeps one outcome per planned query position and records delivery receipts. The native replay ranks only the assigned arm. The full-release audit ranks both arms on identical candidate sets and has a separate aggregate export. Candidate text and product metadata are available to ranking. Judgments are read by the evaluator after ranking. Flagsmith receives opaque identities and observed metric events. Raw query and catalog data stay local.

The optional Supabase mirror writes structured benchmark runs, sessions, metric events and regression summaries to the private `intent` schema. The [migration](../supabase/migrations/20261127000100_intent_schema.sql) also defines a merchant registry, import records and rollout history tables. The current local release script records applied mutations in its workspace history. The public build reads only the [published evidence](evidence/) and the original Flagsmith screenshot.

## Local API

| Method and route | Purpose |
|---|---|
| `GET /v1/health` | Local dataset, provider and storage readiness |
| `GET /v1/search?q=...` and `GET /v1/suggestions?q=...` | Search and autocomplete |
| `GET /v1/catalog` and `GET /v1/products/{product_id}` | Browse and retrieve catalog items |
| `GET /v1/inspect` | Same-candidate ranker comparison and diagnosed examples |
| `GET /v1/replays` and `GET /v1/replays/{run_id}/analytics` | Run history and local metrics |
| `GET /v1/replays/{run_id}/export?format=json` | JSON or CSV replay export |
| `GET /v1/experiments`, `GET /v1/regressions`, `GET /v1/release` | Native snapshots, cohort analysis and release recommendation |
| `GET /v1/coverage` and `GET /v1/coverage/export` | Full-release coverage and exports |
| `POST /v1/replays` and `POST /v1/catalog/import` | Local administrator-authorized operations |

```powershell
Invoke-RestMethod http://127.0.0.1:3210/v1/health
Invoke-RestMethod 'http://127.0.0.1:3210/v1/search?q=mechanical%20keyboard'
```

[Local Swagger API](http://127.0.0.1:3210/docs) · [Flagsmith integration](FLAGSMITH_INTEGRATION.md) · [Supabase setup](SUPABASE_SETUP.md) · [Reproducibility](REPRODUCIBILITY.md)
