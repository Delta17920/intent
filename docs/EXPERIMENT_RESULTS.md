# INTENT experiment results

**Release recommendation: retain Lexical V1.** Flagsmith’s recorded estimates slightly favor Hybrid V2, with 55.4% win probability and a 95% credible interval that spans zero. The completed replay reconciled and both guardrails passed. The recommendation was recorded while the native experiment remained Running. The local release history contains no applied finalization, pilot or rollback at the snapshot date.

## Randomized held-out replay

Experiment **1438**, INTENT ESCI Held-out Search Ranking. The 8,000 historical US query identities used 100% enrollment and an intended 50/50 split. The native snapshot is dated 27 November 2026, 23:22 IST. All exposures were reconciled against the completed local ledger. [Native snapshot](evidence/native-results.json) · [Local review snapshot](evidence/release-review.json) · [Run record](RESULTS.md)

| Metric | Lexical V1 | Hybrid V2 | Hybrid change | Desired direction |
|---|---:|---:|---:|---|
| Assigned and measured | 3,972 | 4,028 | +56 | Allocation check |
| **Exact in top three** | **3,472 / 3,972 (87.41%)** | **3,525 / 4,028 (87.51%)** | **+0.10 pp** | Higher |
| Exact first | 63.39% | 64.70% | +1.30 pp | Higher |
| nDCG@10 | 0.7088 | 0.7118 | +0.0029 | Higher |
| Exact reciprocal rank | 0.7643 | 0.7705 | +0.0062 | Higher |
| Irrelevant first | 9.67% | 9.88% | +0.21 pp | Lower |
| Mean ranking latency | 3.01 ms | 3.57 ms | +0.56 ms | Lower |
| Search failures | 0 | 0 | 0 | Lower |
| Local p95 ranking latency | 7.90 ms | 9.09 ms | +1.20 ms | Lower |

Differences use unrounded values. nDCG weights judged relevance toward higher positions. Reciprocal rank gives an outcome of 1/rank for the first Exact result and zero when none is retrieved. A native occurrence corresponds to at most one success per historical identity. Timing isolates ranking from Flagsmith SDK and retrieval time.

![Flagsmith’s native lift estimate near zero and its 95% credible interval from −1.55% to +1.78%](assets/native-lift.svg)

The native **+0.115% relative lift** is distinct from the **+0.10 percentage-point** observed difference. The screenshot displays Flagsmith’s rollout banner with 55% win probability. INTENT requires at least 95%, a fully positive credible interval, supporting reconciled local evidence and passing guardrails. Local analysis uses frequentist Newcombe intervals for absolute rate differences. [Original Flagsmith screenshot](images/flagsmith-held-out.png) · [Flagsmith analysis guide](https://docs.flagsmith.com/experimentation/analyse-an-experiment) · [Release policy](RELEASE_POLICY.md)

The separate Development smoke run, experiment **1435**, reconciled 24 training identities. Lexical delivered 14 primary successes in 14 exposures. Hybrid delivered seven in 10.

## Search Regression Radar

| Cohort | Lexical n | Hybrid n | Lexical top three | Hybrid top three | Hybrid change (95% interval) |
|---|---:|---:|---:|---:|---:|
| Model number | 206 | 185 | 84.47% | 80.00% | −4.47 pp (−12.14 to +3.11) |
| Accessory | 130 | 140 | 92.31% | 87.86% | −4.45 pp (−11.76 to +2.91) |
| Numeric specification | 567 | 570 | 82.54% | 84.91% | +2.37 pp (−1.93 to +6.67) |
| Potential misspelling | 159 | 161 | 81.13% | 85.71% | +4.58 pp (−3.62 to +12.77) |
| Brand-specific | 2,161 | 2,203 | 88.48% | 88.52% | +0.04 pp (−1.86 to +1.94) |

Radar applies heuristic precedence when a query matches multiple cohorts. It also records exact phrases, long-tail descriptions, short generic queries and standard products. It requires at least 50 identities in each arm for a cohort interval. These intervals are exploratory and unadjusted for multiple comparisons. [All cohort counts and intervals](evidence/release-review.json)

| Historical query | Lexical first Exact | Hybrid first Exact | Why it matters |
|---|---|---|---|
| `x hail puzzle album cd` | Rank 3, RECUTMS Photo Album (`B07MY45M72`) | Rank 6, same ASIN | The first independently judged Exact item fell out of the top three. |
| `manesa sanga` | Rank 7, Huyo Ni Chaguo Langu (`B07HYFV8R6`) | Rank 1, Amenishika Bwana (`B07JBRJX1J`) | Hybrid surfaced an independently judged Exact item first. |

These are paired diagnostics. Both arms ranked the same candidate list. Each displayed product has the dataset’s E judgment. The examples illustrate mechanisms and ranking movement alongside the randomized aggregate.

## Full-release offline audit

The frozen rankers scored all **130,653** cases in the publisher’s two splits across **130,652** distinct query IDs, **261,306** ranking executions and **2,621,288** judgments. Both rankers received identical candidate lists for every case.

| Published test locale | Cases | Lexical top three | Hybrid top three | Change |
|---|---:|---:|---:|---:|
| All locales | 30,969 | 93.10% | 94.00% | +0.89 pp |
| United States | 22,458 | 94.30% | 94.69% | +0.40 pp |
| Spain | 3,844 | 89.93% | 91.18% | +1.25 pp |
| Japan | 4,667 | 89.97% | 92.97% | +3.00 pp |

Top-three rates use the 30,968 published test cases with an Exact candidate. Mean test nDCG@10 improved from 0.8318 to 0.8442. The full audit includes training cases and locales outside calibration and sent zero events to Flagsmith. It establishes diagnostic coverage. The randomized US test governs the recorded global release recommendation. [All aggregate groups](evidence/full-esci-summary.json) · [Dataset provenance](DATASET.md)
