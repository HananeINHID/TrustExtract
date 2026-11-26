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

## Instrumentation and remaining live checks

The benchmark reports service-level attempts and latency including retry
backoff. Retry count equals attempts minus one for requests that reached the
SDK. The verified frozen corpus is the only dataset eligible for raw model
text, independently parsed JSON, and validated field exports. Response
validation errors use safe summaries. Credential-like strings are redacted.
Keep raw output artifacts restricted to the synthetic benchmark.

JSON includes difficulty aggregates and per-document results. CSV includes
difficulty labels, per-document telemetry and response data, and run metadata.
Both exports carry the verified corpus and reference hashes, prompt hashes,
configuration, UTC timestamps, model identifier, and source Git commit.

Before a live run, confirm the active project limits, remaining quota, and
usage tier for gemini-3.5-flash-lite. The CLI and live integration suite
default to 6 requests per minute. Set GEMINI_BENCHMARK_REQUESTS_PER_MINUTE
to an integer from 1 to 6 to lower the rate. Run one process at a time and
leave at least one request interval between separate processes. Every SDK
attempt uses the same pacing schedule within a process. Retry-After extends
the next request's wait. Rate-limit waiting is reported separately from
inference latency, which includes retry backoff. Explicit daily quota
exhaustion stops attempts immediately. An unresolved 429 also stops the
benchmark after the retry policy ends. Its partial exports report the stop
reason and count of unstarted rows.
[Gemini API rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)

Keep the frozen dataset, ground truth, and prompts fixed for the pilot and
benchmark. Finish the integration tests and the pilot before starting the
full run.
