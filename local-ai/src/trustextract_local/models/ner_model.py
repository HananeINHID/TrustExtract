from trustextract_local.models.base_model import BaseLocalModel


class NerModel(BaseLocalModel):
    """CamemBERT / XLM-RoBERTa NER wrapper. No weights are loaded during init."""

    def predict(self, _text: str) -> list[dict]:
        raise NotImplementedError("NER inference is not implemented yet. Do not download models from this stub.")
