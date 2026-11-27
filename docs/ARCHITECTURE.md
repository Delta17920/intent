# Architecture

The Next.js app runs on loopback port 3200. Its allowlisted API route forwards requests to FastAPI on port 3210. Catalog and benchmark data live in separate DuckDB files. Merchant imports use a separate transactional local index.

```mermaid
flowchart LR
  A["Store or historical replay"] --> B["Flagsmith identity evaluation"]
  B --> C["Assigned ranker"]
  D["Label-free candidate set"] --> C
  C --> E["Ranked product IDs"]
  E --> F["Independent ESCI evaluator"]
  G["Judgments"] --> F
  F --> H["DuckDB outcome ledger and event outbox"]
  H --> I["Flagsmith native warehouse"]
  H --> J["INTENT Regression Radar"]
  H --> K["Optional Supabase metadata mirror"]
  I --> L["Release review"]
  J --> L
```

The store uses full-catalog shortlist retrieval and an assigned ranker. Paired diagnostics show both engines on the same candidate list. The batch runner measures only the assigned engine per historical identity and retrieves judgments afterward.

Only the loopback API accepts local administrator credentials for replay creation and import. The browser can upload a bounded CSV using an explicitly entered local token. Flagsmith administrative operations use the authenticated CLI. Raw catalog and query text stay local.
