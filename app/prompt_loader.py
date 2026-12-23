from pathlib import Path
from app.config import PROMPTS_DIR

PROMPT_FILES = {
    "quiz": "01_quiz_generator.md",
    "evaluate": "02_answer_evaluator.md",
    "plan": "03_study_planner.md",
}


def load_prompt(prompt_key: str, version: str = "v1") -> str:
    if prompt_key not in PROMPT_FILES:
        raise ValueError(f"Bilinmeyen prompt anahtarı: {prompt_key}")
    path: Path = PROMPTS_DIR / version / PROMPT_FILES[prompt_key]
    if not path.exists():
        # Fall back to v1 if v2 is not yet created
        fallback = PROMPTS_DIR / "v1" / PROMPT_FILES[prompt_key]
        if version != "v1" and fallback.exists():
            path = fallback
        else:
            raise FileNotFoundError(f"Prompt dosyası bulunamadı: {path}")
    return path.read_text(encoding="utf-8").strip()


def resolve_active_version(requested_version: str) -> str:
    target = PROMPTS_DIR / requested_version
    if target.exists() and all((target / fname).exists() for fname in PROMPT_FILES.values()):
        return requested_version
    return "v1"
