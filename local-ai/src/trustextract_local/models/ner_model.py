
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

        # Tokenisation avec conservation des positions dans le texte original
        inputs = self.tokenizer(
            text,
            return_offsets_mapping=True,
            truncation=True,
            max_length=512,
            return_tensors="pt",
        )

        offsets = inputs.pop("offset_mapping")[0].tolist()

        with torch.no_grad():
            outputs = self.model(**inputs)

        predictions = outputs.logits[0].argmax(dim=-1).tolist()

        id2label = self.model.config.id2label

        findings = []
        current_entity = None

        for token_id, offset in zip(predictions, offsets):
            start, end = offset

            # Ignorer les tokens spéciaux
            if start == end:
                continue

            label = id2label[token_id]

            if label == "O":
                if current_entity is not None:
                    findings.append(current_entity)
                    current_entity = None
                continue

            # Séparer le préfixe BIO du type d'information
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

                current_entity = {
                    "label": entity_type,
                    "start": start,
                    "end": end,
                }

            elif prefix == "I" and current_entity is not None:
                current_entity["end"] = end

            elif prefix == "I":
                # Gérer un I- isolé comme le début d'une entité
                current_entity = {
                    "label": entity_type,
                    "start": start,
                    "end": end,
                }

        if current_entity is not None:
            findings.append(current_entity)

        # Récupérer le texte exact de chaque entité
        for finding in findings:
            finding["text"] = text[finding["start"]:finding["end"]]

        return findings
