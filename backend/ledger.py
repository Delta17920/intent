"""Durable local measurements and event delivery state."""

import json
from pathlib import Path
from threading import RLock

import duckdb

from backend.catalog import DATA


class Ledger:
    def __init__(self, root: Path = DATA):
        self.root = root
        self.lock = RLock()
        self.db = duckdb.connect(str(root / "results.duckdb"))
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS runs (id VARCHAR PRIMARY KEY, created_at TIMESTAMP DEFAULT now(), value JSON NOT NULL);
            CREATE TABLE IF NOT EXISTS outcomes (run_id VARCHAR, position INTEGER, value JSON NOT NULL, delivery VARCHAR NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(run_id,position));
            CREATE TABLE IF NOT EXISTS activity (id VARCHAR PRIMARY KEY, engine VARCHAR NOT NULL, elapsed DOUBLE NOT NULL, hit_count INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT now());
        """)
        self.db.execute("UPDATE outcomes SET delivery='uncertain' WHERE delivery='sending'")

    def run(self, run_id: str) -> dict | None:
        with self.lock:
            row = self.db.execute("SELECT value FROM runs WHERE id=?", [run_id]).fetchone()
        return json.loads(row[0]) if row else None

    def runs(self) -> list[dict]:
        with self.lock:
            rows = self.db.execute("SELECT value FROM runs ORDER BY created_at DESC").fetchall()
        return [json.loads(row[0]) for row in rows]

    def save(self, run: dict) -> None:
        with self.lock:
            self.db.execute("""
                INSERT INTO runs(id,value) VALUES (?,?) ON CONFLICT(id) DO UPDATE SET value=excluded.value
            """, [run["id"], json.dumps(run)])

    def add(self, run_id: str, outcomes: list[dict]) -> None:
        if not outcomes:
            return
        with self.lock:
            self.db.executemany("""
                INSERT INTO outcomes(run_id,position,value,delivery) VALUES (?,?,?,?) ON CONFLICT DO NOTHING
            """, [(run_id, row["position"], json.dumps(row), "pending" if row.get("variant") else "skipped") for row in outcomes])

    def rows(self, run_id: str) -> list[dict]:
        with self.lock:
            rows = self.db.execute("SELECT value,delivery,attempts FROM outcomes WHERE run_id=? ORDER BY position", [run_id]).fetchall()
        return [{**json.loads(value), "delivery": delivery, "attempts": attempts} for value, delivery, attempts in rows]

    def claim(self, run_id: str, limit: int) -> list[dict]:
        with self.lock:
            rows = self.db.execute("""
                UPDATE outcomes SET delivery='sending', attempts=attempts+1
                WHERE run_id=? AND position IN (
                    SELECT position FROM outcomes WHERE run_id=? AND delivery='pending' AND attempts<3 ORDER BY position LIMIT ?
                ) RETURNING value,attempts
            """, [run_id, run_id, limit]).fetchall()
        return [{**json.loads(value), "attempts": attempts} for value, attempts in rows]

    def receipt(self, run_id: str, rows: list[dict], result: str) -> None:
        with self.lock:
            self.db.executemany("UPDATE outcomes SET delivery=? WHERE run_id=? AND position=? AND delivery='sending'", [
                ("pending" if result == "rate_limited" and row["attempts"] < 3 else
                 "rejected" if result == "rate_limited" else result, run_id, row["position"])
                for row in rows
            ])

    def activity(self, identity: str, engine: str, elapsed: float, count: int) -> None:
        with self.lock:
            self.db.execute("INSERT INTO activity(id,engine,elapsed,hit_count) VALUES (?,?,?,?)", [identity, engine, elapsed, count])

    def activity_summary(self) -> dict:
        with self.lock:
            count, latency = self.db.execute("SELECT count(*), avg(elapsed) FROM activity").fetchone()
        return {"searches": count, "mean_latency_ms": latency}
