from typing import List, Literal, Optional
from pydantic import BaseModel, Field


# --- LLM Structured Output Schemas ---

class QuizOption(BaseModel):
    key: Literal["A", "B", "C", "D"] = Field(description="Seçenek harfi (A, B, C veya D)")
    text: str = Field(description="Seçenek metni")


class QuizQuestionLLM(BaseModel):
    id: int = Field(description="1'den 5'e kadar soru numarası")
    type: Literal["mcq", "open_ended"] = Field(description="Soru türü: mcq (çoktan seçmeli) veya open_ended (açık uçlu)")
    topic: str = Field(description="Sorunun ait olduğu alt konu başlığı")
    question: str = Field(description="Soru metni (Türkçe)")
    options: Optional[List[QuizOption]] = Field(
        default=None,
        description="mcq türü için tam 4 seçenek (A, B, C, D). open_ended için null veya boş liste.",
    )
    correct_option: Optional[Literal["A", "B", "C", "D"]] = Field(
        default=None,
        description="mcq türü için doğru seçenek harfi. open_ended için null.",
    )
    expected_answer: str = Field(description="Beklenen doğru cevabın kısa açıklaması (Türkçe)")


class QuizGenerationLLM(BaseModel):
    is_valid_notes: bool = Field(
        description="Metin anlamlı ve yeterli bir ders notuysa true; çok kısa, alakasız veya ders notu değilse false"
    )
    rejection_reason: Optional[str] = Field(
        default=None,
        description="is_valid_notes false ise öğrenciye gösterilecek Türkçe gerekçe; true ise null",
    )
    detected_topics: List[str] = Field(
        default_factory=list,
        description="Ders notunda tespit edilen ana konu başlıkları (Türkçe)",
    )
    questions: List[QuizQuestionLLM] = Field(
        default_factory=list,
        description="is_valid_notes true ise tam 5 soru (3 mcq + 2 open_ended); false ise boş liste",
    )


class OpenEndedGradeLLM(BaseModel):
    question_id: int = Field(description="Açık uçlu sorunun id değeri")
    score: int = Field(ge=0, le=100, description="0 ile 100 arasında puan")
    status: Literal["dogru", "kismen_dogru", "yanlis", "bos"] = Field(
        description="Cevap durumu: dogru, kismen_dogru, yanlis veya bos"
    )
    feedback: str = Field(description="Öğrenciye yapıcı, net Türkçe geri bildirim")


class McqFeedbackLLM(BaseModel):
    question_id: int = Field(description="Çoktan seçmeli sorunun id değeri")
    feedback: str = Field(description="Doğru seçeneği kısaca açıklayan Türkçe geri bildirim")


class WeakTopic(BaseModel):
    topic: str = Field(description="Eksik veya zayıf konu başlığı")
    priority: Literal["yuksek", "orta", "dusuk"] = Field(description="Öncelik düzeyi")
    reason: str = Field(description="Bu konunun neden eksik belirlendiğinin kısa açıklaması")


class EvaluationLLM(BaseModel):
    open_ended_evaluations: List[OpenEndedGradeLLM] = Field(
        description="Yalnızca açık uçlu soruların puan ve geri bildirimleri"
    )
    mcq_feedbacks: List[McqFeedbackLLM] = Field(
        description="Çoktan seçmeli sorular için kısa açıklayıcı geri bildirimler"
    )
    weak_topics: List[WeakTopic] = Field(
        default_factory=list,
        description="Öncelik sırasına göre eksik/zayıf konular listesi",
    )
    coach_summary: str = Field(description="Genel koçluk özeti ve sonraki adım tavsiyesi (Türkçe)")


class StudySession(BaseModel):
    topic: str = Field(description="Çalışılacak konu")
    duration_minutes: int = Field(ge=10, le=360, description="Oturum süresi (dakika)")
    task: str = Field(description="Somut çalışma görevi (ör. özet çıkarma, soru çözme)")


class DailyPlanItem(BaseModel):
    day: int = Field(ge=1, le=14, description="Gün numarası (1'den başlayarak)")
    date_label: str = Field(description="Gün etiketi (ör. Gün 1 - 24 Aralık)")
    sessions: List[StudySession] = Field(description="O günün çalışma oturumları")


class StudyPlanLLM(BaseModel):
    is_realistic: bool = Field(
        description="Verilen gün ve günlük müsait saat eksik konuları makul biçimde çalışmaya yetiyorsa true, yetmiyorsa false"
    )
    feasibility_warning: Optional[str] = Field(
        default=None,
        description="is_realistic false ise gerçekçi neden ve acil öncelik uyarısı; true ise null veya kısa not",
    )
    daily_plan: List[DailyPlanItem] = Field(
        description="Planlanacak günler için günlük oturum listesi"
    )
    remaining_period_note: Optional[str] = Field(
        default=None,
        description="Sınav 14 günden uzaksa kalan dönem için kısa genel tekrar önerisi; değilse null",
    )
    motivation_note: str = Field(description="Öğrenciye kısa, samimi ve gerçekçi koçluk notu (Türkçe)")


# --- Public API Request / Response Schemas ---

class QuizTextRequest(BaseModel):
    notes: str = Field(min_length=1, description="Ders notu metni")


class PublicQuizQuestion(BaseModel):
    id: int
    type: Literal["mcq", "open_ended"]
    topic: str
    question: str
    options: Optional[List[QuizOption]] = None


class QuizResponse(BaseModel):
    quiz_id: Optional[str] = None
    is_valid_notes: bool
    rejection_reason: Optional[str] = None
    detected_topics: List[str] = Field(default_factory=list)
    questions: List[PublicQuizQuestion] = Field(default_factory=list)
    note_char_count: int
    prompt_version: str
    turkish_warning: Optional[str] = None


class StudentAnswer(BaseModel):
    question_id: int
    answer: str = ""


class EvaluateRequest(BaseModel):
    quiz_id: str
    answers: List[StudentAnswer]


class QuestionEvaluationResult(BaseModel):
    question_id: int
    type: Literal["mcq", "open_ended"]
    topic: str
    question: str
    student_answer: str
    correct_answer: str
    score: int
    status: Literal["dogru", "kismen_dogru", "yanlis", "bos"]
    graded_by: Literal["code", "llm"]
    feedback: str


class EvaluateResponse(BaseModel):
    quiz_id: str
    overall_score: int
    mcq_score: int
    open_ended_score: int
    coach_summary: str
    evaluations: List[QuestionEvaluationResult]
    weak_topics: List[WeakTopic]
    prompt_version: str


class PlanRequest(BaseModel):
    quiz_id: str
    exam_date: str = Field(description="YYYY-MM-DD biçiminde sınav tarihi")
    daily_hours: float = Field(ge=0.5, le=12, description="Günlük müsait çalışma saati (0.5 - 12)")


class DailyPlanValidated(BaseModel):
    day: int
    date_label: str
    total_minutes: int
    sessions: List[StudySession]


class PlanResponse(BaseModel):
    days_until_exam: int
    planned_days: int
    remaining_days_after_plan: int
    daily_max_minutes: int
    is_realistic: bool
    feasibility_warning: Optional[str] = None
    duration_check_passed: bool
    duration_violations: List[str] = Field(default_factory=list)
    duration_adjusted_note: Optional[str] = None
    day_count_check_passed: bool = True
    day_count_issues: List[str] = Field(default_factory=list)
    day_count_warning: Optional[str] = None
    daily_plan: List[DailyPlanValidated]
    remaining_period_note: Optional[str] = None
    motivation_note: str
    prompt_version: str
