import time
import uuid
from typing import Any, Callable, Dict, TypeVar
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from app.config import DEFAULT_PROMPT_VERSION, MAX_NOTES_CHARS, PUBLIC_DIR
from app.llm_client import GeminiClient, LLMServiceError
from app.note_parser import NoteParseError, extract_text_from_upload, validate_note_text
from app.pipeline import PipelineValidationError, run_evaluate_step, run_plan_step, run_quiz_step
from app.prompt_loader import resolve_active_version
from app.sample_notes import SAMPLE_LECTURE_NOTE
from app.schemas import (
    EvaluateRequest,
    EvaluateResponse,
    PlanRequest,
    PlanResponse,
    PublicQuizQuestion,
    QuizResponse,
    QuizTextRequest,
)

app = FastAPI(title="Yapay Zeka Öğrenci Koçu", version="1.0.0")

# Bellek içi oturum deposu: doğru cevaplar değerlendirme öncesinde tarayıcıya gönderilmez.
QUIZ_SESSIONS: Dict[str, Dict[str, Any]] = {}
MAX_SESSIONS = 100


def _get_client() -> GeminiClient:
    return GeminiClient()


def _active_prompt_version() -> str:
    return resolve_active_version(DEFAULT_PROMPT_VERSION)


def _store_session(quiz_id: str, data: Dict[str, Any]) -> None:
    if len(QUIZ_SESSIONS) >= MAX_SESSIONS:
        oldest_key = next(iter(QUIZ_SESSIONS))
        QUIZ_SESSIONS.pop(oldest_key, None)
    QUIZ_SESSIONS[quiz_id] = data


T_Ret = TypeVar("T_Ret")


def _call_with_transient_retry(fn: Callable[[], T_Ret]) -> T_Ret:
    """Geçici 503 yoğunluk hatalarında kullanıcıyı bekletmeden en fazla 2 kez kısa yeniden deneme yapar."""
    delays = (2, 4)
    for idx in range(len(delays) + 1):
        try:
            return fn()
        except LLMServiceError as exc:
            if exc.error_code == "service_unavailable" and idx < len(delays):
                time.sleep(delays[idx])
                continue
            raise


def _build_quiz_response(notes: str) -> QuizResponse:
    client = _get_client()
    version = _active_prompt_version()
    llm_quiz, _, _, turkish_warning = _call_with_transient_retry(
        lambda: run_quiz_step(client, notes, version, retry_on_ascii_turkish=True)
    )

    if not llm_quiz.is_valid_notes:
        return QuizResponse(
            quiz_id=None,
            is_valid_notes=False,
            rejection_reason=llm_quiz.rejection_reason
            or "Yüklenen içerik quiz üretmek için uygun bir ders notu olarak değerlendirilmedi.",
            detected_topics=llm_quiz.detected_topics,
            questions=[],
            note_char_count=len(notes),
            prompt_version=version,
            turkish_warning=None,
        )

    quiz_id = str(uuid.uuid4())
    _store_session(
        quiz_id,
        {
            "notes": notes,
            "questions": llm_quiz.questions,
            "detected_topics": llm_quiz.detected_topics,
            "prompt_version": version,
            "evaluation": None,
        },
    )

    public_questions = [
        PublicQuizQuestion(
            id=q.id,
            type=q.type,
            topic=q.topic,
            question=q.question,
            options=q.options if q.type == "mcq" else None,
        )
        for q in llm_quiz.questions
    ]

    return QuizResponse(
        quiz_id=quiz_id,
        is_valid_notes=True,
        rejection_reason=None,
        detected_topics=llm_quiz.detected_topics,
        questions=public_questions,
        note_char_count=len(notes),
        prompt_version=version,
        turkish_warning=turkish_warning,
    )


@app.exception_handler(NoteParseError)
async def note_parse_error_handler(_, exc: NoteParseError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(PipelineValidationError)
async def pipeline_validation_handler(_, exc: PipelineValidationError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(LLMServiceError)
async def llm_service_error_handler(_, exc: LLMServiceError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "error_code": exc.error_code},
    )


@app.get("/api/health")
def health_check():
    client = _get_client()
    return {
        "status": "ok",
        "model": client.model,
        "thinking_level": client.thinking_level,
        "prompt_version": _active_prompt_version(),
        "api_configured": client.is_configured,
        "max_notes_chars": MAX_NOTES_CHARS,
    }


@app.get("/api/sample-note")
def get_sample_note():
    return {"notes": SAMPLE_LECTURE_NOTE}


@app.post("/api/quiz", response_model=QuizResponse)
def create_quiz_from_text(payload: QuizTextRequest):
    cleaned = validate_note_text(payload.notes)
    return _build_quiz_response(cleaned)


@app.post("/api/quiz/upload", response_model=QuizResponse)
async def create_quiz_from_file(file: UploadFile = File(...)):
    content = await file.read()
    extracted = await run_in_threadpool(extract_text_from_upload, file.filename or "not.txt", content)
    return await run_in_threadpool(_build_quiz_response, extracted)


@app.post("/api/evaluate", response_model=EvaluateResponse)
def evaluate_quiz(payload: EvaluateRequest):
    session = QUIZ_SESSIONS.get(payload.quiz_id)
    if not session:
        raise HTTPException(
            status_code=404,
            detail="Quiz oturumu bulunamadı. Ders notunu yeniden yükleyip yeni bir quiz oluştur.",
        )

    client = _get_client()
    version = session["prompt_version"]
    eval_response, _, _, _ = _call_with_transient_retry(
        lambda: run_evaluate_step(
            client=client,
            notes=session["notes"],
            questions=session["questions"],
            answers=payload.answers,
            prompt_version=version,
            quiz_id=payload.quiz_id,
        )
    )
    session["evaluation"] = eval_response
    return eval_response


@app.post("/api/plan", response_model=PlanResponse)
def create_study_plan(payload: PlanRequest):
    session = QUIZ_SESSIONS.get(payload.quiz_id)
    if not session or not session.get("evaluation"):
        raise HTTPException(
            status_code=404,
            detail="Önce quiz cevaplarını değerlendirmelisin. Oturum bulunamadıysa baştan başla.",
        )

    evaluation: EvaluateResponse = session["evaluation"]
    client = _get_client()
    version = session["prompt_version"]
    plan_response, _, _, _ = _call_with_transient_retry(
        lambda: run_plan_step(
            client=client,
            weak_topics=evaluation.weak_topics,
            exam_date_str=payload.exam_date,
            daily_hours=payload.daily_hours,
            overall_score=evaluation.overall_score,
            prompt_version=version,
            adjust_overflow=True,
            retry_on_incomplete_days=True,
        )
    )
    return plan_response


if PUBLIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(PUBLIC_DIR)), name="static")


@app.get("/")
def serve_index():
    index_path = PUBLIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Arayüz dosyası bulunamadı.")
    return FileResponse(str(index_path))
