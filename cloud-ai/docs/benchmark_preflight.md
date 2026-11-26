# Frozen benchmark preflight

The default mock copies the frozen reference outputs and assigns synthetic
latency. Use it to check the evaluation and export pipeline. Model performance
requires real predictions. An imperfect offline mock tests missing fields,
incorrect values, invented placeholders, and the effects on scoring.

## Scoring and scope

Precision and recall use micro-aggregated field counts over available,
schema-valid responses. Missing expected non-null values add false negatives.
Incorrect non-null predictions add a false positive and a false negative.
Field accuracy includes correct nulls. Document exact match and JSON and
schema validity use available responses as the denominator. API availability
uses all scheduled rows. Pseudonym integrity uses schema-valid responses
and pseudonym recall uses distinct expected tokens per scored row. Recursive
field comparison normalizes ordinary values and compares placeholders exactly.

The benchmark uses synthetic pseudonymized text and the standalone Python
Gemini path. It provides no measurement of local NER, end-to-end hybrid
privacy, or Firebase AI Logic. Lexical comparison can penalize valid
paraphrases. The six-document pilot is an operational check with one sample
per type and language.

## Live execution blockers

- The live runner sets attempts to 1 on success and failure. The Gemini
  service records real attempts and the configured retry cap is 4.
- The extraction pipeline exposes raw output for successful calls, but
  benchmark exports omit it. Validation failures also lack an exportable raw
  response. Live JSON validity should be audited against independent parsing,
  especially when a response fails only the Pydantic schema.
- Difficulty is available in the frozen corpus but absent from the benchmark
  report. The report also lacks the verified aggregate dataset hash and
  ground-truth hash in its run metadata. Fix export provenance and add
  difficulty reporting before the benchmark.
- The configured model is gemini-3.5-flash-lite. Active project rate limits,
  remaining quota, and usage tier require project-specific verification.
  [Gemini API rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)

The preflight stops before live calls. Keep the frozen dataset, ground truth,
and prompts fixed when addressing the reporting gaps.
