# Held-out results

Native Flagsmith experiment **1438** processed results as of **27 November 2026, 23:22 IST**. Run `b0e073c6-2ae7-4738-b849-278169bfa389` used the frozen 8,000-query plan. All assignments, outcomes and event batch receipts reconciled. There were zero failed searches.

| Metric | Lexical V1 | Hybrid V2 |
|---|---:|---:|
| Assigned exposure | 3,972 | 4,028 |
| Exact top-three events | 3,472 | 3,525 |
| Exact top-three rate | 87.41% | 87.51% |
| nDCG@10 | 0.7088 | 0.7118 |
| Exact top-one events | 2,518 | 2,606 |
| MRR | 0.7643 | 0.7705 |
| Irrelevant first results | 9.67% | 9.88% |
| Mean ranking latency | 3.01 ms | 3.57 ms |
| p95 ranking latency | 7.90 ms | 9.09 ms |

Hybrid's lift was +0.10 percentage points, or +0.115% relative. Flagsmith estimated a 55.4% chance to beat control and a 95% credible interval of −1.55% to +1.78% on relative lift. Both local guardrails passed. **Retain Lexical V1.**

The supplied Flagsmith screenshot showed a rollout banner at 55%. The results API confirmed the probability and interval above. INTENT's release rule requires at least 95% win probability and an interval entirely above zero, along with reconciled local evidence and passing guardrails. [Flagsmith analysis guide](https://docs.flagsmith.com/experimentation/analyse-an-experiment) · [Verified aggregate snapshot](evidence/native-results.json)

The model-number and accessory cohorts each dropped about 4.5 percentage points. Potential misspellings rose about 4.6 percentage points. The exploratory intervals for all three crossed zero.

The paired diagnostic query `x hail puzzle album cd` moved an Exact product from third to sixth. In `manesa sanga`, an Exact product moved from seventh to first. Both examples use identical labeled candidates for each ranker. They explain observed ranking movement and remain outside randomized results.

Development experiment **1435** matched 14 exposures and 14 primary successes for Lexical, and 10 exposures and seven successes for Hybrid. An earlier Development attempt recorded 24 connection-blocked assignments and emitted zero experimental exposures.

## Full-release offline audit

Both frozen rankers scored **130,652 distinct query IDs**, **130,653 published split cases** and **2,621,288 judgments** across the US, Spain and Japan. The run reconciled **261,306 ranking executions**. One query ID appears in both official splits. The audit uses paired candidate-set reranking, and published train cases are reported separately on the Replay page.

| Published test cases | Queries | Lexical exact in top three | Hybrid exact in top three | Change |
|---|---:|---:|---:|---:|
| All locales | 30,969 | 93.10% | 94.00% | +0.89 pp |
| US | 22,458 | 94.30% | 94.69% | +0.40 pp |
| Spain | 3,844 | 89.93% | 91.18% | +1.25 pp |
| Japan | 4,667 | 89.97% | 92.97% | +3.00 pp |

Exact top-three rates use the 30,968 test cases with an Exact candidate. The change uses the unrounded rates. Mean nDCG@10 on all 30,969 test cases rose from 0.8318 to 0.8442. This diagnostic includes locales outside the US calibration scope and supplements the 8,000-query randomized Flagsmith evidence.

[Open the local Replay page](http://127.0.0.1:3200/replay) · [Published aggregate summary](evidence/full-esci-summary.json)

Replay provides the per-query CSV after the local audit runs.
