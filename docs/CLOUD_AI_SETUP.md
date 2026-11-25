# Cloud AI setup (Member 2)

```powershell
cd cloud-ai
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Put a real `GEMINI_API_KEY` in `.env`. Leave `GEMINI_MODEL` empty until:

```powershell
python scripts/test_gemini_connection.py
```

lists models your key can actually call. Then set `GEMINI_MODEL` to one of those names.

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Docker (academic service only):

```powershell
docker build -t trustextract-cloud-ai .
docker run --rm -p 8000:8000 --env-file .env trustextract-cloud-ai
```
