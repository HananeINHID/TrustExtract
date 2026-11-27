
from pathlib import Path

from trustextract_local.preprocessing.pdf_parser import extract_text, extract_words
from trustextract_local.preprocessing.span_mapper import map_spans_to_words
from trustextract_local.preprocessing.pdf_anonymizer import anonymize_pdf
from trustextract_local.privacy.pii_detector import detect_sensitive_spans


# 1. Chemins des fichiers
input_pdf = Path("datasets/raw/CV_Salma_Bennani_fictif.pdf")
output_pdf = Path("datasets/processed/CV_Salma_anonymise.pdf")


# 2. Extraire le texte et les mots du PDF
print("1. Extraction du texte...")
text = extract_text(input_pdf)

print("2. Extraction des mots et coordonnées...")
pdf_words = extract_words(input_pdf)


# 3. Détecter les informations sensibles
print("3. Détection des informations sensibles...")
sensitive_spans = detect_sensitive_spans(text)


# 4. Associer les informations à leurs coordonnées
print("4. Association aux coordonnées...")
mapped_spans = map_spans_to_words(text, sensitive_spans, pdf_words)


# 5. Préparer les pseudonymes
print("5. Préparation des pseudonymes...")

counters = {}
pseudonym_table = {}
replacement_by_original = {}

for item in mapped_spans:
    original = item["text"]

    if original not in pseudonym_table:
        label = item["label"]
        counters[label] = counters.get(label, 0) + 1
        pseudonym = f"{label}_{counters[label]:03d}"
        pseudonym_table[original] = pseudonym

    item["replacement"] = pseudonym_table[original]
    replacement_by_original[original] = item["replacement"]


# 6. Anonymiser le PDF
print("6. Anonymisation du PDF...")
anonymize_pdf(input_pdf, output_pdf, mapped_spans)


# 7. Vérifier le résultat
print("\n========== RÉSULTAT ==========")
print("PDF anonymisé :", output_pdf.resolve())

print("\nCorrespondances locales :")
for original, pseudonym in pseudonym_table.items():
    print(f"{original} --> {pseudonym}")

print("\nTest terminé !")
