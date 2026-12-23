import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
GEMINI_THINKING_LEVEL: str = os.getenv("GEMINI_THINKING_LEVEL", "LOW").strip().upper() or "LOW"
DEFAULT_PROMPT_VERSION: str = os.getenv("PROMPT_VERSION", "v3").strip() or "v3"

MAX_NOTES_CHARS: int = 15000
MIN_NOTES_CHARS: int = 20
MAX_PLAN_DAYS: int = 14
MAX_UPLOAD_BYTES: int = 5 * 1024 * 1024  # 5 MB
PORT: int = int(os.getenv("PORT", "8000"))

PROMPTS_DIR = BASE_DIR / "prompts"
PUBLIC_DIR = BASE_DIR / "public"
