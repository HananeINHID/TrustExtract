
from typing import Any


def map_spans_to_words(
    text: str,
    sensitive_spans: list[dict[str, Any]],
    pdf_words: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Associe chaque information sensible détectée dans le texte
    aux mots correspondants dans le PDF, avec leurs coordonnées.
    """

    mapped_spans = []

    # Préparer les positions des mots dans le texte extrait.
    word_positions = []
    search_from = 0

    for word in pdf_words:
        word_text = word["text"]

        # Retrouver le mot dans le texte, à partir de la position précédente.
        position = text.find(word_text, search_from)

        if position == -1:
            continue

        word_positions.append({
            **word,
            "start": position,
            "end": position + len(word_text),
        })

        search_from = position + len(word_text)

    # Associer les mots qui chevauchent une information sensible.
    for span in sensitive_spans:
        span_start = int(span["start"])
        span_end = int(span["end"])

        matched_words = []

        for word in word_positions:
            overlaps = (
                span_start < word["end"]
                and span_end > word["start"]
            )

            if overlaps:
                matched_words.append(word)

        if matched_words:
            mapped_spans.append({
                **span,
                "words": matched_words,
                "page": matched_words[0]["page"],
                "rectangles": [
                    {
                        "x0": word["x0"],
                        "y0": word["y0"],
                        "x1": word["x1"],
                        "y1": word["y1"],
                    }
                    for word in matched_words
                ],
            })

    return mapped_spans
