# Limitations

- The replay measures reranking of ESCI's judged candidate sets. It cannot estimate full-catalog retrieval recall, shopper conversion rates, or current traffic.
- The replay uses the US locale as the publisher's language grouping. Some queries contain other languages, and INTENT did not run a second language filter. Canonical deduplication cannot detect every paraphrase.
- Cohort classifications are heuristic, with overlapping properties resolved by precedence. Their unadjusted intervals are exploratory.
- Candidate sizes, concurrent execution, local caches and hardware affect measured ranking times. SDK round trips are included in end-to-end latency and excluded from ranking latency.
- ESCI product metadata omits images and prices in this workspace. Listings use catalog placeholders and a demo bag.
- Supabase requires a separately configured and verified private database connection. Until then, the DuckDB ledger is authoritative.
