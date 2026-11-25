# Local AI (Member 1)

On-device OCR, NER, and pseudonymization. Original documents and correspondence tables stay on the user machine.

## Status after initialization

Implemented:

- Package layout `trustextract_local`
- Regex detector and a minimal consistent pseudonymizer
- Evaluation helper for Precision / Recall / F1
- Notebooks as empty workspaces

Not implemented:

- CamemBERT / XLM-RoBERTa fine-tuning
- Full OCR and PDF pipeline
- NER inference (no model download during init)

## Setup

```powershell
cd local-ai
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Tesseract must be installed separately on the OS for OCR later.

## Tests

```powershell
pytest tests -q
```
