
from pathlib import Path

import pymupdf


def extract_text(path: str | Path) -> str:
    """
    Extrait tout le texte d'un fichier PDF.
    Retourne le texte de toutes les pages.
    """

    pdf_path = Path(path)

    if not pdf_path.exists():
        raise FileNotFoundError(f"Fichier PDF introuvable : {pdf_path}")

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError("Le fichier fourni doit être un PDF.")

    all_text = []

    with pymupdf.open(pdf_path) as document:
        for page in document:
            all_text.append(page.get_text("text"))

    return "\n".join(all_text)


def extract_words(path: str | Path) -> list[dict]:
    """
    Extrait les mots du PDF avec leurs coordonnées et leur numéro de page.

    Les coordonnées permettent de localiser les informations
    personnelles dans le document.
    """

    pdf_path = Path(path)

    if not pdf_path.exists():
        raise FileNotFoundError(f"Fichier PDF introuvable : {pdf_path}")

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError("Le fichier fourni doit être un PDF.")

    all_words = []

    with pymupdf.open(pdf_path) as document:
        for page_number, page in enumerate(document):

            words = page.get_text("words")

            for word in words:
                x0, y0, x1, y1, text = word[:5]

                all_words.append({
                    "page": page_number,
                    "text": text,
                    "x0": x0,
                    "y0": y0,
                    "x1": x1,
                    "y1": y1,
                })

    return all_words
