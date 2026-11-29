#!/usr/bin/env python3
"""Validate the offline Local AI model artifact and optional Transformers load."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL_AI = ROOT / "local-ai"
sys.path.insert(0, str(LOCAL_AI / "src"))

from trustextract_local.config import load_settings  # noqa: E402

REQUIRED = {
    "config.json",
    "label2id.json",
    "model.safetensors",
    "tokenizer.json",
    "tokenizer_config.json",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--load-model", action="store_true", help="Load model weights locally to verify runtime compatibility.")
    args = parser.parse_args()

    model_path = load_settings().ner_model_path
    if model_path is None:
        print("ERROR: NER_MODEL_PATH is empty. Set it in local-ai/.env.", file=sys.stderr)
        return 2
    if not model_path.is_dir():
        print(f"ERROR: model directory is missing: {model_path}", file=sys.stderr)
        return 2

    missing = sorted(name for name in REQUIRED if not (model_path / name).is_file())
    if missing:
        print("ERROR: incomplete model directory; missing " + ", ".join(missing), file=sys.stderr)
        return 2

    manifest_path = LOCAL_AI / "MODEL_MANIFEST.sha256"
    expected = {}
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        digest, name = line.split(maxsplit=1)
        expected[name.strip()] = digest.lower()
    if set(expected) != REQUIRED:
        print("ERROR: model manifest does not match the required artifact list.", file=sys.stderr)
        return 2

    for name in sorted(REQUIRED):
        path = model_path / name
        with path.open("rb") as artifact:
            digest = hashlib.file_digest(artifact, "sha256").hexdigest()
        if digest != expected[name]:
            print(f"ERROR: SHA-256 mismatch for {name}; use the approved model artifact.", file=sys.stderr)
            return 2
        print(f"OK: {name} ({path.stat().st_size:,} bytes, SHA-256 verified)")

    config = json.loads((model_path / "config.json").read_text(encoding="utf-8"))
    labels = config.get("id2label", {})
    if config.get("architectures") != ["XLMRobertaForTokenClassification"] or len(labels) != 39:
        print("ERROR: model architecture or label mapping does not match TrustExtract NER.", file=sys.stderr)
        return 2

    if args.load_model:
        try:
            from trustextract_local.models.ner_model import NerModel

            model = NerModel(model_path)
            model._load_model()
        except Exception:
            print("ERROR: model files are present but Transformers could not load them locally.", file=sys.stderr)
            return 2
        print("OK: XLM-RoBERTa tokenizer and token-classification model loaded on CPU.")

    print(f"Model artifact verified at {model_path}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
