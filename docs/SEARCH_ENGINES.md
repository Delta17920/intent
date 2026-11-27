# Search engines

Lexical V1 uses field-weighted BM25 with phrase and brand agreement. Hybrid V2 combines normalized lexical relevance with bounded character trigrams and token-set similarity. Its additional terms use interpretable brand, model, specification, phrase and accessory agreement.

Both engines use identical product metadata and candidate lists during replay. Tie-breaking by product ID makes results deterministic. Ground-truth labels live in the evaluator and never enter ranking features.

The training-only grid used 400 queries with seed 731. Both selected title weight 2.6. Hybrid selected balanced fusion. Training exact top-three was 84.25% for each arm. Training nDCG@10 was 0.6862 for Lexical and 0.6996 for Hybrid. These paired tuning observations are distinct from the native hold-out.

The storefront's independent retrieval indexes product title and brand tokens, with bounded approximate lookup for rare or unseen query tokens. It applies the active ranker afterward. The ranked benchmark measures judged candidate lists already provided by ESCI.
