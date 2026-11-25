import re

EMAIL = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
PHONE = re.compile(r"(?:\+33|0)[1-9](?:[\s.-]?\d{2}){4}")


def detect(text: str) -> list[dict[str, str | int]]:
    findings: list[dict[str, str | int]] = []
    for pattern, label in ((EMAIL, "EMAIL"), (PHONE, "PHONE")):
        for match in pattern.finditer(text):
            findings.append(
                {
                    "label": label,
                    "start": match.start(),
                    "end": match.end(),
                    "text": match.group(0),
                }
            )
    return findings
