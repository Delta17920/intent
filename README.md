# INTENT

**Know when you have enough evidence to change search ranking.**

A ranking update can move relevant products up in one query and bury them in another. INTENT replays real retail queries, reads the publisher’s relevance judgments, and takes a search team from experiment assignment to a release decision. A real storefront and side-by-side inspector let you trace a change back to the products that moved.

![INTENT dashboard showing the full ESCI audit and native Flagsmith experiment](docs/images/dashboard.png)

## The result

**Keep Lexical V1 as the global baseline.** Hybrid V2 led the 8,000-query randomized test by **0.10 percentage points** on the primary metric. Flagsmith estimated a **55.4%** chance that Hybrid beats the control. The **95% credible interval on relative lift, −1.55% to +1.78%, crosses zero**. Both measured guardrails passed. INTENT requires at least **95%** win probability, a positive credible interval, and supporting local evidence before recommending a global Hybrid rollout.

The Flagsmith screenshot accompanying this run displayed a rollout banner at 55%. The live results API returned the same probability and interval shown below. Flagsmith’s guide describes the rollout banner at 95%. INTENT uses the observed estimates and its explicit release rule. [Flagsmith analysis guide](https://docs.flagsmith.com/experimentation/analyse-an-experiment) · [Release policy](docs/RELEASE_POLICY.md)

![Flagsmith’s native results for 8,000 INTENT sessions, showing a 55% win probability for Hybrid V2 and a credible interval crossing zero](docs/images/flagsmith-held-out.png)

![INTENT release decision with 55.4% win probability, a 95% threshold and a credible interval crossing zero](docs/images/release.png)

### 1. Randomized Flagsmith experiment

**Hypothesis.** Hybrid V2 improves the share of eligible historical US shopping queries with an exact product in the first three results. Lexical V1 served as control. Flagsmith enrolled 100% of the planned sample and was configured for a 50/50 split. Each of the **8,000** assigned queries was ranked once, verified against independent judgments, and reconciled with native Flagsmith counts.

| Metric | Lexical V1 | Hybrid V2 | Desired direction |
|---|---:|---:|---|
| Assigned queries | 3,972 | 4,028 | Allocation check |
| **Exact product in top three** | **3,472 / 3,972 (87.41%)** | **3,525 / 4,028 (87.51%)** | Higher |
| Exact product first | 63.39% | 64.70% | Higher |
| nDCG@10 | 0.7088 | 0.7118 | Higher |
| Exact reciprocal rank | 0.7643 | 0.7705 | Higher |
| Irrelevant product first | 9.67% | 9.88% | Lower |
| Mean ranking latency | 3.01 ms | 3.57 ms | Lower |
| Search failures | 0 | 0 | Lower |

The local p95 ranking time was **7.90 ms → 9.09 ms**. The model-number and accessory cohorts each fell about **4.5 percentage points**, while potential misspellings gained about **4.6 points**. Those cohort intervals crossed zero. The 24-query Development smoke run also reconciled against Flagsmith. [Recorded results](docs/RESULTS.md) · [Native aggregate evidence](docs/evidence/native-results.json) · [Experiment design](docs/EXPERIMENT_DESIGN.md)

### 2. Full-release offline audit

Both frozen rankers scored **130,652 distinct query IDs** across the US, Spain, and Japan. One ID appears in both published splits. The published train and test cases add up to **130,653 cases**, giving **261,306 ranking executions** against **2,621,288 judgments**.

| Published test locale | Cases | Lexical top-three exact | Hybrid top-three exact | Change |
|---|---:|---:|---:|---:|
| All locales | 30,969 | 93.10% | 94.00% | +0.89 pp |
| US | 22,458 | 94.30% | 94.69% | +0.40 pp |
| Spain | 3,844 | 89.93% | 91.18% | +1.25 pp |
| Japan | 4,667 | 89.97% | 92.97% | +3.00 pp |

Top-three percentages use cases with an exact candidate. Across the published test split, nDCG@10 rose from **0.8318 to 0.8442**. Both engines saw the same candidate list in each paired case. The audit includes training cases and locales outside the calibration scope, so the randomized US hold-out is the release evidence. [Full aggregate audit](docs/evidence/full-esci-summary.json) · [Dataset and limitations](docs/DATASET.md)

## See the workflow

1. **Search.** The storefront ranks real ESCI product listings. Use Developer view to see the served ranking strategy.
2. **Inspect.** Compare both rankers on the same judged query. In a held-out diagnostic, the first exact match for `x hail puzzle album cd` moved from third to sixth.
3. **Measure.** Replay shows assignment, execution, and delivery counts. Native Experiments shows the primary and supporting metrics reported by Flagsmith.
4. **Investigate.** Regression Radar shows cohort uncertainty and links each paired example back to the inspector.
5. **Decide.** Release Control shows the probability threshold, the credible interval, the guardrails, and the explicit approval workflow.

[Three-minute demo script](docs/DEMO_SCRIPT.md) · [Regression Radar screenshot](docs/images/regression-radar.png) · [Mobile release screenshot](docs/images/release-mobile.png)

## Run locally

Use Windows PowerShell, Node.js 24, Python 3.12 with the Windows Python launcher, and Git.

```powershell
git clone https://github.com/Delta17920/intent.git
cd intent
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1 -PrepareData
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

Open the [local storefront](http://127.0.0.1:3200/store), [dashboard](http://127.0.0.1:3200/dashboard), or [loopback API](http://127.0.0.1:3210/docs). Setup downloads about 1.2 GB of official Parquet data, checks the source hashes, builds the DuckDB catalog, and freezes both rankers after a 400-query training calibration. Stop services with `powershell -ExecutionPolicy Bypass -File scripts/stop.ps1`.

To reproduce the full offline audit:

```powershell
.\.venv\Scripts\python.exe -m backend.benchmark.coverage
```

The checkout includes screenshots and aggregate evidence. Live randomized experiments require your own Flagsmith configuration. A verified Supabase connection enables the optional benchmark mirror. [Flagsmith setup](docs/FLAGSMITH_SETUP.md) · [Supabase setup](docs/SUPABASE_SETUP.md) · [Benchmark runbook](docs/BENCHMARK_RUNBOOK.md)

## Architecture

```mermaid
flowchart LR
    UI["Next.js storefront and console"] --> API["FastAPI on loopback"]
    API --> Engine["Lexical V1 / Hybrid V2"]
    API --> DuckDB["DuckDB catalog and replay ledger"]
    Flagsmith["Flagsmith native experiments"] -->|assign a ranker| Replay["Historical replay"]
    Replay --> Engine
    Engine --> Judge["Evaluate using independent ESCI judgments"]
    Judge --> DuckDB
    Replay -->|exposures and metric events| Flagsmith
    DuckDB -->|optional benchmark mirror| Supabase["Private Supabase schema"]
    DuckDB --> Review["Regression Radar and release control"]
    Flagsmith --> Review
```

Lexical V1 uses weighted BM25 with phrase and brand matching. Hybrid V2 combines it with token and trigram similarity plus model, specification, and accessory signals. Both rankers receive the same kinds of input, and paired diagnostics use identical candidate lists. The replay records assignments, outcomes, and delivery receipts. In this workspace, Supabase was verified against **8,024 native benchmark sessions** and **45,039 metric events**. The full offline audit is available through the local Replay exports.

| Path | Responsibility |
|---|---|
| `app/`, `components/` | Storefront, inspector, analysis console and loopback API proxy |
| `backend/` | Search rankers, experiment SDK, FastAPI routes, evaluator and ledger |
| `backend/benchmark/` | Replay, reconciliation, paired findings and full-release audit |
| `scripts/`, `supabase/` | Setup, verification, isolated schema and safeguarded release actions |
| `docs/` | Methodology, measured evidence, screenshots and demo script |

[Architecture](docs/ARCHITECTURE.md) · [Search algorithms](docs/SEARCH_ENGINES.md) · [Scope and limitations](docs/LIMITATIONS.md)

## Verify the build

Start both loopback services and have Google Chrome installed for Playwright. Run `powershell -ExecutionPolicy Bypass -File scripts/verify_all.ps1` for Python tests, ESLint, TypeScript, frontend tests, production build, browser tests, and the loopback smoke check.

Amazon Shopping Queries ESCI is published by Amazon Science under Apache 2.0. Dataset files, private environment settings, and raw replay exports are kept local. [Official dataset and license](https://github.com/amazon-science/esci-data)
