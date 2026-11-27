
import os
from pathlib import Path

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


class LocalSettings(BaseModel):
    vault_dir: Path
    ner_model_path: Path | None
    tesseract_cmd: str | None


def load_settings() -> LocalSettings:
    """Charge les paramètres locaux de TrustExtract."""
    model_path = os.getenv("NER_MODEL_PATH", "").strip()

    return LocalSettings(
        vault_dir=resolve_path(os.getenv("VAULT_DIR"), "./vault"),
        ner_model_path=resolve_path(model_path, "") if model_path else None,
        tesseract_cmd=os.getenv("TESSERACT_CMD") or None,
    )
