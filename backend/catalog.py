"""Candidate selection keeps product metadata and evaluation judgments separate."""

import json
from pathlib import Path
from threading import RLock

import duckdb

from backend.search import Product, tokens
from backend.scripts.download_dataset import ROOT

PRODUCT_FIELDS = "product_id, title, brand, description, bullets, color, source"
DATA = ROOT / "data"


class Catalog:
    def __init__(self, root: Path = DATA):
        self.root = root
        self.db = duckdb.connect(str(root / "catalog.duckdb"), read_only=True)
        self.db.execute("SET threads=4")
        self.metadata = json.loads((root / "dataset.json").read_text(encoding="utf-8"))
        with self.db.cursor() as cur:
            self.brands = frozenset(row[0] for row in cur.execute("""
                SELECT DISTINCT lower(strip_accents(brand)) FROM products
                WHERE length(trim(brand)) >= 3 AND regexp_full_match(brand, '[[:alnum:]]+')
            """).fetchall())
            self.vocabulary = frozenset(row[0] for row in cur.execute("""
                SELECT term FROM lexicon WHERE doc_count >= 4 AND length(term) >= 5
            """).fetchall())
        self.import_lock = RLock()
        self.local = duckdb.connect(str(root / "merchant.duckdb"))
        self.local.execute("""
            CREATE TABLE IF NOT EXISTS imported (merchant VARCHAR, product_id VARCHAR, title VARCHAR, brand VARCHAR,
                description VARCHAR, bullets VARCHAR, color VARCHAR, source VARCHAR, PRIMARY KEY(merchant, product_id));
            CREATE TABLE IF NOT EXISTS imports (id VARCHAR PRIMARY KEY, merchant VARCHAR, record_count INTEGER, created_at TIMESTAMP);
        """)

    def product(self, key: str, merchant: str = "demo") -> Product | None:
        with self.db.cursor() as cur:
            row = cur.execute(f"SELECT {PRODUCT_FIELDS} FROM products WHERE product_id = ?", [key]).fetchone()
        if row is None:
            with self.import_lock:
                row = self.local.execute(f"SELECT {PRODUCT_FIELDS} FROM imported WHERE merchant=? AND product_id=?", [merchant, key]).fetchone()
        return Product(*row) if row else None

    def browse(self, offset: int, limit: int, merchant: str) -> list[Product]:
        with self.db.cursor() as cur:
            rows = cur.execute(f"SELECT {PRODUCT_FIELDS} FROM products ORDER BY product_id LIMIT ? OFFSET ?", [limit, offset]).fetchall()
        if offset == 0:
            with self.import_lock:
                imported = self.local.execute(f"SELECT {PRODUCT_FIELDS} FROM imported WHERE merchant=? ORDER BY product_id LIMIT ?", [merchant, limit]).fetchall()
            rows = (imported + rows)[:limit]
        return [Product(*row) for row in rows]

    def search(self, query: str, brand: str = "", merchant: str = "demo") -> list[Product]:
        words = list(dict.fromkeys(word for word in tokens(query) if len(word) >= 2))[:10]
        if not words:
            return self.browse(0, 120, merchant)
        with self.db.cursor() as cur:
            rows = cur.execute(f"""
                WITH input AS (SELECT u.word FROM unnest(?::VARCHAR[]) u(word)), terms AS (
                    SELECT l.term, 1.0 AS weight FROM lexicon l JOIN input i ON l.term=i.word
                    UNION ALL
                    SELECT term, 0.35 AS weight FROM (
                        SELECT l.term, row_number() OVER (PARTITION BY i.word ORDER BY jaro_winkler_similarity(l.term,i.word) DESC,l.doc_count DESC,l.term) rn
                        FROM input i JOIN lexicon l ON length(i.word)>=4 AND l.doc_count>=3 AND
                            abs(length(l.term)-length(i.word))<=2 AND left(i.word,1)=left(l.term,1) AND
                            jaro_winkler_similarity(l.term,i.word)>=.87
                        WHERE NOT EXISTS (SELECT 1 FROM lexicon exact WHERE exact.term=i.word AND exact.doc_count>=4)
                    ) WHERE rn<=4
                ), shortlist AS (
                    SELECT post.product_id, sum(t.weight / ln(10+l.doc_count)) AS retrieval
                    FROM terms t JOIN postings post ON t.term=post.term JOIN lexicon l ON l.term=t.term
                    GROUP BY post.product_id ORDER BY retrieval DESC,post.product_id LIMIT 360
                )
                SELECT {', '.join('p.' + f.strip() for f in PRODUCT_FIELDS.split(','))}
                FROM shortlist s JOIN products p USING(product_id)
                WHERE ? = '' OR contains(lower(p.brand),lower(?))
                ORDER BY s.retrieval DESC,p.product_id LIMIT 160
            """, [words, brand, brand]).fetchall()
        with self.import_lock:
            merchants = self.local.execute(f"""
                SELECT {PRODUCT_FIELDS} FROM imported
                WHERE merchant=? AND (?='' OR contains(lower(brand),lower(?)))
                AND list_has_any(string_split(lower(title || ' ' || brand),' '), ?)
                ORDER BY product_id LIMIT 40
            """, [merchant, brand, brand, words]).fetchall()
        return [Product(*row) for row in merchants + rows]

    def suggestions(self, prefix: str) -> list[str]:
        with self.db.cursor() as cur:
            return [row[0] for row in cur.execute("""
                SELECT query FROM queries WHERE split='train' AND starts_with(lower(query), lower(?))
                ORDER BY length(query), query LIMIT 7
            """, [prefix]).fetchall()]

    def sample(self, split: str, count: int, seed: int, exact_only: bool = True) -> list[tuple[int, str, str]]:
        with self.db.cursor() as cur:
            return cur.execute("""
                SELECT query_id, query, canonical FROM queries WHERE split = ? AND (eligible_exact OR NOT ?)
                ORDER BY sha256(? || '/' || canonical), query_id LIMIT ?
            """, [split, exact_only, str(seed), count]).fetchall()

    def training_examples(self, prefix: str = "") -> list[tuple]:
        with self.db.cursor() as cur:
            return cur.execute("""
                SELECT query_id, query FROM queries WHERE split='train' AND contains(lower(query),lower(?))
                ORDER BY sha256('examples/' || canonical) LIMIT 8
            """, [prefix]).fetchall()

    def query(self, query_id: int, training_only: bool = True) -> tuple | None:
        with self.db.cursor() as cur:
            return cur.execute("SELECT query_id, query, split FROM queries WHERE query_id=? AND (split='train' OR NOT ?)",
                               [query_id, training_only]).fetchone()

    def candidates(self, query_id: int) -> list[Product]:
        with self.db.cursor() as cur:
            return [Product(*row) for row in cur.execute(
                f"SELECT {PRODUCT_FIELDS} FROM candidates JOIN products USING(product_id) WHERE query_id=? ORDER BY product_id",
                [query_id],
            ).fetchall()]

    def judgments(self, query_id: int) -> dict[str, str]:
        with self.db.cursor() as cur:
            return dict(cur.execute("SELECT product_id,label FROM judgments WHERE query_id=?", [query_id]).fetchall())

    def import_products(self, merchant: str, items: list[Product], import_id: str) -> None:
        with self.import_lock:
            self.local.execute("BEGIN")
            try:
                self.local.executemany("INSERT OR REPLACE INTO imported VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                       [(merchant, p.product_id, p.title, p.brand, p.description, p.bullets, p.color, p.source) for p in items])
                self.local.execute("INSERT INTO imports VALUES (?, ?, ?, current_timestamp)", [import_id, merchant, len(items)])
            except Exception:
                self.local.execute("ROLLBACK")
                raise
            self.local.execute("COMMIT")

    def imports(self, merchant: str) -> list[dict]:
        with self.import_lock:
            return [{"id": i, "records": n, "created_at": str(t)} for i, n, t in self.local.execute(
                "SELECT id,record_count,created_at FROM imports WHERE merchant=? ORDER BY created_at DESC", [merchant]
            ).fetchall()]
