"""Comprehensive QA validation for the frozen 60-document TrustExtract evaluation set.

Can be executed directly from the command line or imported cleanly in pytest.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Ensure cloud-ai/ is importable when invoked as a script.
_CLOUD_AI_ROOT = Path(__file__).resolve().parents[2]
if str(_CLOUD_AI_ROOT) not in sys.path:
    sys.path.insert(0, str(_CLOUD_AI_ROOT))

from app.pipelines.extraction import _DOCUMENT_TYPE_REGISTRY  # noqa: E402
from app.pipelines.validation import (  # noqa: E402
    V1_CATEGORIES,
    _all_tokens_in_text,
    _extract_legacy_tokens,
    _has_partial_brackets,
    check_pseudonym_integrity,
)
from app.schemas.request import V1ExtractionRequest  # noqa: E402
from evaluation.metrics import extract_placeholder_token_set  # noqa: E402

EVAL_FILES: tuple[str, ...] = (
    "employment_contracts_fr.json",
    "employment_contracts_en.json",
    "invoices_fr.json",
    "invoices_en.json",
    "cvs_fr.json",
    "cvs_en.json",
)

DEV_FIXTURE_FILES: tuple[str, ...] = (
    "employment_contracts.json",
    "smoke_bilingual.json",
    "hybrid_integration_fixtures.json",
)

# Heuristic real-PII / confidential-info patterns scanned AFTER stripping valid [CAT_N] tokens.
_PII_HEURISTICS: dict[str, re.Pattern[str]] = {
    "unmasked_email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "unmasked_phone": re.compile(r"(?<!\w)(?:\+\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?){3,}\d{2,4}(?!\w)"),
    "unmasked_iban": re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{10,30}\b"),
    "unmasked_card": re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"),
    "unmasked_french_nir": re.compile(r"\b[12]\s?\d{2}\s?(?:0[1-9]|1[0-2])\s?\d{2,3}\s?\d{3}\s?\d{3}\b"),
    "unmasked_money_amount": re.compile(r"(?:\d[\d\s,.]*\s?(?:EUR|USD|GBP|MAD|CHF|CAD|€|\$|£)|(?:€|\$|£)\s?\d)"),
    "unmasked_salutation_name": re.compile(r"\b(?:M\.|Mme|Mr\.?|Mrs\.?|Ms\.?|Monsieur|Madame)\s+[A-ZÀ-Ý][a-zà-ÿ]{2,}"),
}

_V1_FULL_RE = re.compile(r"\[[A-Z][A-Z0-9]*_\d+\]")
_V1_ANY_CAT_RE = re.compile(r"\[([A-Z][A-Z0-9_]*)_(\d+)\]")

DOCUMENTED_LIMITATIONS: tuple[str, ...] = (
    "Heuristic PII checks cannot guarantee the semantic absence of plain-text personal names or rare identifiers.",
    "Approximate duplicate detection uses normalized character SequenceMatcher and 3-gram Jaccard lexical similarity; cross-lingual FR/EN pairs are not compared cross-lingually.",
    "Ground-truth values reflect deterministic literal-span rules documented in datasets/ground_truth/README.md (e.g., excluding 'in progress' degrees and unchosen draft salaries).",
    "Automated validation verifies structural completeness, Pydantic schemas, and placeholder integrity, not real-world NER recall.",
)


@dataclass
class DatasetQAReport:
    """Structured result of full dataset & ground-truth quality assurance."""

    valid: bool
    document_count: int
    annotated_count: int
    dataset_sha256: str
    ground_truth_sha256: str
    languages: dict[str, int]
    document_types: dict[str, int]
    type_language_matrix: dict[str, int]
    difficulty: dict[str, int]
    categories_used: list[str]
    max_internal_seq_similarity: float
    max_internal_seq_pair: tuple[str, str] | None
    max_internal_jaccard_similarity: float
    max_internal_jaccard_pair: tuple[str, str] | None
    max_dev_fixture_similarity: float
    max_dev_fixture_pair: tuple[str, str] | None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=lambda: list(DOCUMENTED_LIMITATIONS))


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _normalize_for_dedup(text: str) -> str:
    return " ".join(text.lower().split())


def _token_ngrams(text: str, n: int = 3) -> set[tuple[str, ...]]:
    tokens = re.findall(r"\[[a-z0-9_]+\]|\w+", _normalize_for_dedup(text))
    if len(tokens) < n:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}


def _jaccard(a: set[Any], b: set[Any]) -> float:
    if not a and not b:
        return 0.0
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def _collect_strings(obj: Any) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        out: list[str] = []
        for v in obj.values():
            out.extend(_collect_strings(v))
        return out
    if isinstance(obj, (list, tuple)):
        out = []
        for item in obj:
            out.extend(_collect_strings(item))
        return out
    return []


def _scan_pii_heuristics(text: str) -> list[str]:
    stripped = _V1_FULL_RE.sub(" ", text)
    hits: list[str] = []
    for label, pattern in _PII_HEURISTICS.items():
        match = pattern.search(stripped)
        if match:
            hits.append(f"{label}='{match.group(0)}'")
    return hits


def run_dataset_qa(
    cloud_ai_root: Path | None = None,
    *,
    seq_dup_threshold: float = 0.85,
    jaccard_dup_threshold: float = 0.70,
    dev_overlap_threshold: float = 0.75,
) -> DatasetQAReport:
    """Execute full Mission 3 QA validation across the evaluation dataset and ground truth."""
    root = cloud_ai_root or _CLOUD_AI_ROOT
    eval_dir = root / "datasets" / "evaluation"
    gt_dir = root / "datasets" / "ground_truth"
    syn_dir = root / "datasets" / "synthetic"

    errors: list[str] = []
    warnings: list[str] = []

    manifest_path = eval_dir / "manifest.json"
    freeze_path = gt_dir / "freeze_manifest.json"
    gt_path = gt_dir / "evaluation_v1_bilingual.json"

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    freeze = json.loads(freeze_path.read_text(encoding="utf-8"))
    gt_bytes = gt_path.read_bytes()
    actual_gt_hash = _sha256_bytes(gt_bytes)
    ground_truth: dict[str, Any] = json.loads(gt_bytes.decode("utf-8"))

    # 1. Manifest and freeze hash verification
    if freeze.get("ground_truth_sha256") != actual_gt_hash:
        errors.append(
            f"ground_truth_sha256 mismatch: freeze={freeze.get('ground_truth_sha256')}, actual={actual_gt_hash}"
        )
    if freeze.get("live_inference_executed") is not False:
        errors.append("freeze_manifest.live_inference_executed must be false at dataset freeze.")

    all_docs: list[dict[str, Any]] = []
    for fname in EVAL_FILES:
        fpath = eval_dir / fname
        fbytes = fpath.read_bytes()
        fhash = _sha256_bytes(fbytes)
        if manifest["files"][fname]["sha256"] != fhash:
            errors.append(f"{fname}: manifest.json SHA-256 mismatch ({fhash})")
        if freeze["dataset_files"][fname]["sha256"] != fhash:
            errors.append(f"{fname}: freeze_manifest.json SHA-256 mismatch ({fhash})")
        items = json.loads(fbytes.decode("utf-8"))
        for label, record in (("manifest", manifest["files"]), ("freeze", freeze["dataset_files"])):
            if record[fname]["count"] != len(items):
                errors.append(f"{fname}: {label} count mismatch")
        all_docs.extend(items)

    actual_dataset_hash = _sha256_bytes(
        json.dumps(all_docs, sort_keys=True, ensure_ascii=False).encode("utf-8")
    )
    if freeze.get("dataset_sha256") != actual_dataset_hash:
        errors.append(
            f"dataset_sha256 mismatch: freeze={freeze.get('dataset_sha256')}, actual={actual_dataset_hash}"
        )

    # 2. Counts & distributions
    lang_counts = Counter(d.get("language", "") for d in all_docs)
    type_counts = Counter(d.get("document_type", "") for d in all_docs)
    matrix_counts = Counter(
        f"{d.get('document_type', '')}:{d.get('language', '')}" for d in all_docs
    )
    diff_counts = Counter(d.get("difficulty", "") for d in all_docs)

    if len(all_docs) != 60:
        errors.append(f"Expected 60 documents, found {len(all_docs)}")
    if dict(lang_counts) != {"fr": 30, "en": 30}:
        errors.append(f"Invalid language distribution: {dict(lang_counts)}")
    if dict(type_counts) != {"employment_contract": 20, "invoice": 20, "cv": 20}:
        errors.append(f"Invalid document_type distribution: {dict(type_counts)}")
    expected_matrix = {
        "employment_contract:fr": 10,
        "employment_contract:en": 10,
        "invoice:fr": 10,
        "invoice:en": 10,
        "cv:fr": 10,
        "cv:en": 10,
    }
    if dict(matrix_counts) != expected_matrix:
        errors.append(f"Invalid type/language matrix: {dict(matrix_counts)}")
    if dict(diff_counts) != {"easy": 24, "medium": 24, "difficult": 12}:
        errors.append(f"Invalid difficulty distribution: {dict(diff_counts)}")

    for group in expected_matrix:
        group_difficulty = Counter(
            d["difficulty"] for d in all_docs
            if f"{d['document_type']}:{d['language']}" == group
        )
        if group_difficulty != {"easy": 4, "medium": 4, "difficult": 2}:
            errors.append(f"{group}: invalid difficulty distribution: {dict(group_difficulty)}")

    freeze_values = {
        "dataset_version": manifest["dataset_version"],
        "ground_truth_file": gt_path.name,
        "document_count": len(all_docs),
        "languages": dict(lang_counts),
        "document_types": dict(type_counts),
        "type_language_matrix": dict(matrix_counts),
        "difficulty": dict(diff_counts),
    }
    for field_name, actual in freeze_values.items():
        if freeze.get(field_name) != actual:
            errors.append(f"freeze_manifest.{field_name} mismatch")

    # 3. Unique IDs & Ground-truth completeness
    sample_ids = [str(d.get("sample_id", "")) for d in all_docs]
    if len(set(sample_ids)) != len(all_docs):
        dups = [sid for sid, cnt in Counter(sample_ids).items() if cnt > 1]
        errors.append(f"Duplicate sample_id values: {dups}")

    missing_gt = sorted(set(sample_ids) - set(ground_truth.keys()))
    extra_gt = sorted(set(ground_truth.keys()) - set(sample_ids))
    if missing_gt:
        errors.append(f"Missing ground-truth annotations for: {missing_gt}")
    if extra_gt:
        errors.append(f"Unexpected extra ground-truth keys: {extra_gt}")

    # 4. Per-document V1 contract, placeholders, schema, PII, and ground-truth integrity
    categories_used: set[str] = set()
    for doc in all_docs:
        sid = str(doc.get("sample_id", ""))
        dtype = str(doc.get("document_type", ""))
        lang = str(doc.get("language", ""))
        text = str(doc.get("anonymized_text", ""))

        if doc.get("dataset_version") != manifest["dataset_version"]:
            errors.append(f"{sid}: dataset_version mismatch")

        # Validate outgoing V1 request strictly (no difficulty/metadata leaked)
        try:
            req = V1ExtractionRequest(
                schema_version="1.0",
                document_id=sid,
                document_type=dtype,
                language=lang,
                anonymized_text=text,
            )
            if set(req.model_dump().keys()) != {
                "schema_version",
                "document_id",
                "document_type",
                "language",
                "anonymized_text",
            }:
                errors.append(f"{sid}: V1ExtractionRequest field mismatch")
        except Exception as exc:
            errors.append(f"{sid}: invalid V1 request payload ({exc})")

        # Placeholders in source text
        if _has_partial_brackets(text):
            errors.append(f"{sid}: malformed partial bracket placeholder in source text")
        legacy = _extract_legacy_tokens(text)
        if legacy:
            errors.append(f"{sid}: legacy unbracketed tokens in source text: {legacy}")
        v1_tokens = _V1_ANY_CAT_RE.findall(text)
        for cat, idx in v1_tokens:
            if not re.fullmatch(r"[1-9][0-9]*", idx):
                errors.append(f"{sid}: invalid placeholder index in source text: [{cat}_{idx}]")
            categories_used.add(cat)
            if cat not in V1_CATEGORIES:
                errors.append(f"{sid}: unapproved category '{cat}' in source text")

        # Real-PII scan on source text
        src_pii = _scan_pii_heuristics(text)
        if src_pii:
            errors.append(f"{sid}: potential unmasked PII in source text: {src_pii}")

        # Ground-truth checks
        if sid not in ground_truth:
            continue
        gt_entry = ground_truth[sid]
        if not isinstance(gt_entry, dict):
            errors.append(f"{sid}: ground-truth entry must be a JSON object")
            continue
        if gt_entry.get("document_type") != dtype:
            errors.append(f"{sid}: ground-truth document_type mismatch")
        if gt_entry.get("language") != lang:
            errors.append(f"{sid}: ground-truth language mismatch")
        if gt_entry.get("difficulty") != doc.get("difficulty"):
            errors.append(f"{sid}: ground-truth difficulty mismatch")

        expected = gt_entry.get("expected")
        if not isinstance(expected, dict):
            errors.append(f"{sid}: expected must be a JSON object")
            continue

        if dtype not in _DOCUMENT_TYPE_REGISTRY:
            continue  # The V1 request validation already reported the invalid type.
        schema_cls, _prompt = _DOCUMENT_TYPE_REGISTRY[dtype]
        required_schema_keys = set(schema_cls.model_fields.keys()) - {"document_type"}
        if set(expected.keys()) != required_schema_keys:
            missing_k = sorted(required_schema_keys - set(expected.keys()))
            extra_k = sorted(set(expected.keys()) - required_schema_keys)
            errors.append(
                f"{sid}: ground-truth keys do not match {schema_cls.__name__} "
                f"(missing={missing_k}, extra={extra_k})"
            )

        try:
            schema_cls.model_validate(expected, strict=True)
        except Exception as exc:
            errors.append(f"{sid}: Pydantic validation failed ({exc})")

        # No invented / unapproved / legacy placeholders in ground truth
        source_tokens = _all_tokens_in_text(text)
        gt_tokens = extract_placeholder_token_set(expected)
        invented = sorted(gt_tokens - source_tokens)
        if invented:
            errors.append(f"{sid}: invented placeholders in ground truth: {invented}")

        for s in _collect_strings(expected):
            if _has_partial_brackets(s):
                errors.append(f"{sid}: partial bracket placeholder in ground truth '{s}'")
            if _extract_legacy_tokens(s):
                errors.append(f"{sid}: legacy placeholder in ground truth '{s}'")
            for cat, idx in _V1_ANY_CAT_RE.findall(s):
                if not re.fullmatch(r"[1-9][0-9]*", idx):
                    errors.append(f"{sid}: invalid placeholder index in ground truth: [{cat}_{idx}]")
                if cat not in V1_CATEGORIES:
                    errors.append(f"{sid}: unapproved category '{cat}' in ground truth")
            gt_pii = _scan_pii_heuristics(s)
            if gt_pii:
                errors.append(f"{sid}: potential unmasked PII in ground truth: {gt_pii}")

        val_res = check_pseudonym_integrity(expected, text)
        if val_res.has_violations:
            errors.append(f"{sid}: pseudonym integrity violation in ground truth: {val_res.violations}")

    # 5. Exact & approximate duplicate detection within the 60 documents
    norm_texts = [_normalize_for_dedup(d["anonymized_text"]) for d in all_docs]
    ngrams_list = [_token_ngrams(d["anonymized_text"], n=3) for d in all_docs]

    seen_norm: dict[str, str] = {}
    for doc, ntext in zip(all_docs, norm_texts, strict=True):
        sid = doc["sample_id"]
        if ntext in seen_norm:
            errors.append(f"Exact duplicate text: {sid} == {seen_norm[ntext]}")
        else:
            seen_norm[ntext] = sid

    max_seq = 0.0
    max_seq_pair: tuple[str, str] | None = None
    max_jac = 0.0
    max_jac_pair: tuple[str, str] | None = None

    for i in range(len(all_docs)):
        for j in range(i + 1, len(all_docs)):
            if all_docs[i]["language"] != all_docs[j]["language"]:
                continue
            seq_r = difflib.SequenceMatcher(None, norm_texts[i], norm_texts[j]).ratio()
            jac_r = _jaccard(ngrams_list[i], ngrams_list[j])
            pair = (all_docs[i]["sample_id"], all_docs[j]["sample_id"])
            if seq_r > max_seq:
                max_seq = seq_r
                max_seq_pair = pair
            if jac_r > max_jac:
                max_jac = jac_r
                max_jac_pair = pair
            if seq_r >= seq_dup_threshold:
                errors.append(f"Approximate duplicate (SequenceMatcher={seq_r:.3f}): {pair}")
            if jac_r >= jaccard_dup_threshold:
                errors.append(f"Approximate duplicate (3-gram Jaccard={jac_r:.3f}): {pair}")

    # 6. Overlap check against development fixtures
    dev_entries: list[tuple[str, str]] = []
    dev_ids: set[str] = set()
    for fname in DEV_FIXTURE_FILES:
        fpath = syn_dir / fname
        if not fpath.exists():
            errors.append(f"Missing development fixture file: {fname}")
            continue
        raw = json.loads(fpath.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for key, val in raw.items():
                if not isinstance(val, dict):
                    continue
                req = val.get("cloud_boundary", {}).get("v1_request", val.get("request", val))
                did = str(req.get("document_id") or req.get("id") or key)
                dev_ids.add(did)
                local = val.get("local_only", {})
                fixture_texts = {
                    "request": req.get("anonymized_text") or req.get("text"),
                    "original_document": local.get("original_document"),
                    "expected_pseudonymized_text": local.get("expected_pseudonymized_text"),
                }
                seen_texts: set[str] = set()
                for source, fixture_text in fixture_texts.items():
                    if not fixture_text:
                        continue
                    normalized = _normalize_for_dedup(fixture_text)
                    if normalized not in seen_texts:
                        dev_entries.append((f"{fname}:{did}:{source}", normalized))
                        seen_texts.add(normalized)

    id_overlap = sorted(set(sample_ids) & dev_ids)
    if id_overlap:
        errors.append(f"Sample ID collision with dev fixtures: {id_overlap}")

    max_dev_sim = 0.0
    max_dev_pair: tuple[str, str] | None = None
    for doc, ntext in zip(all_docs, norm_texts, strict=True):
        sid = doc["sample_id"]
        for dev_label, dnorm in dev_entries:
            if ntext == dnorm:
                errors.append(f"Exact text match with dev fixture: {sid} == {dev_label}")
            r = difflib.SequenceMatcher(None, ntext, dnorm).ratio()
            if r > max_dev_sim:
                max_dev_sim = r
                max_dev_pair = (sid, dev_label)
            if r >= dev_overlap_threshold:
                errors.append(f"High overlap ({r:.3f}) with dev fixture: {sid} <-> {dev_label}")

    return DatasetQAReport(
        valid=len(errors) == 0,
        document_count=len(all_docs),
        annotated_count=len(ground_truth),
        dataset_sha256=actual_dataset_hash,
        ground_truth_sha256=actual_gt_hash,
        languages=dict(sorted(lang_counts.items())),
        document_types=dict(sorted(type_counts.items())),
        type_language_matrix=dict(sorted(matrix_counts.items())),
        difficulty=dict(sorted(diff_counts.items())),
        categories_used=sorted(categories_used),
        max_internal_seq_similarity=max_seq,
        max_internal_seq_pair=max_seq_pair,
        max_internal_jaccard_similarity=max_jac,
        max_internal_jaccard_pair=max_jac_pair,
        max_dev_fixture_similarity=max_dev_sim,
        max_dev_fixture_pair=max_dev_pair,
        errors=errors,
        warnings=warnings,
    )


def main() -> int:
    report = run_dataset_qa()
    print("=== TrustExtract Mission 3 Dataset & Ground-Truth QA ===")
    print(f"Valid:                     {report.valid}")
    print(f"Documents / Annotated:     {report.document_count} / {report.annotated_count}")
    print(f"Dataset SHA-256:           {report.dataset_sha256}")
    print(f"Ground-Truth SHA-256:      {report.ground_truth_sha256}")
    print(f"Languages:                 {report.languages}")
    print(f"Document types:            {report.document_types}")
    print(f"Type x Language matrix:    {report.type_language_matrix}")
    print(f"Difficulty distribution:   {report.difficulty}")
    print(f"Approved categories used:  {report.categories_used}")
    print(
        f"Max internal SeqMatcher:   {report.max_internal_seq_similarity:.4f} "
        f"{report.max_internal_seq_pair}"
    )
    print(
        f"Max internal 3g Jaccard:   {report.max_internal_jaccard_similarity:.4f} "
        f"{report.max_internal_jaccard_pair}"
    )
    print(
        f"Max dev-fixture overlap:   {report.max_dev_fixture_similarity:.4f} "
        f"{report.max_dev_fixture_pair}"
    )
    if report.errors:
        print("\nErrors:")
        for err in report.errors:
            print(f"  - {err}")
    print("\nDocumented limitations:")
    for lim in report.limitations:
        print(f"  - {lim}")
    return 0 if report.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
