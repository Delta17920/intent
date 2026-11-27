"""Mirror structured run metadata into the private INTENT Supabase schema."""

import argparse
from datetime import datetime, timezone
import json
import os
from uuid import UUID, uuid4, uuid5

from dotenv import load_dotenv
import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.types.json import Jsonb
import requests

from backend.catalog import DATA, ROOT
from backend.native import FEATURE, events_for


def connect():
    load_dotenv(ROOT / ".env.local")
    uri = os.getenv("INTENT_SUPABASE_DSN")
    if not uri:
        raise ValueError("Set INTENT_SUPABASE_DSN in the server shell or ignored .env.local.")
    options = conninfo_to_dict(uri)
    if options.get("sslmode") != "verify-full" or not str(options.get("host", "")).endswith((".supabase.co", ".supabase.com")):
        raise ValueError("Use a Supabase hostname and sslmode=verify-full.")
    return psycopg.connect(uri, connect_timeout=8)


def verify(database) -> None:
    marker = uuid4()
    with database.cursor() as cur:
        cur.execute("INSERT INTO intent.merchants(id,name,slug) VALUES (%s,%s,%s)", (marker, "Connection verification", marker.hex))
        cur.execute("SELECT name FROM intent.merchants WHERE id=%s", (marker,))
        if cur.fetchone() != ("Connection verification",):
            raise ValueError("Supabase insert and read verification failed.")
        cur.execute("UPDATE intent.merchants SET name=%s WHERE id=%s RETURNING name", ("Verified connection", marker))
        if cur.fetchone() != ("Verified connection",):
            raise ValueError("Supabase update verification failed.")
    database.rollback()
    (DATA / "supabase-verification.json").write_text(json.dumps({"verified_at": datetime.now(timezone.utc).isoformat()}), encoding="utf-8")


def mirror(database, data: dict, native: dict) -> int:
    run = data["run"]
    outcomes = data["outcomes"]
    if str(native["id"]) != str(run["experiment_id"]):
        raise ValueError("The cloud snapshot does not match this run.")
    run_id = UUID(run["id"])
    with database.cursor() as cur:
        cur.execute("""
            INSERT INTO intent.experiments(name,hypothesis,provider,external_experiment_id,environment_reference,feature_key,configuration,status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(provider,external_experiment_id,environment_reference)
            DO UPDATE SET configuration=excluded.configuration,status=excluded.status RETURNING id
        """, (native["name"], native["hypothesis"], run["provider"], native["id"], run["environment"], FEATURE,
              Jsonb(run["configuration"]), native["status"]))
        experiment_id = cur.fetchone()[0]
        cur.execute("""
            INSERT INTO intent.benchmark_runs(id,experiment_id,dataset_version,seed,requested_sessions,completed_sessions,
                algorithm_versions,configuration,status,started_at,completed_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(id)
            DO UPDATE SET completed_sessions=excluded.completed_sessions,status=excluded.status,completed_at=excluded.completed_at
        """, (run_id, experiment_id, run["dataset_version"], run["seed"], run["sessions"], run["completed"],
              Jsonb({"version": run["algorithm_version"], "configuration_manifest": run["manifest_hash"]}),
              Jsonb(run["configuration"]), run["status"], run["created_at"], run.get("completed_at")))
        sessions, events = [], []
        for row in outcomes:
            session = uuid5(run_id, str(row["position"]))
            sessions.append((session, run_id, row["identity"], row["query_hash"], row["cohort"], row["variant"],
                             row["delivery"] if row["variant"] else "not_enrolled", row["status"], row.get("latency_ms"),
                             row.get("end_to_end_ms"), bool(row["exact_top1"]) if "exact_top1" in row else None,
                             bool(row["exact_top3"]), row.get("ndcg"), row.get("reciprocal_rank"),
                             bool(row["irrelevant_top1"]) if "irrelevant_top1" in row else None,
                             row["delivery"], row.get("failure"), datetime.fromtimestamp(row["started_ms"] / 1000, timezone.utc)))
            events.extend((event["id"], session, event["event"], Jsonb(event["value"]), row["delivery"], row.get("attempts", 0),
                           datetime.fromtimestamp(event["time"] / 1000, timezone.utc)) for event in events_for(row, run["id"]))
        cur.executemany("""
            INSERT INTO intent.search_sessions VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(id) DO UPDATE SET exposure_status=excluded.exposure_status,event_delivery_status=excluded.event_delivery_status
        """, sessions)
        cur.executemany("""
            INSERT INTO intent.experiment_metric_events VALUES (%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(id) DO UPDATE SET delivery_status=excluded.delivery_status,delivery_attempts=excluded.delivery_attempts
        """, events)
        cur.executemany("""
            INSERT INTO intent.regression_findings(benchmark_run_id,cohort,metric,control_value,treatment_value,sample_sizes,uncertainty,status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(benchmark_run_id,cohort,metric)
            DO UPDATE SET control_value=excluded.control_value,treatment_value=excluded.treatment_value,
                          sample_sizes=excluded.sample_sizes,uncertainty=excluded.uncertainty,status=excluded.status
        """, [(run_id, group["cohort"], "intent_exact_match_top3", group["control"]["exact_top3"], group["treatment"]["exact_top3"],
               Jsonb({arm: group[arm]["sessions"] for arm in ("control", "treatment")}), Jsonb(group["interval"]), group["status"])
               for group in [data["analysis"]["overall"], *data["analysis"]["cohorts"]]])
    return len(sessions)


def sync_run(data: dict) -> int:
    environment = data["run"]["environment"]
    if environment not in ("development", "experiment"):
        raise ValueError("Unrecognized INTENT environment.")
    native = json.loads((DATA / f"native-{environment}.json").read_text(encoding="utf-8-sig"))
    with connect() as database:
        verify(database)
        return mirror(database, data, native["experiment"])


def main() -> None:
    command = argparse.ArgumentParser(description=__doc__)
    task = command.add_mutually_exclusive_group(required=True)
    task.add_argument("--verify", action="store_true")
    task.add_argument("--run", type=UUID)
    args = command.parse_args()
    try:
        if args.verify:
            with connect() as database:
                verify(database)
                print("Supabase insert, read, and update verified inside the isolated INTENT schema.")
        else:
            response = requests.get(f"http://127.0.0.1:3210/v1/replays/{args.run}/export", timeout=30)
            response.raise_for_status()
            print(f"Mirrored {sync_run(response.json())} measured sessions to Supabase.")
    except (ValueError, psycopg.Error, requests.RequestException) as error:
        raise SystemExit(f"Supabase operation failed ({type(error).__name__}). Check the private connection settings and schema migration.") from None


if __name__ == "__main__":
    main()
