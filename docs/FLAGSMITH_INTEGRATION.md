# Flagsmith integration

| Capability | INTENT implementation | Why it matters |
|---|---|---|
| Native assignment | `intent_search_ranking_engine` serves `lexical_v1` under the reserved control key and `hybrid_v2` under its treatment key. The SDK checks enabled state, experiment ID, enrollment and assigned variant. | The same hashed replay identity gets a stable managed assignment. |
| Exposure and outcome delivery | The checkpointed worker records one `$flag_exposure` per accepted assignment and delivers it with measured events using the Flagsmith SDK envelope. | Each successful primary event follows independent evaluation, and native counts can be reconciled with the actual workload. |
| Analysis | Flagsmith’s managed warehouse ingests the events and produces native Bayesian win probability, lift and credible interval. | INTENT can review native inference alongside its own guardrails and cohort analysis. |
| Environment isolation | INTENT Development runs training smoke tests and storefront policy. INTENT Experiment handles the frozen US hold-out. | Smoke events and storefront traffic stay out of the held-out comparison. |
| Remote rollout and rollback | The separate `intent_storefront_policy` flag supports the feature-scoped `INTENT beta merchant` segment. Approved local scripts can apply a pilot, restore its captured state or finalize a native winner. | Search behavior can change with remote configuration. Eligibility and the release decision stay explicit. |

Ranking and the paired offline audit execute locally. Managed allocation, native analysis and the remote release workflow use Flagsmith.

```mermaid
flowchart LR
  Q["Historical query and hashed identity"] --> A["Flagsmith SDK assignment"]
  A --> R["Assigned ranker"]
  R --> J["Independent ESCI evaluation"]
  J --> W["Exposure and metric outbox"]
  W --> N["Flagsmith warehouse and native analysis"]
  N --> D["INTENT release decision"]
  J --> D
```

The runner hashes the run UUID and canonical query ID into an opaque identity. The official test split and seed 42 set the final 8,000-query plan. After assignment passes validation, the runner timestamps the exposure and ranks the label-free candidates with the assigned engine. It looks up the judgments after ranking. `events_for` builds an exposure for each recognized assignment, with a failure event if that assigned ranker fails. `publish` delivers the events in checkpointed batches. The primary success event requires a completed ranking with an Exact candidate in the first three results. Invalid assignments remain in the local accounting and emit zero exposures. Raw query text is kept local.

| Flagsmith metric | Event | Aggregation | Goal |
|---|---|---|---|
| Exact product in top three | `intent_exact_match_top3` | Occurrence | Increase |
| Exact first result | `intent_exact_match_top1` | Occurrence | Increase |
| nDCG at ten | `intent_ndcg_at_10` | Mean | Increase |
| Exact reciprocal rank | `intent_reciprocal_rank` | Mean | Increase |
| Irrelevant first result | `intent_irrelevant_top1` | Occurrence | Decrease |
| Ranking latency | `intent_search_latency_ms` | Mean | Decrease |
| Search failure | `intent_search_failure` | Occurrence | Decrease |

For the submission, the static dashboard shows the checked-in [aggregate native snapshot](evidence/native-results.json) and [original Flagsmith screenshot](images/flagsmith-held-out.png). Members can use [Flagsmith Cloud](https://app.flagsmith.com/) and open **INTENT → INTENT Experiment → Experiments → INTENT ESCI Held-out Search Ranking** (#1438). The loopback app’s Experiments page also links to the authenticated native run for a configured workspace.

[Configuration](FLAGSMITH_SETUP.md) · [Experiment design](EXPERIMENT_DESIGN.md) · [Native results](EXPERIMENT_RESULTS.md) · [Release policy](RELEASE_POLICY.md)
