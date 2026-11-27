# INTENT implementation log

- Started in a dedicated subdirectory with independent configuration and loopback ports. Read the Amazon ESCI sources and Flagsmith's official experimentation and CLI documentation.
- The official examples and product Parquet files are Git LFS objects. The downloader verifies the published SHA-256 hashes and the Parquet file markers.
- Prepared 1,215,854 US products and 600,001 judged pairs. The normalized split has 20,862 training queries and 8,932 exact-eligible held-out queries.
- Froze both ranker configurations on 400 training queries. The native plan uses seed 42 and 8,000 distinct held-out queries.
- Created INTENT Development and INTENT Experiment. Both managed warehouses are Connected. Development experiment 1435 reconciled 24 measured sessions after an initial network-blocked attempt.
- Held-out experiment 1438 reconciled 8,000 assigned, completed and delivered sessions. Lexical V1 converted 3,472 / 3,972 and Hybrid V2 converted 3,525 / 4,028. Flagsmith's inference was inconclusive. The release recommendation is to retain Lexical V1.
- Exports and browser captures are under ignored `data/exports/` and `data/screenshots/`. Paired diagnostics come from a bounded sample of completed held-out rows.
- Applied the isolated schema and merchant seed to the dedicated INTENT Supabase project. Verified certificate-backed insert, read, and update operations. Mirrored both verified replays and independently read back 8,024 sessions and 45,039 metric events, including matching held-out arm and conversion counts. The local ledger uses DuckDB, and the restarted app reports Supabase verification.
- Verified local evidence, sandbox authorization failures, canonical dataset separation, guarded catalog imports, browser flows, production compilation and stable native assignment. Runtime versions include Node 24.14.1, Next.js 16.4.6, Python 3.11.8 on this machine, DuckDB 1.5.6, Flagsmith CLI 2.0 and Flagsmith Python SDK 6.7.0.
- The workspace now contains only INTENT. Its Flagsmith CLI and dependencies are available from its own local cache.
- Flagsmith project 56226 is named INTENT. Verified both INTENT environments, both flags, the beta merchant segment, and the seven metrics and recorded native results for each experiment after the project cleanup.
- Reconciled the complete ESCI offline audit with both frozen rankers. It covers 130,652 distinct query IDs, 130,653 published split cases, 2,621,288 judgments, and 261,306 ranking executions. The Replay page serves both artifacts and shows results by locale and split.
- Added the full audit summary to the main dashboard with a link to the Replay breakdown and exports. Verified the desktop and mobile layout, the 8,000-session native result, and the live Supabase mirror of 8,024 sessions.
- Reconciled the latest native result and added the same release recommendation, probability threshold, and credible-interval chart to Native Experiments and Release Control.
