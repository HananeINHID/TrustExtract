# TrustExtract — Evaluation Ground Truth & Freeze Record (Mission 3)

This directory holds the frozen reference annotations for the 60-document
bilingual V1 benchmark (`evaluation_v1_bilingual`) prior to any live Gemini
inference.

## Files

- `evaluation_v1_bilingual.json`: Complete expected structured extractions for
  all 60 documents (`EVAL_FR_*`, `EVAL_EN_*`), validated against
  `EmploymentContractExtraction`, `InvoiceExtraction`, and `CVExtraction`.
- `freeze_manifest.json`: Immutable SHA-256 freeze record covering dataset
  version, aggregate dataset hash, per-file dataset hashes, ground-truth hash,
  document count, and language/type/difficulty distributions.

## Annotation Policy

1. **Exact placeholder preservation**: Every `[CATEGORY_N]` token copied
   verbatim from source text; no invented or re-indexed placeholders.
2. **Original language preservation**: Extracted string values stay in French or
   English as written in each source document.
3. **Strict non-inference (`null` on absence or ambiguity)**:
   - Incomplete or vague dates (`"le mois prochain"`, `"avril"`, `"early spring"`,
     `"October without year"`, `"au printemps"`) → `null`.
   - Superseded vs. current terms: amendments/revisions/transfers extract only
     the active/revised contract or replacement invoice values (`[SALARY_2]`,
     revised totals, new issue date).
   - Signature dates and execution dates are distinguished from `start_date`.
   - Draft / unchosen alternatives (`"[SALARY_1] ou [SALARY_2], sans choix définitif"`)
     → `null`.
   - Degrees explicitly marked in progress (`"en cours"`, `"in progress"`,
     `"currently pursuing"`) are **not** counted as obtained (`highest_degree`).
   - Desired/applied roles (`"Target role"`, `"Objectif"`, `"Seeking"`,
     `"Poste recherché"`, `"Desired role"`, `"Candidature au poste de"`,
     `"Application for"`, `"Target"`) are excluded from `current_title` (`null`).
     A non-qualified `"Profil : développeuse junior"` header in `EVAL_FR_CV_001`
     is retained as `current_title`.
   - Indirect phrasing without an explicit contract-type label
     (`"n’a pas de terme fixé"`, `"no predetermined end date"`) sets
     `contract_type: null` to avoid unstated inference, while explicit unmasked
     shift arithmetic (`"cinq journées de sept heures"` → `35.0`,
     `"four ten-hour shifts"` → `40.0`) computes `weekly_hours`.
   - Masked financial amounts are never estimated or computed.
   - Masked graduation years are preserved verbatim as `"[DATE_N]"`.
   - Duplicate skills explicitly repeated in the same section (`Docker` in
     `EVAL_FR_CV_008` / `EVAL_EN_CV_008`) are deduplicated cleanly in `skills`.
   - Degrees written inline with field names (`"licence informatique"`,
     `"BSc Statistics"`) are split into `highest_degree` (`"licence"`, `"BSc"`)
     and `field_of_study` (`"informatique"`, `"Statistics"`).
4. **No live model usage**: Ground truth comes from direct review of the
   texts and extraction schemas before any model inference.

## Documented Limitations of Annotation & Automated Validation

- **Free-text surface phrasing boundaries**: Fields such as `service_description`
  (e.g., `"training services"` vs. line-item detail in `EVAL_EN_INVOICE_005`),
  `contract_type` surface variants (`"Contrat à durée indéterminée"` vs. `"CDI"`),
  and `highest_degree` + `field_of_study` boundary (`"diplôme"` + `"design graphique"`)
  involve editorial boundary choices documented above; exact string matching
  penalizes benign lexical paraphrases.
- **No `document_type` field inside `expected` dict**: Ground truth follows
  `smoke_bilingual.json` and omits the constant `document_type` discriminator
  inside `expected` (validated at document-wrapper level and ignored during field
  scoring via `EvaluationConfig.exclude_fields`).
- **Automated PII detection limits**: Heuristic regex checks (emails, phone-like
  digit runs, IBAN/SSN/card patterns) cannot guarantee semantic absence of
  unmasked real names or rare identifiers if an entity escaped upstream NER.
- **Approximate duplicate limits**: Character `SequenceMatcher` and token-shingle
  Jaccard ratios measure lexical similarity; cross-lingual FR/EN templates share
  structural domain concepts without triggering monolingual near-duplicate alerts.
- **Freeze governance**: Ground truth must **not** be altered after inspecting
  live Gemini predictions merely to raise scores. Any genuine erratum discovered
  post-freeze requires a version bump, documented rationale, and recomputed
  hashes in `freeze_manifest.json`.

## Ground-truth correction history

- Version 1.0.1 preserves source capitalization for the contract type labels
  in EVAL_FR_CONTRACT_001 and EVAL_EN_CONTRACT_006. The corrections were
  made during a source review before live Gemini inference. Dataset version
  1.0 and its document hashes are retained. The ground-truth SHA-256 covers
  the UTF-8 file bytes. The aggregate dataset SHA-256 covers the parsed records
  in validator file order, serialized as UTF-8 JSON with sorted object keys.
