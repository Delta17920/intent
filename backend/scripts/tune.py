"""Select configurations using only official training queries, then freeze them."""

import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean

from backend.catalog import Catalog, DATA
from backend.evaluation import evaluate
from backend.search import ALGORITHM_VERSION, FUSIONS, ProductRanker


def tune(root: Path, sessions: int) -> dict:
    catalog = Catalog(root)
    sample = catalog.sample("train", sessions, 731, exact_only=True)
    settings = [("lexical_v1", "balanced", weight) for weight in (2.3, 2.6, 3.)]
    settings += [("hybrid_v2", name, weight) for name in FUSIONS for weight in (2.3, 2.6, 3.)]
    benchmarks = {setting: [] for setting in settings}
    for query_id, query, _ in sample:
        candidates = catalog.candidates(query_id)
        ranks = {setting: [hit.product.product_id for hit in ProductRanker(setting[1], setting[2]).rank(query, candidates, setting[0])]
                 for setting in settings}
        independent = catalog.judgments(query_id)
        for setting, ranked in ranks.items():
            benchmarks[setting].append(evaluate(ranked, independent))
    scores = [{"variant": variant, "fusion": fusion, "title_weight": title, "top3": mean(outcome["exact_top3"] for outcome in results),
               "ndcg": mean(outcome["ndcg"] for outcome in results)} for (variant, fusion, title), results in benchmarks.items()]
    best = {variant: max((item for item in scores if item["variant"] == variant), key=lambda item: (item["top3"], item["ndcg"]))
            for variant in ("lexical_v1", "hybrid_v2")}
    output = {
        "algorithm_version": ALGORITHM_VERSION, "dataset_version": catalog.metadata["version"],
        "tuning_sessions": len(sample), "split": "train", "tuning_seed": 731, "selected": best, "candidates": scores,
        "experiment": {"seed": 42, "split": "test", "primary": "intent_exact_match_top3", "minimum_per_arm": 50,
                       "irrelevant_increase_limit": .02, "latency_p95_ratio_limit": 2.5, "latency_p95_absolute_ms": 40,
                       "cohort_method": "exploratory unadjusted Newcombe intervals", "enrollment": 100, "treatment_percent": 50},
    }
    output["manifest_hash"] = hashlib.sha256(json.dumps(output, sort_keys=True).encode()).hexdigest()
    (root / "frozen.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sessions", type=int, default=400)
    args = parser.parse_args()
    print(json.dumps(tune(DATA, args.sessions), indent=2))
