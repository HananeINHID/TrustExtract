from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import torch

from trustextract_local.models.ner_model import NerModel


class FakeTokenizer:
    def __call__(self, *_args, **_kwargs):
        return {
            "input_ids": torch.tensor([[1, 0, 0, 0], [2, 0, 0, 0]]),
            "attention_mask": torch.ones((2, 4), dtype=torch.long),
            "offset_mapping": torch.tensor([
                [[0, 0], [0, 3], [3, 5], [0, 0]],
                [[0, 0], [4, 6], [0, 0], [0, 0]],
            ]),
            "overflow_to_sample_mapping": torch.tensor([0, 0]),
        }


class FakeModel:
    config = SimpleNamespace(id2label={0: "O", 1: "B-GIVENNAME", 2: "I-GIVENNAME"})

    def __call__(self, input_ids, **_kwargs):
        labels = [0, 1, 2, 0] if input_ids[0, 0].item() == 1 else [0, 2, 0, 0]
        logits = torch.zeros((1, 4, 3))
        for index, label in enumerate(labels):
            logits[0, index, label] = 1
        return SimpleNamespace(logits=logits)


def test_long_text_windows_merge_partial_entities_with_global_offsets() -> None:
    model = NerModel.__new__(NerModel)
    model.settings = SimpleNamespace(ner_model_path=None)
    model.model_path = Path("unused")
    model.model = FakeModel()
    model.tokenizer = FakeTokenizer()

    assert model.predict("abcdef") == [{"label": "GIVENNAME", "start": 0, "end": 6, "text": "abcdef"}]
