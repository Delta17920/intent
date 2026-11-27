# Reproduce INTENT

## Read-only showcase

Build from the repository root with Node.js 24. Public aggregate JSON and the Flagsmith screenshot are bundled into HTML, CSS and static assets.

```powershell
node showcase/build.mjs
py -3.12 -m http.server 3250 --bind 127.0.0.1 --directory showcase/dist
```

Open [the local public-dashboard preview](http://127.0.0.1:3250). Stop the static server with Ctrl+C.

### Vercel

1. Import the updated INTENT repository into Vercel. Leave **Root Directory** at the repository root, `.`.
2. Use **Other** for Framework Preset. The checked-in [Vercel configuration](../vercel.json) sets build command `node showcase/build.mjs`, skips dependency installation and publishes `showcase/dist`.
3. Leave **Environment Variables** empty. Deploy and share the production domain. Open it in a private window to confirm visitors can access it under your project’s Deployment Protection settings.

The showcase renders the recorded evidence without a visitor login. Its link to Flagsmith leads to the authenticated vendor console. Interactive search, replay, import and release controls run in the local workspace. Supabase is private and optional for a local evidence mirror. [Vercel build configuration](https://vercel.com/docs/builds/configure-a-build) · [Vercel deployment protection](https://vercel.com/docs/deployment-protection)

## Local search and experiment workspace

Use Windows PowerShell, Node.js 24, Python 3.12 with the Windows Python launcher and Git. PowerShell scripts depend on Windows tooling. The static build and Python coverage module use portable commands once the inputs are prepared.

```powershell
git clone https://github.com/Delta17920/intent.git
cd intent
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1 -PrepareData
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

Setup creates `.venv`, installs Python and Node dependencies, downloads about 1.2 GB of official Parquet files, verifies their source hashes, creates the DuckDB catalog, and freezes both rankers on 400 training queries. For a manual environment install, use `py -3.12 -m venv .venv`, `.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt` and `npm ci`. The startup script binds Next.js to [port 3200](http://127.0.0.1:3200/dashboard) and FastAPI to [port 3210](http://127.0.0.1:3210/docs). Stop both with `powershell -ExecutionPolicy Bypass -File scripts/stop.ps1`.

| Configuration | Purpose | Required for | Sensitive |
|---|---|---|---|
| `INTENT_ADMIN_TOKEN` | Overrides the generated `data/admin-token`. | Optional local reproduction override | Yes |
| `INTENT_SUPABASE_DSN` | Verified TLS PostgreSQL URI for the private `intent` schema. | Optional Supabase mirror | Yes |
| `data/flagsmith-scope.json` | Separate development and held-out SDK keys and IDs, created by setup. | Native replay and remote storefront policy | Contains SDK credentials |
| Flagsmith CLI login | Manages environments, experiments and approved rollout actions. | Native setup, refresh and management | Yes |
| `data/native-*.json` and run parameters | Verified warehouse and experiment IDs, enrollment, split and plan seed. | Native benchmark | Local workspace files |

[.env.example](../.env.example) lists backend environment variables. The Next.js proxy uses a fixed loopback API origin. Supabase connects with a server-side Postgres DSN and CA bundle. Protected local files are excluded by [.gitignore](../.gitignore). For database migration and connection verification, follow [Supabase setup](SUPABASE_SETUP.md).

## Native replay

Use an isolated organization/project or dedicated environments for a new experiment. Sign in with `flagsmith login` if the CLI is installed. The pinned npm invocation below is the alternative. After setup, wait for both warehouses to show Connected before starting the Development smoke. [Flagsmith setup](FLAGSMITH_SETUP.md) · [Benchmark runbook](BENCHMARK_RUNBOOK.md)

```powershell
npm.cmd exec --yes --cache .npm-cache --package=@flagsmith/cli@2.0.0 -- flagsmith login
powershell -ExecutionPolicy Bypass -File scripts/setup_flagsmith.ps1 -OrganizationId YOUR_ORGANIZATION_ID
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start_experiment.ps1 -Environment development -Start
powershell -ExecutionPolicy Bypass -File scripts/run_benchmark.ps1 -Environment development -Sessions 24
powershell -ExecutionPolicy Bypass -File scripts/refresh_experiment.ps1 -Environment development -Run YOUR_DEVELOPMENT_RUN_UUID

powershell -ExecutionPolicy Bypass -File scripts/start_experiment.ps1 -Environment experiment -Start
powershell -ExecutionPolicy Bypass -File scripts/run_benchmark.ps1 -Environment experiment -Sessions 8000 -Seed 42
powershell -ExecutionPolicy Bypass -File scripts/refresh_experiment.ps1 -Environment experiment -Run YOUR_HELD_OUT_RUN_UUID
powershell -ExecutionPolicy Bypass -File scripts/export_results.ps1 -Run YOUR_HELD_OUT_RUN_UUID
```

Replace the placeholders with your organization and returned run IDs. Reconcile after the outbox drains and the warehouse processes the events. Open [Replay](http://127.0.0.1:3200/replay) for counts, [Native Experiments](http://127.0.0.1:3200/experiments) for vendor metrics and [Regression Radar](http://127.0.0.1:3200/regressions) for cohort analysis. To generate paired examples on a completed held-out run, use `.\.venv\Scripts\python.exe -m backend.benchmark.findings --run YOUR_HELD_OUT_RUN_UUID`. [Release policy](RELEASE_POLICY.md) provides the preview and approval commands.

### Full offline audit

```powershell
.\.venv\Scripts\python.exe -m backend.benchmark.coverage --workers 12
```

The published audit used the frozen configuration and official large-release candidates. Inspect the aggregates and per-query exports in local Replay after the run. The coverage module leaves the native benchmark untouched.

## Verification

On a running loopback workspace with Chrome installed, `powershell -ExecutionPolicy Bypass -File scripts/verify_all.ps1` runs the Python suite, ESLint, TypeScript, Vitest, Next.js production build, Playwright and the HTTP smoke script. The Python suite includes official split and dataset checks, deterministic ranking, event delivery accounting, API validation, SDK assignment and reconciliation tests. Run `scripts/verify_supabase.ps1` with an authorized, configured DSN for the separate live insert/read/update verification, which rolls back its test row.
