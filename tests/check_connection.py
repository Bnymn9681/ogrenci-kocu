"""Tek bir kısa istekle Gemini API bağlantısını doğrular. API anahtarını asla yazdırmaz."""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.llm_client import GeminiClient, LLMServiceError


def main() -> int:
    client = GeminiClient()
    print(f"Model: {client.model} | Thinking Level: {client.thinking_level} | Anahtar tanımlı: {client.is_configured}")
    if not client.is_configured:
        print("DURUM: GEMINI_API_KEY boş veya tanımlı değil.")
        return 2
    try:
        ok, text, elapsed = client.ping()
        print(f"DURUM: Bağlantı başarılı ({elapsed} sn). Yanıt: {text!r}")
        return 0 if ok else 1
    except LLMServiceError as exc:
        print(f"DURUM: HATA [{exc.error_code}] (HTTP {exc.status_code}): {exc.message}")
        return 1
    except Exception as exc:
        print(f"DURUM: BEKLENMEYEN HATA ({type(exc).__name__}): {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
