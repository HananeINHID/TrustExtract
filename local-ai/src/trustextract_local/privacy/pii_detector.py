from trustextract_local.privacy import regex_detector


def detect_sensitive_spans(text: str) -> list[dict[str, str | int]]:
    """Hybrid detector. NER fusion is not implemented; regex only for now."""
    return regex_detector.detect(text)
