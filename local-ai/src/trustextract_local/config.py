from pathlib import Path

from pydantic import BaseModel


class LocalSettings(BaseModel):
    vault_dir: Path = Path("./vault")
    ner_model_path: str | None = None
    tesseract_cmd: str | None = None
