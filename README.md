<div align="center">
  <img src="docs/assets/intent-wordmark.svg" width="220" alt="INTENT">
  <h1>INTENT — Never ship a search regression blindly</h1>
  <p>Search release intelligence powered by historical query replay and native Flagsmith experiments.</p>

  <img alt="Toggle Wars Track 1: Test Something Real" src="https://img.shields.io/badge/Toggle%20Wars-Track%201%20%C2%B7%20Test%20Something%20Real-17382f">
  <img alt="Flagsmith Experimentation" src="https://img.shields.io/badge/Flagsmith-Native%20Experiments-315a78">
  <img alt="Amazon Shopping Queries dataset" src="https://img.shields.io/badge/Dataset-Amazon%20ESCI-5f5236">

  <p><a href="#the-results">Results</a> · <a href="#dashboard-and-demo">Dashboard</a> · <a href="docs/FLAGSMITH_INTEGRATION.md">Flagsmith integration</a> · <a href="docs/REPRODUCIBILITY.md">Reproduce the benchmark</a></p>
</div>

## One ranking change, two very different queries

Hybrid V2 put an independently judged Exact result first for **“manesa sanga”**, up from seventh with Lexical V1. For **“x hail puzzle album cd”**, the first Exact result fell from third to sixth. Both examples used the same candidates for each ranker. The average alone would have missed both.

INTENT brings that comparison into the release workflow. A merchant can search the catalog, inspect the signals that moved a product, replay a historical workload under Flagsmith assignment, and decide whether the evidence supports shipping. We built it for **Track 1: Test Something Real** at WeMakeDevs’ Toggle Wars Flagsmith Experimentation Hackathon.

## The results

**INTENT’s recommendation: retain Lexical V1.** Hybrid V2 led the randomized test by **0.10 percentage points** on exact products in the top three. Flagsmith estimated a **55.4%** chance to win. The **95% credible interval on relative lift was −1.55% to +1.78%**. Both guardrails passed, but the probability fell below INTENT’s 95% release threshold and the interval crossed zero.

| 8,000 held-out ESCI US query identities | Lexical V1 | Hybrid V2 |
|---|---:|---:|
| Assigned, completed and reconciled | 3,972 | 4,028 |
| **Exact product in top three** | **3,472 / 3,972 (87.41%)** | **3,525 / 4,028 (87.51%)** |
| Exact product first | 63.39% | 64.70% |
| nDCG@10 | 0.7088 | 0.7118 |
| Exact reciprocal rank | 0.7643 | 0.7705 |
| Irrelevant product first | 9.67% | 9.88% |
| Mean / p95 ranking latency | 3.01 / 7.90 ms | 3.57 / 9.09 ms |
| Search failures | 0 | 0 |

![Flagsmith’s point estimate near zero with a 95% credible interval spanning negative and positive relative lift](docs/assets/native-lift.svg)

Flagsmith’s screenshot displays Hybrid V2 as the leader with a rollout banner at 55%. The native snapshot corroborates the point estimate. The release decision follows the separate eligibility rule above. Open the screenshot for the original analysis, or view the JSON for exact counts and estimates. [Flagsmith screenshot](docs/images/flagsmith-held-out.png) · [Native evidence](docs/evidence/native-results.json) · [Release policy](docs/RELEASE_POLICY.md)

### Search Regression Radar

Model-number and accessory searches fell about **4.5 pp** on the primary metric. Possible misspellings gained **4.6 pp**. All three exploratory intervals crossed zero. Radar shows arm sizes, uncertainty and paired rank movement so a relevance team can investigate which query types to test next. [Cohort results and paired examples](docs/EXPERIMENT_RESULTS.md#search-regression-radar)

### Offline audit across the full release

Both frozen rankers scored **130,652 distinct query IDs**, **130,653 published split cases**, and **2,621,288 judgments** across the US, Spain and Japan. The audit performed **261,306 rankings**. On the 30,969-case published test split, top-three exact rose from **93.10% to 94.00%** among Exact-eligible cases, and mean nDCG@10 rose from **0.8318 to 0.8442**. The paired audit includes a separately reported training split and sends zero Flagsmith events. [Locale breakdown](docs/EXPERIMENT_RESULTS.md#full-release-offline-audit) · [Audit JSON](docs/evidence/full-esci-summary.json)

## Dashboard and demo

![INTENT’s public results dashboard showing the Lexical V1 recommendation and Flagsmith’s credible interval](docs/assets/public-dashboard.jpg)

The shareable dashboard serves the recorded Flagsmith metrics, Regression Radar, audit results, evidence JSON and original screenshot as static files. Visitors can read it without signing in. Build it locally with `node showcase/build.mjs`. For Vercel, import the repository root with the **Other** preset and **zero environment variables**. The [deployment configuration](vercel.json) builds only the public dashboard. [Preview and Vercel instructions](docs/REPRODUCIBILITY.md#read-only-showcase)

| Compare both rankers | Review the original Flagsmith result |
|---|---|
| [![Search Inspector in the local app](docs/assets/search-inspector.jpg)](docs/assets/search-inspector.jpg) | [![Flagsmith shows 8,000 enrolled identities and a 55% chance to win for Hybrid V2](docs/images/flagsmith-held-out.png)](docs/images/flagsmith-held-out.png) |

<details>
<summary>See the full local product walkthrough</summary>

| Local screen | What it shows |
|---|---|
| [Landing](docs/assets/landing.jpg) and [storefront](docs/assets/storefront.jpg) | Judged ranking preview, product lookup and a demo bag |
| [Merchant dashboard](docs/images/dashboard.png) and [Historical Traffic Replay](docs/assets/historical-replay.jpg) | Assigned outcomes, warehouse delivery and offline coverage |
| [Native Experiments](docs/assets/native-experiments.jpg) and [Regression Radar](docs/images/regression-radar.png) | Flagsmith metrics, cohort uncertainty and links to paired examples |
| [Release Control](docs/images/release.png) | Probability, guardrails and the rollout decision |

[Three-minute demo script](docs/DEMO_SCRIPT.md) · [Open Flagsmith Cloud](https://app.flagsmith.com/) and select INTENT → INTENT Experiment → Experiments → INTENT ESCI Held-out Search Ranking (#1438) with a project-member account.

</details>

## What Flagsmith controls

| Capability | How INTENT uses it | Why it matters |
|---|---|---|
| Assignment and stable enrollment | `intent_search_ranking_engine` serves Lexical V1 as control and `hybrid_v2` as treatment. The SDK verifies the experiment and variant on each opaque identity. | Managed 50/50 allocation for a frozen, 100%-enrolled historical workload. |
| Exposure and conversion measurement | The outbox sends an exposure for each recognized assignment and a primary success only when the ranked list contains an Exact item in the first three positions. | Native counts reconcile with completed queries and judged outcomes. |
| Managed analysis | The Flagsmith warehouse processes seven metrics. Flagsmith produces native Bayesian lift, credible intervals and win probability. | The evidence is independently reviewable in the original experiment. |
| Rollout and rollback | Development uses `intent_storefront_policy` and the `INTENT beta merchant` segment. An approved pilot can change the storefront ranker via remote configuration, and rollback restores the prior policy. | Teams can preview a scoped change and require approval before applying it. |

```mermaid
flowchart LR
  Q["Hashed historical query identity"] --> F["Flagsmith assignment"]
  F --> R["Assigned ranker"]
  R --> E["Independent relevance evaluation"]
  E --> N["Flagsmith Experimentation"]
  N --> D["Release decision"]
  E --> D
```

The final replay used **seed 42**, one identity per eligible, deduplicated query and a frozen US test plan. The Development smoke reconciled **24** training identities in an isolated environment. Search algorithms and paired diagnostics run locally. Flagsmith supplies authoritative assignment, analysis and remote release controls. The benchmark records judged relevance from historical data. Purchases and clicks are outside its scope. [Event definitions and assignment](docs/FLAGSMITH_INTEGRATION.md) · [Experiment design](docs/EXPERIMENT_DESIGN.md)

## Data and ranking

The [Amazon Shopping Queries Dataset](https://github.com/amazon-science/esci-data) labels each query–product pair **E**xact, **S**ubstitute, **C**omplement or **I**rrelevant. INTENT keeps candidate metadata and ground-truth labels separate. The rankers were tuned on 400 training queries and frozen before held-out replay. The local storefront retrieves candidates from the full US catalog. Historical replay reranks the publisher’s known candidates.

| Scope | Recorded size |
|---|---:|
| Published products and judged pairs | 1,814,924 products · 2,621,288 pairs |
| Indexed US catalog and small-version judgments | 1,215,854 products · 600,001 pairs |
| Canonical US training and held-out queries | 20,862 train · 8,933 held out |
| Exact-eligible US hold-out | 8,932 |
| Native held-out / Development smoke identities | 8,000 / 24 |
| Full large-release split cases | 99,684 train · 30,969 test |

| Ranker | Formula and trade-off |
|---|---|
| Lexical V1 | Field-weighted BM25 with normalized tokens, phrase and brand agreement. Exact-token matches are interpretable and fast. Typos may miss useful candidates. |
| Hybrid V2 | Blends normalized BM25, token-set similarity and character trigrams with brand, model, numeric specification and accessory signals. Extra comparisons can recover misspellings and add latency. |

The runner verifies assignment, ranks the candidate list, then retrieves judgments and checkpoints measured outcomes. These statements are taken from [the replay worker](backend/benchmark/engine.py), with the intervening latency timer omitted.

```python
row["variant"] = assign(worker.sdk, identity, run["experiment_id"])
products = catalog.candidates(query_id)
# The worker records exposure time and validates the candidate list.
ranking = rankers[row["variant"]].rank(query, products, row["variant"])
ids = [hit.product.product_id for hit in ranking]
row.update(evaluate(ids, catalog.judgments(query_id)), status="complete", top_ids=ids[:10])
```

[Dataset provenance](docs/DATASET.md) · [Ranker details](docs/SEARCH_ENGINES.md) · [Limitations](docs/LIMITATIONS.md)

## Run locally

Use Git, Node.js 24, Python 3.12 and Windows PowerShell.

```powershell
git clone https://github.com/Delta17920/intent.git
cd intent
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1 -PrepareData
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

Open the [storefront](http://127.0.0.1:3200/store), [merchant console](http://127.0.0.1:3200/dashboard), or [FastAPI Swagger UI](http://127.0.0.1:3210/docs). Setup installs dependencies, verifies the official download, builds the DuckDB catalog and freezes the rankers. Use a [new Flagsmith environment](docs/FLAGSMITH_SETUP.md) for a native replay. The optional [Supabase setup](docs/SUPABASE_SETUP.md) enables a private PostgreSQL mirror. [Setup and reproduction commands](docs/REPRODUCIBILITY.md) · [Example environment](.env.example)

## Architecture and verification

| Layer | Technology and code |
|---|---|
| Public dashboard | Static HTML, CSS and SVG built from aggregate evidence by [a Node script](showcase/build.mjs) |
| Interactive UI and API | Next.js/React in [app/](app/) and [components/](components/), FastAPI on loopback in [backend/main.py](backend/main.py) |
| Ranking and data | BM25, RapidFuzz, Python, Polars/PyArrow and DuckDB in [backend/](backend/) |
| Experimentation and storage | Flagsmith Python SDK, managed warehouse and CLI. DuckDB checkpoint ledger and optional Supabase Postgres [migration](supabase/migrations/20261127000100_intent_schema.sql) |
| Verification | Pytest, Vitest, Playwright, ESLint and TypeScript. Run [verify_all.ps1](scripts/verify_all.ps1) with the local services running. |

The verified Supabase mirror accounted for **8,024** native benchmark sessions and **45,039** metric events. Local verification passed **9 Python tests, 2 frontend unit tests and 5 browser tests**, lint, type checking and the production build. The static dashboard was tested with JavaScript disabled at desktop and mobile widths. [Architecture diagrams and API reference](docs/ARCHITECTURE.md)

## Scope and credits

Existing judgment labels make historical replay repeatable. Current shopper behavior and full-catalog retrieval recall require separate evaluations. A follow-up experiment could test a predeclared query segment and validate full-storefront outcomes with authorized merchant traffic. [Limitations](docs/LIMITATIONS.md)

Built for Toggle Wars by WeMakeDevs with Flagsmith and open-source tooling. Dataset credit goes to Amazon Science and Reddy et al., [Shopping Queries Dataset: A Large-Scale ESCI Benchmark for Improving Product Search](https://arxiv.org/abs/2206.06588), distributed under the dataset’s [Apache-2.0 license](https://github.com/amazon-science/esci-data/blob/main/LICENSE). The INTENT repository has no separate project license file.
