
import re


INSTITUTION_MARKERS = [
    "lycée",
    "college",
    "collège",
    "université",
    "university",
    "faculté",
    "école",
    "institut",
    "school",
]

COMPANY_MARKERS = [
    "société",
    "entreprise",
    "company",
    "sarl",
    "sa",
    "sas",
    "groupe",
]


def find_contextual_entities(text: str) -> list[dict]:
    """
    Repère les établissements, les entreprises
    et les liens LinkedIn.
    """

    entities = []

    # 1. Détection des établissements et entreprises
    markers = {
        "INSTITUTION": INSTITUTION_MARKERS,
        "COMPANY": COMPANY_MARKERS,
    }

    for entity_type, keywords in markers.items():
        for keyword in keywords:
            pattern = re.compile(
                rf"\b{re.escape(keyword)}\b\s+[^,\n.;]+?"
                rf"(?=\s+(?:et|chez|dans|à|au|aux|puis)\b|[,.;\n]|$)",
                re.IGNORECASE,
            )

            for match in pattern.finditer(text):
                entities.append({
                    "label": entity_type,
                    "start": match.start(),
                    "end": match.end(),
                    "text": match.group(0).strip(),
                })

    # 2. Détection des liens LinkedIn
    linkedin_pattern = re.compile(
        r"(?:(?:https?://)?(?:www\.)?linkedin\.com/[^\s,;]+|"
        r"/in/[^\s,;]+(?:\s+[A-Za-zÀ-ÿ]+)?)",
        re.IGNORECASE,
    )

    for match in linkedin_pattern.finditer(text):
        entities.append({
            "label": "URL",
            "start": match.start(),
            "end": match.end(),
            "text": match.group(0).strip(),
        })

    return sorted(
        entities,
        key=lambda item: item["start"],
    )

# Langues à conserver dans les CV
LANGUAGE_NAMES = [
    "tamazight",
    "amazigh",
    "arabe",
    "français",
    "anglais",
    "espagnol",
    "allemand",
    "italien",
    "portugais",
    "chinois",
    "japonais",
    "russe",
]


def find_languages(text: str) -> list[dict]:
    """
    Repère les noms de langues dans la rubrique LANGUES
    afin d'éviter leur pseudonymisation.
    """

    entities = []

    # Chercher la rubrique LANGUES
    section_match = re.search(
        r"\bLANGUES\b(.*?)(?=\n[A-ZÀ-Ÿ][A-ZÀ-Ÿ\s]{2,}\n|$)",
        text,
        re.IGNORECASE | re.DOTALL,
    )

    if not section_match:
        return entities

    section = section_match.group(1)
    section_start = section_match.start(1)

    for language in LANGUAGE_NAMES:
        pattern = re.compile(
            rf"\b{re.escape(language)}\b",
            re.IGNORECASE,
        )

        for match in pattern.finditer(section):
            entities.append({
                "label": "LANGUAGE",
                "start": section_start + match.start(),
                "end": section_start + match.end(),
                "text": match.group(0),
            })

    return entities
