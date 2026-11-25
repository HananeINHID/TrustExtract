import sys
from pathlib import Path

CLOUD_AI_ROOT = Path(__file__).resolve().parents[1]
if str(CLOUD_AI_ROOT) not in sys.path:
    sys.path.insert(0, str(CLOUD_AI_ROOT))
