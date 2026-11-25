"""CLI entry point. Full anonymization pipeline is not implemented yet."""

import sys
from pathlib import Path

# Ensure src is on sys.path when invoked directly as a script
_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from trustextract_local import __version__


def main() -> None:
    print(f"TrustExtract local AI {__version__}")
    print("Initialization only: OCR, NER training, and full pseudonymization are not implemented.")


if __name__ == "__main__":
    main()
