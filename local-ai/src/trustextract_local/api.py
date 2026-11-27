
from pathlib import Path
from tempfile import mkdtemp
from uuid import uuid4

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from trustextract_local.preprocessing.pdf_parser import extract_text, extract_words
from trustextract_local.preprocessing.span_mapper import map_spans_to_words
from trustextract_local.preprocessing.pdf_anonymizer import anonymize_pdf
from trustextract_local.privacy.pii_detector import detect_sensitive_spans


app = FastAPI(title="TrustExtract Local API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Stockage des sessions pendant l'exécution du serveur.
SESSIONS = {}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "TrustExtract Local API",
    }


@app.post("/api/v1/anonymize")
async def anonymize_document(file: UploadFile = File(...)):

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Seuls les fichiers PDF sont acceptés.",
        )

    session_id = str(uuid4())
    session_dir = Path(mkdtemp(prefix="trustextract_"))

    input_pdf = session_dir / "original.pdf"
    output_pdf = session_dir / "anonymized.pdf"

    try:
        # 1. Enregistrement du PDF reçu
        content = await file.read()
        input_pdf.write_bytes(content)

        # 2. Extraction du texte et des mots
        text = extract_text(input_pdf)
        pdf_words = extract_words(input_pdf)

        # 3. Détection des informations sensibles
        sensitive_spans = detect_sensitive_spans(text)

        # 4. Association des détections aux coordonnées du PDF
        mapped_spans = map_spans_to_words(
            text,
            sensitive_spans,
            pdf_words,
        )

        # 5. Création des pseudonymes
        counters = {}
        original_to_pseudonym = {}
        mapping_table = {}

        for item in mapped_spans:
            original = item["text"]

            if original not in original_to_pseudonym:
                label = item["label"]
                counters[label] = counters.get(label, 0) + 1

                pseudonym = f"{label}_{counters[label]:03d}"

                original_to_pseudonym[original] = pseudonym
                mapping_table[pseudonym] = original

            item["replacement"] = original_to_pseudonym[original]

        # 6. Anonymisation du PDF
        anonymize_pdf(
            input_pdf,
            output_pdf,
            mapped_spans,
        )

        # 7. Création du texte pseudonymisé
        pseudonymized_text = text

        for item in sorted(
            mapped_spans,
            key=lambda x: x["start"],
            reverse=True,
        ):
            pseudonymized_text = (
                pseudonymized_text[:item["start"]]
                + item["replacement"]
                + pseudonymized_text[item["end"]:]
            )

        # 8. Conservation du PDF anonymisé pour téléchargement
        SESSIONS[session_id] = {
            "directory": session_dir,
            "pdf": output_pdf,
        }

        # 9. Informations destinées à l'interface React
        entities = [
            {
                "category": item["label"],
                "originalValue": item["text"],
                "pseudonym": item["replacement"],
                "startOffset": item["start"],
                "endOffset": item["end"],
            }
            for item in mapped_spans
        ]

        return {
            "sessionId": session_id,
            "originalText": text,
            "pseudonymizedText": pseudonymized_text,
            "entities": entities,
            "mappingTable": mapping_table,
            "downloadUrl": f"/api/v1/download/{session_id}",
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


@app.get("/api/v1/download/{session_id}")
def download_anonymized_pdf(session_id: str):

    session = SESSIONS.get(session_id)

    if not session or not session["pdf"].exists():
        raise HTTPException(
            status_code=404,
            detail="Document introuvable.",
        )

    return FileResponse(
        session["pdf"],
        media_type="application/pdf",
        filename="document_anonymise.pdf",
    )
