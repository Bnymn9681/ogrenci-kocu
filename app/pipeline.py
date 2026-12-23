from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple
from app.config import MAX_PLAN_DAYS
from app.llm_client import GeminiClient
from app.prompt_loader import load_prompt
from app.text_quality import analyze_turkish_diacritics, collect_quiz_text
from app.schemas import (
    DailyPlanValidated,
    EvaluateResponse,
    EvaluationLLM,
    PlanResponse,
    QuestionEvaluationResult,
    QuizGenerationLLM,
    QuizQuestionLLM,
    StudentAnswer,
    StudyPlanLLM,
    StudySession,
    WeakTopic,
)

MONTHS_TR = {
    1: "Ocak",
    2: "Şubat",
    3: "Mart",
    4: "Nisan",
    5: "Mayıs",
    6: "Haziran",
    7: "Temmuz",
    8: "Ağustos",
    9: "Eylül",
    10: "Ekim",
    11: "Kasım",
    12: "Aralık",
}


class PipelineValidationError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _format_tr_date(d: date) -> str:
    return f"{d.day} {MONTHS_TR[d.month]}"


def build_quiz_user_prompt(notes: str) -> str:
    return (
        "Aşağıdaki ders notunu incele ve sistem yönergelerine göre JSON çıktısı üret.\n\n"
        "<DERS_NOTU>\n"
        f"{notes}\n"
        "</DERS_NOTU>"
    )


def run_quiz_step(
    client: GeminiClient,
    notes: str,
    prompt_version: str,
    retry_on_ascii_turkish: bool = False,
) -> Tuple[QuizGenerationLLM, str, float, Optional[str]]:
    system_prompt = load_prompt("quiz", prompt_version)
    user_prompt = build_quiz_user_prompt(notes)
    llm_quiz, raw_text, elapsed = client.generate_structured(system_prompt, user_prompt, QuizGenerationLLM)

    turkish_warning: Optional[str] = None
    if llm_quiz.is_valid_notes:
        tq = analyze_turkish_diacritics(collect_quiz_text(llm_quiz.model_dump()))
        if tq["is_full_ascii"] and retry_on_ascii_turkish:
            retry_prompt = (
                user_prompt
                + "\n\n<DUZELTME_NOTU>\n"
                + "Önceki çıktıda Türkçe özel harfler (ç, ğ, ı, İ, ö, ş, ü) kullanılmadı ve metin ASCII Türkçe üretildi. "
                + "Lütfen tüm soruları, seçenekleri, konu başlıklarını ve beklenen cevapları eksiksiz Türkçe karakterlerle yeniden üret.\n"
                + "</DUZELTME_NOTU>"
            )
            llm_quiz, raw_text, retry_elapsed = client.generate_structured(
                system_prompt, retry_prompt, QuizGenerationLLM
            )
            elapsed = round(elapsed + retry_elapsed, 2)
            tq = analyze_turkish_diacritics(collect_quiz_text(llm_quiz.model_dump()))

        if tq["is_full_ascii"]:
            turkish_warning = (
                "Uyarı: Model bu quizde bazı Türkçe karakterleri (ç, ğ, ı, ö, ş, ü) eksik üretti. "
                "Sorular aşağıda gösteriliyor; istersen yeni bir quiz oluşturabilirsin."
            )

    return llm_quiz, raw_text, elapsed, turkish_warning


def grade_mcq_deterministically(
    questions: List[QuizQuestionLLM],
    answers_by_id: Dict[int, str],
) -> Dict[int, Dict]:
    """Çoktan seçmeli soruları deterministik olarak Python koduyla puanlar."""
    results: Dict[int, Dict] = {}
    for q in questions:
        if q.type != "mcq":
            continue
        raw_ans = (answers_by_id.get(q.id, "") or "").strip().upper()
        correct = (q.correct_option or "").strip().upper()
        if not raw_ans:
            status = "bos"
            score = 0
        elif raw_ans == correct:
            status = "dogru"
            score = 100
        else:
            status = "yanlis"
            score = 0

        # Resolve human-readable option text
        opt_map = {opt.key.upper(): opt.text for opt in (q.options or [])}
        correct_text = f"{correct}) {opt_map.get(correct, q.expected_answer)}" if correct else q.expected_answer
        student_text = f"{raw_ans}) {opt_map[raw_ans]}" if raw_ans in opt_map else (raw_ans or "(Boş bırakıldı)")

        results[q.id] = {
            "question": q,
            "score": score,
            "status": status,
            "student_answer": student_text,
            "correct_answer": correct_text,
        }
    return results


def build_evaluate_user_prompt(
    notes: str,
    questions: List[QuizQuestionLLM],
    mcq_results: Dict[int, Dict],
    answers_by_id: Dict[int, str],
) -> str:
    mcq_lines = []
    open_lines = []

    for q in questions:
        if q.type == "mcq":
            r = mcq_results[q.id]
            mcq_lines.append(
                f"- Soru ID: {q.id} | Konu: {q.topic}\n"
                f"  Soru: {q.question}\n"
                f"  Doğru Cevap: {r['correct_answer']}\n"
                f"  Öğrenci Seçimi: {r['student_answer']}\n"
                f"  Kodla Hesaplanan Sonuç: {r['status']} ({r['score']}/100)"
            )
        else:
            ans = (answers_by_id.get(q.id, "") or "").strip()
            ans_display = ans if ans else "(Boş bırakıldı)"
            open_lines.append(
                f"- Soru ID: {q.id} | Konu: {q.topic}\n"
                f"  Soru: {q.question}\n"
                f"  Beklenen Cevap Anahtarı: {q.expected_answer}\n"
                f"  Öğrenci Cevabı: {ans_display}"
            )

    mcq_block = "\n".join(mcq_lines) if mcq_lines else "(Yok)"
    open_block = "\n".join(open_lines) if open_lines else "(Yok)"

    return (
        "Aşağıdaki ders notu, kodla puanlanmış çoktan seçmeli sonuçları ve öğrencinin açık uçlu cevaplarını "
        "değerlendirip sistem yönergelerine göre JSON çıktısı üret.\n\n"
        "<DERS_NOTU>\n"
        f"{notes}\n"
        "</DERS_NOTU>\n\n"
        "<COKTAN_SECMELI_SONUCLARI>\n"
        f"{mcq_block}\n"
        "</COKTAN_SECMELI_SONUCLARI>\n\n"
        "<OGRENCI_CEVAPLARI>\n"
        f"{open_block}\n"
        "</OGRENCI_CEVAPLARI>"
    )


def run_evaluate_step(
    client: GeminiClient,
    notes: str,
    questions: List[QuizQuestionLLM],
    answers: List[StudentAnswer],
    prompt_version: str,
    quiz_id: str = "",
) -> Tuple[EvaluateResponse, EvaluationLLM, str, float]:
    answers_by_id = {a.question_id: (a.answer or "").strip() for a in answers}
    mcq_results = grade_mcq_deterministically(questions, answers_by_id)

    system_prompt = load_prompt("evaluate", prompt_version)
    user_prompt = build_evaluate_user_prompt(notes, questions, mcq_results, answers_by_id)
    llm_eval, raw_text, elapsed = client.generate_structured(system_prompt, user_prompt, EvaluationLLM)

    open_map = {item.question_id: item for item in llm_eval.open_ended_evaluations}
    mcq_fb_map = {item.question_id: item.feedback for item in llm_eval.mcq_feedbacks}

    combined: List[QuestionEvaluationResult] = []
    mcq_scores: List[int] = []
    open_scores: List[int] = []

    for q in questions:
        if q.type == "mcq":
            r = mcq_results[q.id]
            mcq_scores.append(r["score"])
            fb = mcq_fb_map.get(q.id) or (
                "Doğru seçenek seçildi." if r["score"] == 100 else f"Doğru cevap: {r['correct_answer']}."
            )
            combined.append(
                QuestionEvaluationResult(
                    question_id=q.id,
                    type="mcq",
                    topic=q.topic,
                    question=q.question,
                    student_answer=r["student_answer"],
                    correct_answer=r["correct_answer"],
                    score=r["score"],
                    status=r["status"],
                    graded_by="code",
                    feedback=fb,
                )
            )
        else:
            raw_ans = answers_by_id.get(q.id, "")
            g = open_map.get(q.id)
            if g is not None:
                score = max(0, min(100, int(g.score)))
                status = g.status
                feedback = g.feedback
            else:
                score = 0
                status = "bos" if not raw_ans else "yanlis"
                feedback = "Bu soru için model değerlendirmesi alınamadı."
            open_scores.append(score)
            combined.append(
                QuestionEvaluationResult(
                    question_id=q.id,
                    type="open_ended",
                    topic=q.topic,
                    question=q.question,
                    student_answer=raw_ans if raw_ans else "(Boş bırakıldı)",
                    correct_answer=q.expected_answer,
                    score=score,
                    status=status,
                    graded_by="llm",
                    feedback=feedback,
                )
            )

    all_scores = [item.score for item in combined]
    overall_score = round(sum(all_scores) / len(all_scores)) if all_scores else 0
    mcq_avg = round(sum(mcq_scores) / len(mcq_scores)) if mcq_scores else 0
    open_avg = round(sum(open_scores) / len(open_scores)) if open_scores else 0

    response = EvaluateResponse(
        quiz_id=quiz_id,
        overall_score=overall_score,
        mcq_score=mcq_avg,
        open_ended_score=open_avg,
        coach_summary=llm_eval.coach_summary,
        evaluations=combined,
        weak_topics=llm_eval.weak_topics,
        prompt_version=prompt_version,
    )
    return response, llm_eval, raw_text, elapsed


def compute_plan_window(
    exam_date_str: str,
    daily_hours: float,
    reference_date: Optional[date] = None,
) -> Dict:
    """Sınava kalan günü, 14 günlük plan ufkunu ve günlük dakika sınırını kodla hesaplar."""
    try:
        exam_date = date.fromisoformat(exam_date_str.strip())
    except ValueError:
        raise PipelineValidationError("Geçersiz sınav tarihi biçimi. Geçerli bir tarih seç (YYYY-AA-GG).")

    today = reference_date or date.today()
    days_until_exam = (exam_date - today).days
    if days_until_exam <= 0:
        raise PipelineValidationError(
            "Sınav tarihi bugünden sonraki bir tarih olmalıdır. Geçmiş veya bugünkü tarih için çalışma planı oluşturulamaz."
        )

    if daily_hours < 0.5 or daily_hours > 12:
        raise PipelineValidationError("Günlük müsait çalışma saati 0.5 ile 12 saat arasında olmalıdır.")

    planned_days = min(days_until_exam, MAX_PLAN_DAYS)
    remaining_days_after_plan = max(0, days_until_exam - MAX_PLAN_DAYS)
    daily_max_minutes = int(round(daily_hours * 60))
    total_available_minutes = planned_days * daily_max_minutes

    day_labels = [
        f"Gün {idx} ({_format_tr_date(today + timedelta(days=idx))})"
        for idx in range(1, planned_days + 1)
    ]

    return {
        "today": today.isoformat(),
        "exam_date": exam_date.isoformat(),
        "days_until_exam": days_until_exam,
        "planned_days": planned_days,
        "remaining_days_after_plan": remaining_days_after_plan,
        "daily_hours": daily_hours,
        "daily_max_minutes": daily_max_minutes,
        "total_available_minutes": total_available_minutes,
        "day_labels": day_labels,
    }


def build_plan_user_prompt(
    weak_topics: List[WeakTopic],
    window: Dict,
    overall_score: int,
) -> str:
    if weak_topics:
        topics_text = "\n".join(
            f"- {w.topic} (Öncelik: {w.priority}) — {w.reason}" for w in weak_topics
        )
    else:
        topics_text = "- Belirgin eksik konu tespit edilmedi; sınav öncesi pekiştirme ve deneme tekrarları planlanabilir."

    labels_text = ", ".join(window["day_labels"])

    return (
        "Aşağıdaki kodla hesaplanmış süre kısıtlarına ve eksik konulara göre çalışma planı JSON'ı üret.\n\n"
        "<PLAN_KISITLARI>\n"
        f"- Bugünün tarihi: {window['today']}\n"
        f"- Sınav tarihi: {window['exam_date']}\n"
        f"- Sınava kalan toplam gün (kodla hesaplandı): {window['days_until_exam']} gün\n"
        f"- Ayrıntılı planlanacak gün sayısı (en fazla 14 gün, kodla hesaplandı): {window['planned_days']} gün\n"
        f"- 14 günden sonra kalan ek gün sayısı: {window['remaining_days_after_plan']} gün\n"
        f"- Günlük maksimum müsait süre: {window['daily_hours']} saat ({window['daily_max_minutes']} dakika)\n"
        f"- Plan dönemi toplam müsait süre: {window['total_available_minutes']} dakika\n"
        f"- Kullanılacak gün etiketleri: {labels_text}\n"
        f"- Öğrencinin quiz genel puanı: {overall_score}/100\n"
        "</PLAN_KISITLARI>\n\n"
        "<EKSIK_KONULAR>\n"
        f"{topics_text}\n"
        "</EKSIK_KONULAR>"
    )


def validate_plan_day_structure(
    llm_plan: StudyPlanLLM,
    planned_days: int,
) -> Tuple[bool, List[str]]:
    """daily_plan uzunluğunun planned_days ile eşleştiğini, gün numaralarının 1..planned_days eksiksiz ve tekrarsız olduğunu kontrol eder."""
    issues: List[str] = []
    days = llm_plan.daily_plan or []

    if len(days) != planned_days:
        issues.append(f"Beklenen gün sayısı {planned_days}, modelin ürettiği gün sayısı {len(days)}.")

    day_nums = [d.day for d in days]
    expected_nums = list(range(1, planned_days + 1))
    if len(set(day_nums)) != len(day_nums):
        issues.append(f"Gün numaralarında tekrar var: {day_nums}.")
    elif day_nums != expected_nums:
        issues.append(f"Gün numaraları 1..{planned_days} arasında eksiksiz ve sıralı değil: {day_nums}.")

    empty_days = [d.day for d in days if not d.sessions]
    if empty_days:
        issues.append(f"Oturum içermeyen günler var: {empty_days}.")

    return len(issues) == 0, issues


def validate_and_normalize_plan_durations(
    llm_plan: StudyPlanLLM,
    daily_max_minutes: int,
    planned_days: int,
    adjust_overflow: bool = True,
) -> Tuple[List[DailyPlanValidated], bool, List[str], Optional[str]]:
    """Plandaki her günün toplam süresinin günlük müsait saati aşmadığını kodla kontrol eder."""
    violations: List[str] = []
    validated_days: List[DailyPlanValidated] = []
    adjusted = False

    for day_item in llm_plan.daily_plan[:planned_days]:
        raw_total = sum(s.duration_minutes for s in day_item.sessions)
        sessions = list(day_item.sessions)

        if raw_total > daily_max_minutes:
            violations.append(
                f"Gün {day_item.day} ({day_item.date_label}): model {raw_total} dk önerdi, sınır {daily_max_minutes} dk."
            )
            if adjust_overflow and raw_total > 0:
                adjusted = True
                trimmed: List[StudySession] = []
                remaining = daily_max_minutes
                for s in sessions:
                    if remaining <= 0:
                        break
                    dur = min(s.duration_minutes, remaining)
                    if dur >= 10:
                        trimmed.append(
                            StudySession(topic=s.topic, duration_minutes=dur, task=s.task)
                        )
                        remaining -= dur
                sessions = trimmed

        final_total = sum(s.duration_minutes for s in sessions)
        validated_days.append(
            DailyPlanValidated(
                day=day_item.day,
                date_label=day_item.date_label,
                total_minutes=final_total,
                sessions=sessions,
            )
        )

    passed = len(violations) == 0
    note = (
        f"Modelin günlük {daily_max_minutes} dakikalık sınırı aşan bazı oturumları uygulama tarafından sınırı aşmayacak şekilde otomatik kırpıldı."
        if adjusted
        else None
    )
    return validated_days, passed, violations, note


def run_plan_step(
    client: GeminiClient,
    weak_topics: List[WeakTopic],
    exam_date_str: str,
    daily_hours: float,
    overall_score: int,
    prompt_version: str,
    reference_date: Optional[date] = None,
    adjust_overflow: bool = True,
    retry_on_incomplete_days: bool = False,
) -> Tuple[PlanResponse, StudyPlanLLM, str, float]:
    window = compute_plan_window(exam_date_str, daily_hours, reference_date=reference_date)
    system_prompt = load_prompt("plan", prompt_version)
    user_prompt = build_plan_user_prompt(weak_topics, window, overall_score)
    llm_plan, raw_text, elapsed = client.generate_structured(system_prompt, user_prompt, StudyPlanLLM)

    day_ok, day_issues = validate_plan_day_structure(llm_plan, window["planned_days"])
    if retry_on_incomplete_days and not day_ok:
        retry_prompt = (
            user_prompt
            + "\n\n<DUZELTME_NOTU>\n"
            + f"Önceki çıktıda gün yapısı eksik veya hatalıydı ({' '.join(day_issues)}). "
            + f"Lütfen daily_plan listesini tam olarak {window['planned_days']} gün (day: 1..{window['planned_days']}, "
            + "eksiksiz, tekrarsız ve her günde en az 1 oturum) olacak şekilde yeniden üret.\n"
            + "</DUZELTME_NOTU>"
        )
        llm_plan, raw_text, retry_elapsed = client.generate_structured(system_prompt, retry_prompt, StudyPlanLLM)
        elapsed = round(elapsed + retry_elapsed, 2)
        day_ok, day_issues = validate_plan_day_structure(llm_plan, window["planned_days"])

    day_warning = None
    if not day_ok:
        day_warning = (
            f"Uyarı: Plan {window['planned_days']} gün olarak istenmesine rağmen model çıktısında gün yapısı eksik veya tutarsız kaldı "
            f"({'; '.join(day_issues)}). Mevcut plan aşağıda gösteriliyor."
        )

    validated_days, duration_ok, violations, adj_note = validate_and_normalize_plan_durations(
        llm_plan,
        daily_max_minutes=window["daily_max_minutes"],
        planned_days=window["planned_days"],
        adjust_overflow=adjust_overflow,
    )

    response = PlanResponse(
        days_until_exam=window["days_until_exam"],
        planned_days=window["planned_days"],
        remaining_days_after_plan=window["remaining_days_after_plan"],
        daily_max_minutes=window["daily_max_minutes"],
        is_realistic=llm_plan.is_realistic,
        feasibility_warning=llm_plan.feasibility_warning,
        duration_check_passed=duration_ok,
        duration_violations=violations,
        duration_adjusted_note=adj_note,
        day_count_check_passed=day_ok,
        day_count_issues=day_issues,
        day_count_warning=day_warning,
        daily_plan=validated_days,
        remaining_period_note=llm_plan.remaining_period_note,
        motivation_note=llm_plan.motivation_note,
        prompt_version=prompt_version,
    )
    return response, llm_plan, raw_text, elapsed
