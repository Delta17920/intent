# Flagsmith setup

The current workspace uses the **INTENT** project **56226** in organization **42035**. The project contains the two INTENT environments, INTENT flags and its beta merchant segment. [Flagsmith agent setup](https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent)

| Environment | Native experiment | Use |
|---|---|---|
| INTENT Development | 1435 | Training replay and storefront assignments |
| INTENT Experiment | 1438 | Frozen held-out historical replay |

Both managed warehouses were verified as connected. Open the native links from the app's [Experiments page](http://127.0.0.1:3200/experiments).

The primary flag is `intent_search_ranking_engine`, with Lexical V1 at the reserved control key and Hybrid V2 at the treatment key `hybrid_v2`. Independent flag `intent_storefront_policy` and feature-scoped segment `INTENT beta merchant` support an authorized Development rollout.

Use an authenticated Flagsmith CLI and `scripts/setup_flagsmith.ps1 -OrganizationId <id>` for a dedicated project. Only pass `-SharedProjectId <id>` if using an authorized existing project. Flagsmith's Warehouse tab can initiate the first event. Use `scripts/start_experiment.ps1 -Environment development -Start` after the warehouse reports Connected. Read `BENCHMARK_RUNBOOK.md` for reconciliation and the held-out order. [Official warehouse setup](https://docs.flagsmith.com/experimentation/connect-a-warehouse)
