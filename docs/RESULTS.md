# Recorded benchmark runs

[Experiment results](EXPERIMENT_RESULTS.md) contains the comparison tables, interpretation, cohort evidence and original Flagsmith screenshot.

| Scope | Recorded identifier | Evidence |
|---|---|---|
| Held-out native replay | Flagsmith experiment 1438, run `b0e073c6-2ae7-4738-b849-278169bfa389` | [Native aggregate snapshot](evidence/native-results.json) and [release review](evidence/release-review.json) |
| Development smoke | Flagsmith experiment 1435 | [Native aggregate snapshot](evidence/native-results.json) |
| Full-release offline audit | `intent-rank-1` frozen rankers on the publisher’s complete large release | [Aggregate summary by locale and split](evidence/full-esci-summary.json) |

The earlier network-blocked Development attempt recorded 24 assignment failures and emitted zero exposures. The completed Development and held-out replays were independently read back from the private Supabase mirror. Raw run exports and the full per-query audit CSV are available in the originating local workspace. [Benchmark runbook](BENCHMARK_RUNBOOK.md)
