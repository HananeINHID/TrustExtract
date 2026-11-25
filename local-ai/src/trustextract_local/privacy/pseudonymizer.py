from collections import defaultdict

from trustextract_local.privacy.pii_detector import detect_sensitive_spans


def pseudonymize(text: str) -> tuple[str, dict[str, str]]:
    """Replace detected regex spans with consistent placeholders.

    The correspondence table must stay on-device. Full NER-based
    pseudonymization is not implemented yet.
    """
    spans = sorted(detect_sensitive_spans(text), key=lambda item: int(item["start"]), reverse=True)
    counters: dict[str, int] = defaultdict(int)
    table: dict[str, str] = {}
    result = text
    for span in spans:
        original = str(span["text"])
        if original in table:
            placeholder = table[original]
        else:
            counters[str(span["label"])] += 1
            placeholder = f"{span['label']}_{counters[str(span['label'])]:03d}"
            table[original] = placeholder
        start = int(span["start"])
        end = int(span["end"])
        result = result[:start] + placeholder + result[end:]
    return result, table
