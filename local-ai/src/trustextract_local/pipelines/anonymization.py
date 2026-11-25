"""End-to-end local anonymization. OCR + NER stages are not implemented yet."""

from trustextract_local.privacy.pseudonymizer import pseudonymize


def anonymize_text(text: str) -> dict:
    pseudonymized, _table = pseudonymize(text)
    return {
        "pseudonymized_text": pseudonymized,
        "correspondence_table_included": False,
    }
