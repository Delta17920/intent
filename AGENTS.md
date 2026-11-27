# INTENT

Work from this directory. Run all servers on loopback. Keep INTENT's configuration and dependencies inside this workspace.

Read PROGRESS.md before continuing. Keep data, caches, credentials, and run artifacts out of source control. Never send raw shopper queries to analytics vendors.

Preserve the official ESCI split. Use only training queries to tune rankers. Keep judgment labels out of ranking inputs. Distinguish catalog retrieval, paired diagnostics, and native randomized replay. Record only executed measurements. Require explicit approval to apply a release or rollback.

<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->
