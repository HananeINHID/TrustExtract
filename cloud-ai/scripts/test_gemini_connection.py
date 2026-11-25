"""List accessible Gemini models and optionally run a tiny generate call.

Does not print API keys. Requires cloud-ai/.env with GEMINI_API_KEY.
GEMINI_MODEL can be left empty; the script will list models instead of guessing one.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv


def main() -> int:
    env_path = Path(__file__).resolve().parents[1] / ".env"
    load_dotenv(env_path)

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model_name = os.getenv("GEMINI_MODEL", "").strip()

    if not api_key:
        print("GEMINI_API_KEY is missing. Copy cloud-ai/.env.example to cloud-ai/.env and add a real key.")
        return 2

    try:
        from google import genai
        from google.genai import errors as genai_errors
    except ImportError:
        print("google-genai is not installed. Activate cloud-ai/.venv and pip install -r requirements.txt")
        return 1

    client = genai.Client(api_key=api_key)

    try:
        print("Listing accessible models...")
        count = 0
        for model in client.models.list():
            name = getattr(model, "name", "")
            display = getattr(model, "display_name", "")
            print(f"- {name} ({display})")
            count += 1
            if count >= 40:
                print("(truncated)")
                break
        if count == 0:
            print("No models returned. Check authentication and API enablement.")
            return 3

        if not model_name:
            print("GEMINI_MODEL is empty. Set it to a name from the list above, then rerun to test generate_content.")
            return 0

        print(f"Testing generate_content with configured model name (not printed if invalid).")
        response = client.models.generate_content(
            model=model_name,
            contents="Reply with the single word: ok",
        )
        text = getattr(response, "text", "") or ""
        print(f"generate_content succeeded. Response length={len(text)} (content omitted).")
        return 0
    except genai_errors.ClientError as exc:
        message = str(exc).lower()
        if "401" in message or "403" in message or "unauth" in message:
            print("Authentication failed. Check GEMINI_API_KEY.")
            return 4
        if "429" in message or "quota" in message:
            print("Quota exceeded. Retry later or check the Gemini API quota.")
            return 5
        print(f"Gemini client error: {exc}")
        return 6
    except Exception as exc:  # noqa: BLE001
        print(f"Connection failed: {type(exc).__name__}: {exc}")
        return 7


if __name__ == "__main__":
    sys.exit(main())
