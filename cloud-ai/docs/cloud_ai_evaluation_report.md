# TrustExtract Cloud AI evaluation

## Executive summary

One live pass of the frozen bilingual benchmark used `gemini-3.5-flash-lite`.
Gemini produced **60/60 structured outputs**, **96.78% micro-F1**
over scoreable fields, and **42/60 fully correct documents** across all
scheduled samples. Pseudonym integrity was **100.00%** and
expected-token recall was **100.00%**. Mean inference latency
was **1658.1 ms**, with pacing reported separately.

## Research objective and architecture

Measure standalone Python Gemini extraction for employment contracts, invoices,
and CVs in French and English. The benchmark runner supplies approved synthetic
pseudonymized text through the existing document-specific extraction pipeline.
The Python service calls the Gemini API with a structured response schema.
The evaluator compares the resulting Pydantic fields with frozen annotations
and separately checks placeholder integrity. Document IDs, difficulty, frozen
annotations, and local mapping tables are absent from the model prompt.

## Dataset and reference preparation

The 60 text excerpts were manually authored as synthetic pseudonymized documents.
They contain 30 French and 30 English samples, 20 per document type, and 10
per type/language intersection. Each intersection has four easy, four medium,
and two difficult samples. Difficulty is an editorial label.

The gold set was prepared before inference by reviewing every document against
the extraction schema. Annotators kept source placeholders and language,
used nulls for incomplete or ambiguous values, and never calculated masked
amounts. Ground truth 1.0.1 records two source capitalization corrections made
before live inference. Reference strings reflect editorial choices about
text spans, especially in free-text fields.
[Ground-truth policy](../datasets/ground_truth/README.md)

| Artifact | Version | Verified SHA-256 |
|---|---|---|
| Dataset | 1.0 | `edbcacafc3e88607377acd1870beeaf795e4dd0c861eca4f14c322bec11b3c38` |
| Ground truth | 1.0.1 | `f274accf2f1c4e6be38d216f62e242aa947c3278424e4e4d4bbe2c66b717fbfc` |

## Model configuration and experimental protocol

- Exact model `gemini-3.5-flash-lite` via the standalone Python Gemini SDK.
- One repetition per stage, sequential execution, and at least 10 seconds
  between SDK request starts. Retry backoff was bounded to
  4 attempts and
  20 seconds
  of retry budget. Pacing was outside that budget.
- Offline verification passed 284 non-integration tests and 60/60 dry-run
  validation checks. All 12 integration tests passed in 113.89s
  with 12 SDK attempts and a mean inference latency of 1219.0 ms.
  [Integration telemetry](../benchmark-results/integration_results.csv)
- One live six-document pilot covered each type/language combination. One live
  full run followed after the pilot passed availability, schema, pseudonym,
  provenance, and export checks. The full run includes the six pilot IDs in
  accordance with the frozen corpus. The pilot and full predictions are saved separately.

| Prompt | SHA-256 |
|---|---|
| employment_contract | `433dae5d7519318c646a69e1b7e4ef95fd06fa9088ad3b1d45d465a7ce06439c` |
| invoice | `9ea82184da2be5f19f8b499f7fe6b103d032ef2bc09a2a104065daac15d7686b` |
| cv | `10b435817297bb25fa99db6a0352a080654df31cffcc10e295211d2c326b7117` |

## Metrics and denominators

Precision is TP/(TP+FP), recall is TP/(TP+FN), and micro-F1 is
2TP/(2TP+FP+FN). Macro-F1 averages supported field paths. Quality metrics
aggregate available, schema-valid rows. Incorrect non-null values count as
both a false positive and a false negative. Field accuracy adds correct nulls
to true positives and divides by evaluated fields. Missing and incorrect
rates divide by expected non-null fields. Spurious non-null fields are
reflected in precision and exact match.

Document exact match divides exact scores by API-available rows. JSON and
schema validity also use API-available rows. Structured output success
counts available rows with valid JSON and schema over all 60 scheduled
documents. Availability uses all executed rows. Pseudonym integrity uses
available, schema-valid rows. Pseudonym recall pools the intersection of
expected and predicted distinct tokens per scored row, divided by the
expected token count. Placeholder matching preserves exact spelling and index.

## Global results

| Metric | Pilot (n=6) | Full run (n=60) |
|---|---:|---:|
| Field precision | 98.21% | 95.82% |
| Field recall | 100.00% | 97.76% |
| Micro-F1 | 99.10% | 96.78% |
| Macro-F1 | 98.81% | 96.86% |
| Field accuracy | 98.65% | 96.62% |
| Document exact match | 83.33% (5/6) | 70.00% (42/60) |
| Missing field rate | 0.00% | 0.81% |
| Incorrect prediction rate | 0.00% | 1.42% |
| JSON validity | 100.00% | 100.00% |
| Schema validity | 100.00% | 100.00% |
| Structured output success | 100.00% (6/6) | 100.00% (60/60) |
| Pseudonym integrity | 100.00% (6/6) | 100.00% (60/60) |
| Expected pseudonym recall | 100.00% (36/36) | 100.00% (319/319) |
| API availability | 100.00% (6/6) | 100.00% (60/60) |

The full run scored **481 TP**, **21 FP** and **11 FN**.
There were 234 correct nulls, and 14 spurious non-null field predictions. Overall exact success across
all scheduled samples was 70.00% (42/60).
Conditional field quality reflects only scoreable outputs, while overall
exact and structured success retain every scheduled sample in the denominator.
[Global quality figure](../benchmark-results/figures/01_global_quality.png)

## Language comparison

Language micro-F1 ranged from 95.95% (en, n=30) to 97.60% (fr, n=30).

| Group | n | Available | Schema valid | Precision | Recall | Micro-F1 | Field accuracy | Exact match | Mean latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| English | 30 | 100.00% | 100.00% | 95.18% | 96.73% | 95.95% | 95.68% | 63.33% | 1261.7 ms |
| French | 30 | 100.00% | 100.00% | 96.44% | 98.79% | 97.60% | 97.57% | 76.67% | 2054.5 ms |

[Language figure](../benchmark-results/figures/02_language.png)

## Document-type comparison

Document-type micro-F1 ranged from 93.90% (cv, n=20) to 98.61% (invoice, n=20).

| Group | n | Available | Schema valid | Precision | Recall | Micro-F1 | Field accuracy | Exact match | Mean latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| CV | 20 | 100.00% | 100.00% | 91.12% | 96.86% | 93.90% | 92.27% | 50.00% | 1804.1 ms |
| Employment contract | 20 | 100.00% | 100.00% | 97.40% | 98.04% | 97.72% | 98.33% | 75.00% | 2188.1 ms |
| Invoice | 20 | 100.00% | 100.00% | 98.88% | 98.33% | 98.61% | 98.64% | 85.00% | 982.0 ms |

[Document-type figure](../benchmark-results/figures/03_document_type.png)

## Difficulty comparison

Difficulty micro-F1 ranged from 94.12% (difficult, n=12) to 98.12% (easy, n=24).

| Group | n | Available | Schema valid | Precision | Recall | Micro-F1 | Field accuracy | Exact match | Mean latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Difficult | 12 | 100.00% | 100.00% | 93.51% | 94.74% | 94.12% | 94.59% | 50.00% | 1765.8 ms |
| Easy | 24 | 100.00% | 100.00% | 96.31% | 100.00% | 98.12% | 97.30% | 79.17% | 1512.8 ms |
| Medium | 24 | 100.00% | 100.00% | 96.15% | 96.62% | 96.39% | 96.96% | 70.83% | 1749.5 ms |

[Difficulty figure](../benchmark-results/figures/04_difficulty.png)

## Pseudonym preservation

The validator recorded 0 violation messages.
These include 0 absent-source token findings (invented or altered),
0 possible index changes or malformed-token findings,
and 0 incompatible field/category findings. The classes can
overlap. A suspected index change is a validator classification.
There were 0 missing expected distinct
token instances across scored rows.

The validator reported no placeholder violations.

[Pseudonym preservation figure](../benchmark-results/figures/05_pseudonyms.png)

## Extraction errors

The evaluator recorded 4 missing and 7
incorrect field predictions. The table also includes false-positive values
asserted where the reference is null. The most frequent errors were CV titles
(e.g., a target role presented as a current position) and degree labels.
In one draft contract, Gemini returned the valid source token `[SALARY_1]`
despite the listed alternatives. Placeholder preservation passed, but the
salary field was still wrong against the frozen reference.

| Field | Documents with an error | Example from synthetic data |
|---|---:|---|
| `current_title` | 8 | EVAL_EN_CV_001 expected null, received `"junior data analyst"` |
| `highest_degree` | 6 | EVAL_EN_CV_003 expected null, received `"BSc"` |
| `contract_type` | 3 | EVAL_EN_CONTRACT_006 expected `"SEASONAL"`, received null |
| `field_of_study` | 3 | EVAL_EN_CV_003 expected null, received `"Computer Science"` |
| `gross_monthly_salary` | 2 | EVAL_EN_CONTRACT_009 expected null, received `"[SALARY_1]"` |
| `service_description` | 2 | EVAL_EN_INVOICE_005 expected `"training services"`, received `"Workshop delivery [AMOUNT_1] GBP and course materials [AMOUNT_2] GBP"` |
| `invoice_number` | 1 | EVAL_EN_INVOICE_010 expected `"E010"`, received null |

[Field errors figure](../benchmark-results/figures/08_field_errors.png)

## Latency and service reliability

| Measure | Pilot | Full run |
|---|---:|---:|
| Inference latency mean | 1680.9 ms | 1658.1 ms |
| Inference latency median | 1058.8 ms | 1028.4 ms |
| Inference latency P95 | 3054.7 ms | 4702.7 ms |
| Inference latency minimum | 936.2 ms | 777.5 ms |
| Inference latency maximum | 3068.0 ms | 9211.9 ms |
| Total rate-limit waiting | 42.93 s | 501.39 s |
| SDK attempts | 6 | 61 |
| Additional retry attempts | 0 | 1 |
| Documents with retries | 0/6 | 1/60 |
| API-unavailable rows | 0 | 0 |

The attempt distribution was 59 document(s) with 1 attempt(s), 1 document(s) with 2 attempt(s).
Service diagnostics recorded 0 HTTP 429 and
1 HTTP 503 entries. There were no final API or response-validation failure categories.
Inference latency includes SDK time and retry backoff. Rate-limit waiting is
additional artificial pacing time and is excluded from the inference figures.
[Latency histogram](../benchmark-results/figures/06_latency_histogram.png) · [Latency by type](../benchmark-results/figures/07_latency_by_type.png) · [Availability](../benchmark-results/figures/09_api_availability.png) · [Attempts](../benchmark-results/figures/10_attempt_distribution.png)

## Scientific limitations

The benchmark has 60 synthetic documents, one inference per document, and no
independent resampling or real-document validation. The subgroup results are
descriptive. Difficulty is editorial, and exact lexical matching can
penalize reasonable paraphrases or alternative field boundaries. Live model
behavior, availability, and latency may vary with service and workload.

Member 1 separately reported **94.18% global XLM-RoBERTa validation F1** for
local NER. It uses a different task and denominator from Gemini field F1.
This evaluation measures cloud extraction and output placeholder preservation
on manually pseudonymized text. It provides no estimate of original-entity
detection, end-to-end privacy, or Firebase AI Logic performance. Preserving
placeholders does not establish a privacy guarantee.

The synthetic source distribution and scoring setup are fixed. Service
diagnostics capture the observed HTTP failure here, but the benchmark JSON
stores final error categories and attempt counts, so transient HTTP status
counts are carried in a separate diagnostic table.
[HTTP service-event counts](../benchmark-results/full_service_events.csv)

## Reproducibility

The full benchmark started at `2026-11-26T22:20:35.351482+00:00` and ended at
`2026-11-26T22:30:37.472617+00:00` from commit `f1b6d1db4fa066fefc9eac39083b209fc5ace5c4`. Run the following
offline from `cloud-ai` to validate the frozen artifacts and regenerate the
figures from the saved observations. Matplotlib 3.11.2 was used for rendering.

```powershell
.\.venv\Scripts\python.exe datasets/evaluation/validate_dataset.py
.\.venv\Scripts\python.exe scripts/run_benchmark.py dry-run --dataset evaluation_v1_bilingual
.\.venv\Scripts\python.exe scripts/plot_benchmark_results.py benchmark-results/full.json benchmark-results/figures benchmark-results/full_service_events.csv
```

The live command used `scripts/run_benchmark.py live --confirm-live --dataset
evaluation_v1_bilingual` with `RUN_GEMINI_INTEGRATION=1`,
`GEMINI_BENCHMARK_REQUESTS_PER_MINUTE=6`, and the CLI JSON/CSV export flags.
The pilot added the six `EVAL_{FR,EN}_{CONTRACT,INVOICE,CV}_001` selectors.

[Pilot JSON](../benchmark-results/pilot.json) · [Pilot CSV](../benchmark-results/pilot.csv) · [Full JSON](../benchmark-results/full.json) · [Full CSV](../benchmark-results/full.csv)

## Conclusion

The live run demonstrates structured extraction and measurable placeholder
preservation on the frozen bilingual test set. The difference between
field-level F1 and document exact match quantifies how often a mostly
correct extraction still needed individual field corrections.
