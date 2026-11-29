
from trustextract_local.privacy import regex_detector
from trustextract_local.privacy.context_analyzer import (
    find_contextual_entities,
    find_languages,
)
from trustextract_local.models.ner_model import NerModel


ner_model = NerModel()


def _resolve_overlaps(findings: list[dict]) -> list[dict]:
    """Prefer exact email/phone rules, then longer deterministic non-overlapping spans."""
    prioritized = sorted(
        findings,
        key=lambda item: (
            0 if item["label"] in {"EMAIL", "TELEPHONENUM"} else 1,
            -(int(item["end"]) - int(item["start"])),
            int(item["start"]),
            str(item["label"]),
        ),
    )
    selected: list[dict] = []
    for finding in prioritized:
        start, end = int(finding["start"]), int(finding["end"])
        if any(start < int(existing["end"]) and end > int(existing["start"]) for existing in selected):
            continue
        selected.append(finding)
    return sorted(selected, key=lambda item: (int(item["start"]), int(item["end"])))


def detect_sensitive_spans(text: str) -> list[dict[str, str | int]]:
    """
    Combine NER, Regex et analyse contextuelle.

    - Les informations personnelles sont détectées.
    - Les établissements sont conservés.
    - Les langues dans la rubrique LANGUES sont conservées.
    - Les entreprises sont détectées comme une entité COMPANY.
    - Les liens LinkedIn sont détectés comme une entité URL.
    """

    if not isinstance(text, str):
        raise TypeError("Le texte doit être une chaîne de caractères.")

    if not text.strip():
        return []

    # 1. Détection avec NER et Regex
    ner_findings = ner_model.predict(text)
    regex_findings = regex_detector.detect(text)

    findings = ner_findings + regex_findings

    # 2. Analyse contextuelle
    contextual_findings = find_contextual_entities(text)
    language_findings = find_languages(text)

    institutions = [
        item for item in contextual_findings
        if item["label"] == "INSTITUTION"
    ]

    companies = [
        item for item in contextual_findings
        if item["label"] == "COMPANY"
    ]

    urls = [
        item for item in contextual_findings
        if item["label"] == "URL"
    ]

    # 3. Protéger les établissements, entreprises,
    # liens LinkedIn et langues contre les détections NER partielles.
    protected_entities = (
        institutions
        + companies
        + urls
        + language_findings
    )

    filtered_findings = []

    for finding in findings:
        start = int(finding["start"])
        end = int(finding["end"])

        overlaps_context = any(
            start < int(entity["end"])
            and end > int(entity["start"])
            for entity in protected_entities
        )

        if not overlaps_context:
            filtered_findings.append(finding)

    # 4. Ajouter les entreprises et les URL
    # comme entités complètes à pseudonymiser.
    filtered_findings.extend(companies)
    filtered_findings.extend(urls)

    # 5. Harmoniser les catégories équivalentes
    label_mapping = {
        "PHONE": "TELEPHONENUM",
    }

    unique_findings = {}

    for finding in filtered_findings:
        label = label_mapping.get(
            finding["label"],
            finding["label"],
        )

        normalized = {
            **finding,
            "label": label,
        }

        key = (
            normalized["start"],
            normalized["end"],
            normalized["label"],
        )

        unique_findings[key] = normalized

    # 6. Retourner les résultats dans l'ordre du texte
    return _resolve_overlaps(list(unique_findings.values()))
