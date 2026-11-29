
import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from pydantic import BaseModel


# Dossier racine de local-ai
LOCAL_AI_ROOT = Path(__file__).resolve().parents[2]

# Charger les variables du fichier .env
load_dotenv(LOCAL_AI_ROOT / ".env")


def resolve_path(value: str | None, default: str) -> Path:
    """Convertit un chemin relatif en chemin absolu."""
    path = Path(value or default)

    if not path.is_absolute():
        path = LOCAL_AI_ROOT / path

    return path.resolve()


DEFAULT_ALLOWED_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://trustextract.web.app",
    "https://trustextract.firebaseapp.com",
)


def configured_origins() -> tuple[str, ...]:
    raw = os.getenv("LOCAL_API_ALLOWED_ORIGINS", "").strip()
    origins = tuple(item.strip() for item in raw.split(",") if item.strip()) if raw else DEFAULT_ALLOWED_ORIGINS
    for origin in origins:
        parsed = urlsplit(origin)
        if (
            origin == "*"
            or parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or parsed.path
            or parsed.query
            or parsed.fragment
            or origin.rstrip("/") != origin
        ):
            raise ValueError("LOCAL_API_ALLOWED_ORIGINS must contain explicit HTTP(S) origins only.")
    if len(set(origins)) != len(origins):
        raise ValueError("LOCAL_API_ALLOWED_ORIGINS contains duplicate origins.")
    return origins


class LocalSettings(BaseModel):
    vault_dir: Path
    ner_model_path: Path | None
    tesseract_cmd: str | None
    api_token: str | None
    allowed_origins: tuple[str, ...]


def load_settings() -> LocalSettings:
    """Charge les paramètres locaux de TrustExtract."""
    model_path = os.getenv("NER_MODEL_PATH", "").strip()

    return LocalSettings(
        vault_dir=resolve_path(os.getenv("VAULT_DIR"), "./vault"),
        ner_model_path=resolve_path(model_path, "") if model_path else None,
        tesseract_cmd=os.getenv("TESSERACT_CMD") or None,
        api_token=os.getenv("LOCAL_API_TOKEN", "").strip() or None,
        allowed_origins=configured_origins(),
    )
