"""Call every flash-family Gemini model available to this API key with a
trivial prompt and report which ones respond successfully. Read-only sanity
check, not part of the app itself."""
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai.errors import APIError

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")
API_KEY = os.getenv("GEMINI_API_KEY", "")

PROMPT = "say hello"


def list_flash_models(client: genai.Client) -> list[str]:
    names = []
    for m in client.models.list():
        name = m.name.removeprefix("models/")
        actions = m.supported_actions or []
        if "flash" in name and "generateContent" in actions:
            names.append(name)
    return sorted(names)


def main() -> None:
    if not API_KEY or API_KEY == "placeholder":
        raise SystemExit("GEMINI_API_KEY is not set in .env")

    client = genai.Client(api_key=API_KEY)
    models = list_flash_models(client)

    print(f"Found {len(models)} flash models. Testing prompt: {PROMPT!r}\n")

    results = []
    for name in models:
        try:
            response = client.models.generate_content(model=name, contents=PROMPT)
            text = (response.text or "").strip().replace("\n", " ")
            snippet = text[:60] + ("..." if len(text) > 60 else "")
            print(f"OK    {name:45s} -> {snippet!r}")
            results.append((name, True, snippet))
        except APIError as exc:
            print(f"FAIL  {name:45s} -> {exc.code} {exc.status}: {exc.message}")
            results.append((name, False, f"{exc.code} {exc.status}"))
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL  {name:45s} -> {exc}")
            results.append((name, False, str(exc)))

    ok = [r for r in results if r[1]]
    print(f"\n{len(ok)}/{len(results)} flash models responded successfully.")


if __name__ == "__main__":
    main()
