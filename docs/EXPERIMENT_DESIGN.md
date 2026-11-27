# Experiment design

Hypothesis: Hybrid V2 increases exact-product presence in the first three results for the held-out historical ESCI US queries with an Exact candidate.

- Standard allocation is 100% enrollment and 50% treatment using the Flagsmith native rollout.
- The official test split is reserved for the final 8,000 unique query plan, fixed with seed 42.
- Flagsmith must confirm the expected experiment ID and keyed variant for each hashed identity.
- Successful primary events follow actual ranking and independent relevance evaluation. Supporting outcomes include nDCG@10, exact top one, reciprocal rank, irrelevant first result, ranking latency and search failure.
- Release guardrails permit at most a 2 percentage point increase in irrelevant first results. Latency passes when p95 is within 40 ms of control or within 2.5 times control.
- Flagsmith supplies Bayesian primary inference. INTENT estimates exploratory 95% Newcombe intervals for local cohort effects, with a 50-identity minimum for each arm.

The freeze manifest is `data/frozen.json`. Identity evaluation, local measurement and event outbox delivery are independently recorded. Only the historical randomized workload contributes experimental exposures. [Flagsmith experimentation analysis](https://docs.flagsmith.com/experimentation/analyse-an-experiment)
