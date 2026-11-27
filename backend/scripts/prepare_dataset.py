"""Materialize catalog data, candidate membership, and separate evaluator judgments."""

import argparse
import hashlib
import json
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

from backend.scripts.download_dataset import ROOT, verify, FILES


def prepare(raw: Path, output: Path) -> dict:
    products = raw / "shopping_queries_dataset_products.parquet"
    examples = raw / "shopping_queries_dataset_examples.parquet"
    for source in (products, examples):
        verify(source, *FILES[source.name])
    output.mkdir(parents=True, exist_ok=True)
    manifest = {
        "source": "Amazon Shopping Queries Dataset (ESCI)",
        "license": "Apache-2.0",
        "locale": "us",
        "ranking_subset": "small_version",
        "version": hashlib.sha256("".join(value[1] for value in FILES.values()).encode()).hexdigest(),
        "raw_counts": {source.name: pq.ParquetFile(source).metadata.num_rows for source in (examples, products)},
    }
    target = output / "catalog.duckdb"
    building = output / "catalog.building.duckdb"
    if target.exists() and (output / "dataset.json").exists():
        previous = json.loads((output / "dataset.json").read_text(encoding="utf-8"))
        if previous["version"] == manifest["version"]:
            return previous
    with duckdb.connect(str(building)) as db:
        db.execute("SET threads = 4")
        db.execute("SET memory_limit = '2GB'")
        db.execute("""
            CREATE OR REPLACE TABLE products AS
            SELECT product_id, product_title AS title, coalesce(product_brand, '') AS brand,
                   left(coalesce(product_description, ''), 5000) AS description,
                   left(coalesce(product_bullet_point, ''), 3500) AS bullets,
                   coalesce(product_color, '') AS color, 'ESCI US' AS source
            FROM read_parquet(?) WHERE product_locale = 'us' AND nullif(trim(product_title), '') IS NOT NULL;
        """, [str(products)])
        db.execute("CREATE INDEX IF NOT EXISTS product_key ON products(product_id)")
        db.execute("""
            CREATE OR REPLACE TABLE postings AS
            SELECT token AS term, product_id FROM products,
                UNNEST(list_distinct(regexp_extract_all(lower(strip_accents(title || ' ' || brand)), '[a-z0-9]+'))) AS t(token)
            WHERE length(token) > 1 ORDER BY token, product_id
        """)
        db.execute("CREATE OR REPLACE TABLE lexicon AS SELECT term, count(*) doc_count FROM postings GROUP BY term")
        db.execute("""
            CREATE OR REPLACE TEMP TABLE annotations AS
            SELECT e.query_id, e.query, e.split, e.product_id, e.esci_label,
                regexp_replace(lower(strip_accents(nfc_normalize(e.query))), '[^[:alnum:]]', '', 'g') AS canonical
            FROM read_parquet(?) e JOIN products p USING (product_id)
            WHERE e.product_locale = 'us' AND e.small_version = 1
              AND e.split IN ('train', 'test') AND e.esci_label IN ('E','S','C','I')
        """, [str(examples)])
        db.execute("""
            CREATE OR REPLACE TABLE queries AS
            WITH choices AS (
                SELECT query_id, any_value(query) AS query, split, canonical,
                       bool_or(esci_label = 'E') AS eligible_exact
                FROM annotations WHERE canonical <> ''
                GROUP BY query_id, split, canonical
            )
            SELECT query_id, query, split, canonical, eligible_exact FROM choices
            QUALIFY row_number() OVER (PARTITION BY canonical ORDER BY split = 'train' DESC, query_id) = 1
        """)
        db.execute("""
            CREATE OR REPLACE TABLE candidates AS
            SELECT DISTINCT a.query_id, a.product_id FROM annotations a
            JOIN queries q ON q.query_id = a.query_id AND q.split = a.split
        """)
        db.execute("""
            CREATE OR REPLACE TABLE judgments AS
            SELECT a.query_id, a.product_id, min(a.esci_label) AS label FROM annotations a
            JOIN queries q ON q.query_id = a.query_id AND q.split = a.split
            GROUP BY a.query_id, a.product_id
            HAVING count(DISTINCT a.esci_label) = 1
        """)
        db.execute("""
            UPDATE queries q SET eligible_exact = EXISTS(
                SELECT 1 FROM judgments j WHERE j.query_id = q.query_id AND j.label = 'E'
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS candidate_query ON candidates(query_id)")
        db.execute("CREATE INDEX IF NOT EXISTS judgment_query ON judgments(query_id)")
        db.execute("CREATE INDEX IF NOT EXISTS query_lookup ON queries(query_id)")
        manifest["catalog_products"] = db.execute("SELECT count(*) FROM products").fetchone()[0]
        manifest["judgments"] = db.execute("SELECT count(*) FROM judgments").fetchone()[0]
        manifest["split_counts"] = {
            split: {"queries": count, "eligible_exact": eligible}
            for split, count, eligible in db.execute(
                "SELECT split, count(*), count(*) FILTER (WHERE eligible_exact) FROM queries GROUP BY split"
            ).fetchall()
        }
        manifest["official_us_small_split_counts"] = dict(db.execute(
            "SELECT split, count(DISTINCT query_id) FROM read_parquet(?) WHERE product_locale='us' AND small_version = 1 GROUP BY split",
            [str(examples)],
        ).fetchall())
        db.execute("CHECKPOINT")
    building.replace(target)
    (output / "dataset.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--output", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    print(json.dumps(prepare(args.raw, args.output), indent=2))
