
from trustextract_local.preprocessing.pdf_parser import extract_text, extract_words
from trustextract_local.privacy.pii_detector import detect_sensitive_spans
from trustextract_local.preprocessing.span_mapper import map_spans_to_words

# Chemin du CV
pdf_path = "datasets/raw/CV_Karima_Boutskaouin_Master_Data_IA.pdf"

print("1. Extraction du texte...")
text = extract_text(pdf_path)

print("2. Extraction des mots et des coordonnées...")
pdf_words = extract_words(pdf_path)

print("3. Détection des informations sensibles...")
sensitive_spans = detect_sensitive_spans(text)

print("4. Association des informations aux coordonnées...")
mapped_spans = map_spans_to_words(text, sensitive_spans, pdf_words)

print("\n========== RÉSULTATS ==========")

for item in mapped_spans:
    print(f"\nInformation : {item['text']}")
    print(f"Type       : {item['label']}")
    print(f"Page       : {item['page'] + 1}")
    print("Coordonnées :")

    for rect in item["rectangles"]:
        print(
            f"  x0={rect['x0']:.2f}, "
            f"y0={rect['y0']:.2f}, "
            f"x1={rect['x1']:.2f}, "
            f"y1={rect['y1']:.2f}"
        )

print("\nNombre d'informations détectées :", len(sensitive_spans))
print("Nombre d'informations associées :", len(mapped_spans))
