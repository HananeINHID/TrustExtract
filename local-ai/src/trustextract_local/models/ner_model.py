
import os
from pathlib import Path

import torch

from trustextract_local.config import load_settings
from trustextract_local.models.base_model import BaseLocalModel


class NerModel(BaseLocalModel):
    """Wrapper local pour le modèle XLM-RoBERTa de détection des PII."""

    def __init__(self, model_path: str | Path | None = None):
        self.settings = load_settings()

        self.model_path = (
            Path(model_path)
            if model_path
            else self.settings.ner_model_path
        )

        self.tokenizer = None
        self.model = None

    def _load_model(self):
        """Charge le tokenizer et le modèle depuis le disque, sans Internet."""

        if self.model is not None:
            return

        if self.model_path is None or not self.model_path.exists():
            raise FileNotFoundError(
                f"Modèle introuvable : {self.model_path}"
            )

        # Interdire les téléchargements depuis Hugging Face
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"

        from transformers import AutoTokenizer, AutoModelForTokenClassification

        print("Chargement du tokenizer local...")
        self.tokenizer = AutoTokenizer.from_pretrained(
            str(self.model_path),
            local_files_only=True,
        )

        print("Chargement du modèle XLM-RoBERTa...")
        self.model = AutoModelForTokenClassification.from_pretrained(
            str(self.model_path),
            local_files_only=True,
        )

        # Utilisation du processeur (CPU)
        self.model.to("cpu")
        self.model.eval()

        print("Modèle chargé avec succès !")

    def predict(self, text: str) -> list[dict]:
        """Détecte les informations personnelles dans un texte."""

        if not isinstance(text, str):
            raise TypeError("Le texte doit être une chaîne de caractères.")

        if not text.strip():
            return []

        self._load_model()

        encoded = self.tokenizer(
            text,
            return_offsets_mapping=True,
            truncation=True,
            max_length=512,
            stride=64,
            return_overflowing_tokens=True,
            padding=True,
            return_tensors="pt",
        )
        offsets_by_window = encoded.pop("offset_mapping").tolist()
        encoded.pop("overflow_to_sample_mapping", None)
        id2label = self.model.config.id2label
        findings = []

        model_input_keys = {"input_ids", "attention_mask", "token_type_ids"}
        for window_index, offsets in enumerate(offsets_by_window):
            model_inputs = {
                key: value[window_index:window_index + 1]
                for key, value in encoded.items()
                if key in model_input_keys
            }
            with torch.no_grad():
                outputs = self.model(**model_inputs)
            predictions = outputs.logits[0].argmax(dim=-1).tolist()
            current_entity = None
            for token_id, offset in zip(predictions, offsets):
                start, end = offset
                if start == end:
                    continue

                label = id2label[token_id]
                if label == "O":
                    if current_entity is not None:
                        findings.append(current_entity)
                        current_entity = None
                    continue

                if "-" in label:
                    prefix, entity_type = label.split("-", 1)
                else:
                    prefix, entity_type = "B", label

                if prefix == "B" or (
                    current_entity is not None
                    and current_entity["label"] != entity_type
                ):
                    if current_entity is not None:
                        findings.append(current_entity)
                    current_entity = {"label": entity_type, "start": start, "end": end}
                elif prefix == "I" and current_entity is not None:
                    current_entity["end"] = end
                elif prefix == "I":
                    current_entity = {"label": entity_type, "start": start, "end": end}

            if current_entity is not None:
                findings.append(current_entity)

        merged = []
        for finding in sorted(findings, key=lambda item: (item["start"], item["end"])):
            if (
                merged
                and merged[-1]["label"] == finding["label"]
                and finding["start"] < merged[-1]["end"]
            ):
                merged[-1]["end"] = max(merged[-1]["end"], finding["end"])
            else:
                merged.append(dict(finding))
        findings = merged

        # Récupérer le texte exact de chaque entité
        for finding in findings:
            finding["text"] = text[finding["start"]:finding["end"]]

        return findings
