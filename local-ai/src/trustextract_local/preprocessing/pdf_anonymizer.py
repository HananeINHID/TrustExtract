
from pathlib import Path
from typing import Any

import pymupdf


def anonymize_pdf(
    input_path: str | Path,
    output_path: str | Path,
    mapped_spans: list[dict[str, Any]],
) -> None:
    """
    Remplace les informations sensibles par des pseudonymes
    dans un nouveau PDF.
    """

    input_path = Path(input_path)
    output_path = Path(output_path)

    if not input_path.exists():
        raise FileNotFoundError(f"PDF introuvable : {input_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    document = pymupdf.open(input_path)

    try:
        # Étape 1 : marquer toutes les zones sensibles.
        for item in mapped_spans:
            page_number = item["page"]
            page = document[page_number]

            for rect in item["rectangles"]:
                rectangle = pymupdf.Rect(
                    rect["x0"],
                    rect["y0"],
                    rect["x1"],
                    rect["y1"],
                )

                page.add_redact_annot(
                    rectangle,
                    fill=(1, 1, 1),
                )

        # Étape 2 : supprimer réellement le texte original.
        for page in document:
            page.apply_redactions()

        # Étape 3 : insérer les pseudonymes.
        for item in mapped_spans:
            page = document[item["page"]]
            rectangles = item["rectangles"]

            if not rectangles:
                continue

            # Calculer la zone englobant tous les mots.
            x0 = min(rect["x0"] for rect in rectangles)
            y0 = min(rect["y0"] for rect in rectangles)
            x1 = max(rect["x1"] for rect in rectangles)
            y1 = max(rect["y1"] for rect in rectangles)

            replacement = item.get("replacement", "[ANONYMISÉ]")

            # Agrandir légèrement la zone de remplacement.
            rectangle = pymupdf.Rect(
                x0 - 1,
                y0 - 2,
                x1 + 35,
                y1 + 3,
            )

            # Essayer plusieurs tailles de police.
            inserted = False

            for font_size in [8, 7, 6, 5, 4]:
                result = page.insert_textbox(
                    rectangle,
                    replacement,
                    fontsize=font_size,
                    fontname="helv",
                    color=(0, 0, 0),
                    align=0,
                )

                if result >= 0:
                    inserted = True
                    break

            if not inserted:
                print(
                    f"Attention : pseudonyme non inséré : {replacement}"
                )

        # Étape 4 : enregistrer le PDF anonymisé.
        document.save(
            output_path,
            garbage=4,
            deflate=True,
        )

        print("Anonymisation terminée avec succès !")

    finally:
        document.close()
