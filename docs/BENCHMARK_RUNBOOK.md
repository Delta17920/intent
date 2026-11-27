# Benchmark runbook

Start the loopback application with outbound access to the two INTENT Flagsmith environments when running a native benchmark.

```powershell
.\scripts\start_experiment.ps1 -Environment development -Start
.\scripts\run_benchmark.ps1 -Environment development -Sessions 24
.\scripts\refresh_experiment.ps1 -Environment development -Run <development-run-uuid>
.\scripts\start_experiment.ps1 -Environment experiment -Start
.\scripts\run_benchmark.ps1 -Sessions 8000 -Seed 42
.\scripts\refresh_experiment.ps1 -Environment experiment -Run <held-out-run-uuid>
.\scripts\export_results.ps1 -Run <held-out-run-uuid>
```

Open the replay page to inspect counts, checkpoint status and event receipts. Wait for delivery to finish before refreshing native results. Flagsmith limits analysis refresh to once every five minutes. If an interrupted run is resumable, use `-Resume <run-uuid>` and the original run inputs. Ambiguous event delivery requires manual reconciliation to avoid duplicate events.

The final run `b0e073c6-2ae7-4738-b849-278169bfa389` is already complete in this workspace. A second held-out run against experiment 1438 is blocked. Paired replay findings can be regenerated with `.\.venv\Scripts\python.exe -m backend.benchmark.findings --run <held-out-run-uuid>`.

## Full ESCI offline coverage

```powershell
.\.venv\Scripts\python.exe -m backend.benchmark.coverage --workers 12
```

The runner verifies the official Parquet files and the frozen ranker manifest. It ranks the published full-release candidate lists with both engines and evaluates their results against separate labels. The Replay page shows published train and test results by locale. The CSV and JSON are written to `data/exports/full-esci-queries.csv` and `data/exports/full-esci-summary.json` after the case counts reconcile. The offline audit sends zero events to Flagsmith.
