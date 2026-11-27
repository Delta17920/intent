"""Independent ESCI evaluation and exploratory cohort analysis."""

from collections import defaultdict
import math

import polars as pl

GAINS = {"E": 1.0, "S": .1, "C": .01, "I": 0.0}


def evaluate(ranked: list[str], labels: dict[str, str]) -> dict:
    returned = [labels.get(product) for product in ranked]
    discounted = lambda gains: sum(gain / math.log2(index + 2) for index, gain in enumerate(gains[:10]))
    ideal = discounted(sorted((GAINS[label] for label in labels.values()), reverse=True))
    reciprocal = next((1 / index for index, label in enumerate(returned, 1) if label == "E"), 0.0)
    return {
        "exact_top1": int(returned[:1] == ["E"]),
        "exact_top3": int("E" in returned[:3]),
        "ndcg": discounted([GAINS.get(label, 0) for label in returned]) / ideal if ideal else 0.0,
        "reciprocal_rank": reciprocal,
        "irrelevant_top1": int(returned[:1] == ["I"]),
    }


def wilson(successes: int, total: int) -> tuple[float, float]:
    z = 1.95996398454
    p = successes / total
    spread = z * math.sqrt(p * (1 - p) / total + z**2 / (4 * total**2))
    base = p + z**2 / (2 * total)
    scale = 1 + z**2 / total
    return (max(0., (base - spread) / scale), min(1., (base + spread) / scale))


def uncertainty(a: int, n: int, b: int, m: int) -> tuple[float, float]:
    control, treatment = a / n, b / m
    a_lo, a_hi = wilson(a, n)
    b_lo, b_hi = wilson(b, m)
    difference = treatment - control
    return (difference - math.hypot(treatment - b_lo, a_hi - control),
            difference + math.hypot(b_hi - treatment, control - a_lo))


def _arm(rows: list[dict]) -> dict:
    if not rows:
        return {"sessions": 0, "completed": 0, "exact_top3": None}
    fields = {"status": pl.String, "exact_top3": pl.Int64, "ndcg": pl.Float64,
              "reciprocal_rank": pl.Float64, "irrelevant_top1": pl.Int64, "latency_ms": pl.Float64}
    df = pl.DataFrame([{field: row.get(field) for field in fields} for row in rows], schema=fields)
    valid = df.filter(pl.col("status") == "complete")
    completed = valid.height
    data = {
        "sessions": df.height, "completed": completed, "failed": df.height - completed,
        "exact_top3": sum(row.get("exact_top3", 0) or 0 for row in rows) / df.height,
        "exact_count": sum(row.get("exact_top3", 0) or 0 for row in rows),
    }
    for metric in ("ndcg", "reciprocal_rank", "irrelevant_top1", "latency_ms"):
        data[metric] = valid[metric].mean()
    data["p95_latency_ms"] = valid["latency_ms"].drop_nulls().quantile(.95, interpolation="linear") if completed else None
    return data


def analyze(rows: list[dict]) -> dict:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[row["cohort"]].append(row)

    def compare(name: str, group: list[dict]) -> dict:
        a = _arm([row for row in group if row["variant"] == "lexical_v1"])
        b = _arm([row for row in group if row["variant"] == "hybrid_v2"])
        result = {"cohort": name, "control": a, "treatment": b, "difference": None, "relative": None, "interval": None, "status": "Low sample"}
        if a["sessions"] and b["sessions"]:
            gap = b["exact_top3"] - a["exact_top3"]
            ci = uncertainty(a["exact_count"], a["sessions"], b["exact_count"], b["sessions"])
            status = "Low sample" if min(a["sessions"], b["sessions"]) < 50 else (
                "Potential regression" if ci[1] < 0 else "Improvement" if ci[0] > 0 else "Uncertain"
            )
            result.update(difference=gap, relative=gap / a["exact_top3"] if a["exact_top3"] else None, interval=ci, status=status)
        return result

    overall = compare("Overall", rows)
    return {"overall": overall, "cohorts": [compare(key, value) for key, value in sorted(grouped.items())]}
