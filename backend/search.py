"""Label-free ranking engines shared by the catalog, inspector and replay."""

from collections import Counter
from dataclasses import dataclass, asdict
from functools import lru_cache
import math
import re
from typing import Literal, Protocol, Sequence
import unicodedata

from rapidfuzz import fuzz

Variant = Literal["lexical_v1", "hybrid_v2"]
ALGORITHM_VERSION = "intent-rank-1"
ACCESSORY = frozenset("case cover adapter cable charger sleeve mount holder protector replacement refill strap battery filter cartridge".split())
FIELD_WEIGHTS = (("title", 2.6), ("brand", 1.6), ("description", .38), ("bullets", .65))
FUSIONS = {
    "balanced": (.66, .15, .09, .10),
    "precision": (.76, .12, .05, .07),
    "recall": (.56, .20, .12, .12),
}


@lru_cache(maxsize=32768)
def tokens(text: str) -> tuple[str, ...]:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    return tuple(re.findall(r"[^\W_]+", "".join(char for char in normalized if not unicodedata.combining(char))))


@dataclass(frozen=True, slots=True)
class Product:
    product_id: str
    title: str
    brand: str = ""
    description: str = ""
    bullets: str = ""
    color: str = ""
    source: str = "ESCI US"

    def json(self) -> dict:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Hit:
    product: Product
    score: float
    signals: dict

    def json(self) -> dict:
        return {**self.product.json(), "score": round(self.score, 4), "signals": self.signals}


class Ranker(Protocol):
    def rank(self, query: str, products: Sequence[Product], variant: Variant) -> list[Hit]: ...


def models(words: Sequence[str]) -> set[str]:
    return {word for word in words if len(word) >= 3 and any(c.isalpha() for c in word) and any(c.isdigit() for c in word)
            and not re.fullmatch(r"\d+(?:gb|tb|mm|cm|kg|hz|mhz|inch|in|oz|ft|ml|v|w|l)", word)}


def specs(words: Sequence[str]) -> set[str]:
    return {word for word in words if re.fullmatch(r"\d+(?:gb|tb|mm|cm|kg|hz|mhz|inch|in|oz|ft|ml|v|w|l)?", word)}


def cohort(query: str, known_brands: frozenset[str] = frozenset(), vocabulary: frozenset[str] = frozenset()) -> str:
    words = tokens(query)
    if models(words):
        return "Model number"
    if specs(words):
        return "Numeric specification"
    if set(words) & ACCESSORY:
        return "Accessory"
    if '"' in query:
        return "Exact phrase"
    if set(words) & known_brands:
        return "Brand-specific"
    if vocabulary and any(len(word) >= 5 and word not in vocabulary for word in words):
        return "Potential misspelling"
    return "Short generic" if len(words) <= 2 else "Long-tail descriptive" if len(words) >= 5 else "Standard product"


@lru_cache(maxsize=16384)
def trigram(text: str) -> frozenset[str]:
    text = f"  {text}  "
    return frozenset(text[index:index + 3] for index in range(len(text) - 2))


class ProductRanker:
    def __init__(self, fusion: str = "balanced", title_weight: float = 2.6):
        self.fusion = FUSIONS[fusion]
        self.fields = (("title", title_weight), *FIELD_WEIGHTS[1:])

    def rank(self, query: str, products: Sequence[Product], variant: Variant) -> list[Hit]:
        if not products:
            return []
        words = tokens(query)
        distinct = set(words)
        phrase = " ".join(words)
        query_grams = trigram(phrase)
        fields = [[tokens(getattr(product, attr)) for attr, _ in self.fields] for product in products]
        averages = [sum(len(row[index]) for row in fields) / len(fields) or 1 for index in range(len(self.fields))]
        frequencies = Counter(word for row in fields for word in distinct & set().union(*row))
        inverse = {word: math.log1p((len(fields) - frequencies[word] + .5) / (frequencies[word] + .5)) for word in distinct}
        q_models, q_specs = models(words), specs(words)
        q_accessory = bool(distinct & ACCESSORY)
        ranked = []
        for product, row in zip(products, fields, strict=True):
            title = " ".join(row[0])
            brand = set(row[1])
            title_words = set(row[0])
            phrase_match = bool(phrase) and f" {phrase} " in f" {title} "
            brand_agreement = bool(distinct & brand)
            lexical = 0.0
            for index, (_, weight) in enumerate(self.fields):
                field = row[index]
                counts = Counter(field)
                norm = 1.25 * (.3 + .7 * len(field) / averages[index])
                lexical += weight * sum(inverse[word] * counts[word] * 2.25 / (counts[word] + norm)
                                        for word in distinct if counts[word])
            lexical += 2.2 * phrase_match + .45 * brand_agreement
            char_similarity = fuzzy = semantic = 0.0
            model_agreement = bool(q_models & models(row[0]))
            spec_agreement = bool(q_specs & specs(row[0]))
            accessory = bool(title_words & ACCESSORY)
            if variant == "hybrid_v2":
                title_grams = trigram(title[:240])
                char_similarity = len(query_grams & title_grams) / max(1, len(query_grams | title_grams))
                fuzzy = fuzz.token_set_ratio(phrase, title[:240]) / 100
                semantic = .35 * brand_agreement + .52 * model_agreement + .18 * spec_agreement + .16 * phrase_match
                semantic -= .42 * bool(q_models and models(row[0]) and not model_agreement)
                semantic -= .32 * (accessory and not q_accessory)
                semantic += .20 * (q_accessory and accessory)
                a, b, c, d = self.fusion
                score = a * (lexical / (lexical + 8)) + b * fuzzy + c * char_similarity + d * semantic
            else:
                score = lexical
            signals = {"bm25": round(lexical, 3), "fuzzy": round(fuzzy, 3), "trigram": round(char_similarity, 3),
                       "specification": spec_agreement, "model": model_agreement, "brand": brand_agreement,
                       "phrase": phrase_match, "accessory": accessory, "policy_signal": round(semantic, 3),
                       "matched_terms": sorted(distinct & title_words)}
            ranked.append(Hit(product, score, signals))
        return sorted(ranked, key=lambda hit: (-hit.score, hit.product.product_id))
