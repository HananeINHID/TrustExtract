from trustextract_local.privacy.regex_detector import detect
from trustextract_local.privacy.pseudonymizer import pseudonymize
from evaluation.metrics import token_classification_scores


def test_email_detection() -> None:
    findings = detect("Contact: ada@example.com")
    assert findings[0]["label"] == "EMAIL"


def test_pseudonymize_does_not_return_original_in_text() -> None:
    text = "Write to ada@example.com"
    result, table = pseudonymize(text)
    assert "ada@example.com" not in result
    assert "ada@example.com" in table


def test_metrics_smoke() -> None:
    scores = token_classification_scores(["O", "EMAIL"], ["O", "EMAIL"])
    assert scores["f1"] == 1.0
