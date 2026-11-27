# TrustExtract hackathon results

TrustExtract tested `gemini-3.5-flash-lite` on 60 frozen, synthetic pseudonymized
documents. The set contains 30 French and 30 English samples across
employment contracts, invoices, and CVs.

| Result | Measured value |
|---|---:|
| Field precision / recall | 95.82% / 97.76% |
| Micro-F1 / macro-F1 | 96.78% / 96.86% |
| Field accuracy | 96.62% |
| Document exact success | 42/60 (70.00%) |
| Structured output success | 60/60 (100.00%) |
| Pseudonym integrity / recall | 100.00% / 100.00% |
| API availability | 60/60 (100.00%) |
| Inference latency, median / P95 | 1028.4 ms / 4702.7 ms |
| Request attempts / additional retries | 61 / 1 |

Pacing was restricted to six requests per minute. The benchmark spent
501.39 s waiting under that limit, recorded separately
from inference latency. All 12 live integration tests passed. The six-sample
pilot scored 99.10% micro-F1 with 6/6
structured responses.

- [Global extraction quality](../benchmark-results/figures/01_global_quality.png)
- [Language comparison](../benchmark-results/figures/02_language.png)
- [Document-type comparison](../benchmark-results/figures/03_document_type.png)
- [Performance by difficulty](../benchmark-results/figures/04_difficulty.png)
- [Pseudonym preservation](../benchmark-results/figures/05_pseudonyms.png)

Member 1's separately reported local NER validation F1 is **94.18%**.
The cloud benchmark starts after pseudonymization. End-to-end privacy and
Firebase AI Logic were outside the measured scope.

[Scientific report](cloud_ai_evaluation_report.md) · [Full results JSON](../benchmark-results/full.json) · [Full results CSV](../benchmark-results/full.csv)
