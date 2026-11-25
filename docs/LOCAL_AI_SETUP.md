# Local AI setup (Member 1)

Windows:

```powershell
cd local-ai
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
pytest tests -q
```

Linux / macOS:

```bash
cd local-ai
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
pytest tests -q
```

Optional later: install Tesseract OCR on the OS and set `TESSERACT_CMD`.

Do not download CamemBERT/XLM-R weights until you are ready to train or evaluate.
