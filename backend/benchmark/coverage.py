"""Evaluate both frozen INTENT rankers on the complete published ESCI release."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
from itertools import groupby
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

import duckdb

from backend.benchmark.engine import rank_config, utc
from backend.catalog import DATA
from backend.evaluation import evaluate
from backend.scripts.download_dataset import FILES, verify
from backend.search import Product, ProductRanker, Variant

SHARDS = 64
VARIANTS: tuple[Variant, ...] = ("lexical_v1", "hybrid_v2")
METRICS = ("exact_top1", "exact_top3", "ndcg", "reciprocal_rank", "irrelevant_top1")
FIELDS = ("locale", "split", "query_id", "candidates", "has_exact",
          *(f"{variant}_{metric}" for variant in VARIANTS for metric in METRICS))


def prepare_inputs(work: Path) -> dict:
    examples = DATA / "raw" / "shopping_queries_dataset_examples.parquet"
    products = DATA / "raw" / "shopping_queries_dataset_products.parquet"
    for source in (examples, products):
        verify(source, *FILES[source.name])

    with duckdb.connect(config={"threads": "6", "memory_limit": "3GB",
                                "temp_directory": str(work / "spill"), "preserve_insertion_order": "false"}) as database:
        database.execute("SET enable_progress_bar = false")
        database.execute("""
            CREATE TEMP TABLE annotations AS
            SELECT product_locale AS locale, split, query_id, query, product_id, esci_label AS label
            FROM read_parquet(?) WHERE large_version = 1
        """, [str(examples)])
        database.execute("""
            CREATE TEMP TABLE cases AS
            SELECT locale, split, query_id, min(query) AS query, count(distinct query) AS text_count,
                   hash(locale, split, query_id) % ? AS shard
            FROM annotations GROUP BY locale, split, query_id
        """, [SHARDS])
        invalid = database.execute("""
            SELECT count(*) FROM cases
            WHERE split NOT IN ('train','test') OR text_count <> 1 OR trim(query) = ''
        """).fetchone()[0]
        judged, distinct = database.execute("""
            SELECT count(*), count(DISTINCT (locale, split, query_id, product_id))
            FROM annotations WHERE label IN ('E','S','C','I')
        """).fetchone()
        annotation_count = database.execute("SELECT count(*) FROM annotations").fetchone()[0]
        if invalid or judged != annotation_count or judged != distinct:
            raise ValueError("The published query cases or relevance judgments did not validate.")
        case_count, ids, shards = database.execute("""
            SELECT count(*), count(DISTINCT query_id), count(DISTINCT shard) FROM cases
        """).fetchone()
        cross_split = database.execute("""
            SELECT count(*) FROM (SELECT query_id FROM cases GROUP BY query_id HAVING count(DISTINCT split) > 1)
        """).fetchone()[0]
        database.execute("""
            COPY (
                SELECT q.shard, a.locale, a.split, a.query_id, a.product_id, a.label
                FROM annotations a JOIN cases q USING (locale, split, query_id)
            ) TO ? (FORMAT PARQUET, PARTITION_BY (shard), COMPRESSION ZSTD)
        """, [str(work / "judgments")])
        database.execute("""
            COPY (
                SELECT q.shard, a.locale, a.split, a.query_id, q.query, a.product_id,
                       p.product_title AS title, coalesce(p.product_brand, '') AS brand,
                       left(coalesce(p.product_description, ''), 5000) AS description,
                       left(coalesce(p.product_bullet_point, ''), 3500) AS bullets
                FROM read_parquet($products) p
                JOIN annotations a ON p.product_locale = a.locale AND p.product_id = a.product_id
                JOIN cases q ON q.locale = a.locale AND q.split = a.split AND q.query_id = a.query_id
            ) TO $destination (FORMAT PARQUET, PARTITION_BY (shard), COMPRESSION ZSTD)
        """, {"products": str(products), "destination": str(work / "candidates")})
    if shards != SHARDS or ids + cross_split != case_count:
        raise ValueError("The complete dataset did not produce the expected case and shard coverage.")
    return {"unique_query_ids": ids, "query_cases": case_count,
            "published_judgments": judged, "ids_in_both_published_splits": cross_split}


def evaluate_shard(work: Path, shard: int, configuration: dict) -> tuple[int, int]:
    rankers = {name: ProductRanker(configuration[name]["fusion"], configuration[name]["title_weight"]) for name in VARIANTS}
    keys = ("locale", "split", "query_id")
    labels: dict[tuple, dict[str, str]] = defaultdict(dict)
    with duckdb.connect(config={"threads": "1", "memory_limit": "400MB"}) as database:
        database.execute("SET enable_progress_bar = false")
        source = str(work / "judgments" / f"shard={shard}" / "*.parquet")
        entries = database.execute("""
            SELECT locale, split, query_id, product_id, label FROM read_parquet(?)
        """, [source]).fetchall()
        for locale, split, number, product_id, label in entries:
            labels[(locale, split, number)][product_id] = label
        source = str(work / "candidates" / f"shard={shard}" / "*.parquet")
        cursor = database.execute("""
            SELECT locale, split, query_id, query, product_id, title, brand, description, bullets
            FROM read_parquet(?) ORDER BY locale, split, query_id, product_id
        """, [source])
        rows = (row for page in iter(lambda: cursor.fetchmany(512), []) for row in page)
        cases = judgments = 0
        with (work / f"outcomes-{shard:02}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, FIELDS)
            writer.writeheader()
            for key, group in groupby(rows, key=lambda row: row[:3]):
                candidates = list(group)
                query = candidates[0][3]
                products = [Product(*item[4:], source="ESCI") for item in candidates]
                ranked = {name: [hit.product.product_id for hit in rankers[name].rank(query, products, name)] for name in VARIANTS}
                expected = labels.pop(key)
                if len(products) != len(expected) or any(set(order) != expected.keys() for order in ranked.values()):
                    raise ValueError(f"Candidate metadata or judgments are incomplete for {key}.")
                row = dict(zip(keys, key, strict=True), candidates=len(products), has_exact="E" in expected.values())
                for name, order in ranked.items():
                    row.update({f"{name}_{metric}": score for metric, score in evaluate(order, expected).items()})
                writer.writerow(row)
                cases += 1
                judgments += len(expected)
        if labels:
            raise ValueError(f"Shard {shard} has cases without product metadata.")
    return cases, judgments


def summarize(path: Path, plan: dict) -> list[dict]:
    with duckdb.connect() as database:
        source = database.read_csv(str(path))
        source.create_view("outcomes")
        counts = database.execute("""
            SELECT count(*), count(DISTINCT (locale, split, query_id)), count(DISTINCT query_id), sum(candidates)
            FROM outcomes
        """).fetchone()
        if counts != (plan["query_cases"], plan["query_cases"], plan["unique_query_ids"], plan["published_judgments"]):
            raise ValueError("The exported cases did not reconcile against the complete source release.")
        means = ", ".join(
            f"avg({variant}_{metric}) AS {variant}_{metric}"
            for variant in VARIANTS for metric in METRICS
        )
        eligible = ", ".join(
            f"avg({variant}_exact_top3) FILTER (WHERE has_exact) AS {variant}_exact_top3_eligible"
            for variant in VARIANTS
        )
        results = database.execute(f"""
            SELECT coalesce(locale, 'all') AS locale, coalesce(split, 'all') AS split, count(*) AS query_cases,
                   count(*) FILTER (WHERE has_exact) AS exact_eligible_cases, sum(candidates) AS judgments,
                   count(*) FILTER (WHERE hybrid_v2_exact_top3 > lexical_v1_exact_top3) AS top3_gained,
                   count(*) FILTER (WHERE hybrid_v2_exact_top3 < lexical_v1_exact_top3) AS top3_lost,
                   {means}, {eligible}
            FROM outcomes
            GROUP BY GROUPING SETS ((locale, split), (locale), (split), ())
            ORDER BY locale, split
        """)
        columns = [field[0] for field in results.description]
        return [dict(zip(columns, row, strict=True)) for row in results.fetchall()]


def run(workers: int) -> None:
    metadata = json.loads((DATA / "dataset.json").read_text(encoding="utf-8"))
    frozen = rank_config(DATA, metadata["version"])
    exports = DATA / "exports"
    exports.mkdir(exist_ok=True)
    started_at = utc()
    with TemporaryDirectory(prefix="esci-coverage-", dir=DATA) as temp:
        work = Path(temp)
        plan = prepare_inputs(work)
        print(f"Verified {plan['unique_query_ids']:,} query IDs and {plan['published_judgments']:,} judgments. "
              f"Ranking {plan['query_cases']:,} published split cases with both variants.", flush=True)
        cases = judgments = 0
        with ProcessPoolExecutor(max_workers=workers) as pool:
            tasks = [pool.submit(evaluate_shard, work, shard, frozen["selected"]) for shard in range(SHARDS)]
            for task in as_completed(tasks):
                count, judged = task.result()
                cases += count
                judgments += judged
                print(f"Ranked {cases:,}/{plan['query_cases']:,} cases.", flush=True)
        if (cases, judgments) != (plan["query_cases"], plan["published_judgments"]):
            raise ValueError("Completed shard coverage did not reconcile against the source plan.")

        combined = work / "full-esci-queries.csv"
        with combined.open("wb") as target:
            for shard in range(SHARDS):
                with (work / f"outcomes-{shard:02}.csv").open("rb") as source:
                    if shard:
                        source.readline()
                    shutil.copyfileobj(source, target)
        groups = summarize(combined, plan)
        result = {
            "status": "complete", "mode": "offline_paired", "dataset": metadata["source"],
            "dataset_version": metadata["version"], "scope": "official large release, all locales and published splits",
            "algorithm_version": frozen["algorithm_version"], "manifest_hash": frozen["manifest_hash"],
            "started_at": started_at, "completed_at": utc(), "ranker_executions": cases * len(VARIANTS),
            **plan, "groups": groups,
        }
        summary = work / "full-esci-summary.json"
        summary.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        os.replace(combined, exports / combined.name)
        os.replace(summary, exports / summary.name)
    print(f"Completed and reconciled {cases:,} cases and {result['ranker_executions']:,} ranking executions.", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=min(12, max(1, (os.cpu_count() or 2) - 2)))
    args = parser.parse_args()
    if not 1 <= args.workers <= SHARDS:
        parser.error(f"--workers must be between 1 and {SHARDS}")
    run(args.workers)


if __name__ == "__main__":
    main()
