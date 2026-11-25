"""On-device vault for correspondence tables. Never upload this store."""

from pathlib import Path
import json


class LocalVault:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)

    def save_table(self, document_id: str, table: dict[str, str]) -> Path:
        path = self.directory / f"{document_id}.vault.json"
        path.write_text(json.dumps(table, ensure_ascii=False, indent=2), encoding="utf-8")
        return path
