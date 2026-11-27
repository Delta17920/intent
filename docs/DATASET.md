# Amazon Shopping Queries ESCI

The source data comes from Amazon Science and is published under Apache 2.0. The official repository supplies Git LFS object SHA-256 hashes for the two binary files. The downloader verifies those hashes and the Parquet markers. The CSV and license accompany the local files. [Official ESCI repository](https://github.com/amazon-science/esci-data) · [Research paper](https://arxiv.org/abs/2206.06588)

| Scope | Records |
|---|---:|
| Example Parquet | 2,621,288 |
| Product Parquet | 1,814,924 |
| Official large-release query IDs across the US, Spain and Japan | 130,652 |
| Official large-release train cases | 99,684 |
| Official large-release test cases | 30,969 |
| US catalog products | 1,215,854 |
| Indexed US small-version judgments | 600,001 |
| Official US small training queries | 20,888 |
| Official US small held-out queries | 8,956 |
| After normalization, training | 20,862 |
| After normalization, held-out | 8,933 |
| Held-out queries with an Exact candidate | 8,932 |

The native benchmark uses the publisher's US locale as its English subset. Canonical text removes duplicate query records within and across partitions. Training takes precedence for a shared canonical form. Semantically equivalent paraphrases can remain. Exact, Substitute, Complement and Irrelevant labels are stored separately from candidate inputs.

The full offline audit covers the large release. It scores each published locale and split case with both frozen rankers. One query ID appears in both published splits, yielding 130,653 cases across 130,652 distinct IDs. The larger release was published for classification and substitute identification. INTENT uses its candidate lists as a supplementary reranking diagnostic.

Dataset SHA-256 fingerprint:

```text
ca01fb7a672eef0535663392e2263dd47dcfcdad71ab4b5cc771d8e81d68fce6
```
