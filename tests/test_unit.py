"""API anahtarı gerektirmeyen deterministik iş mantığı birim testleri."""

import sys
import unittest
from datetime import date
from pathlib import Path
import httpx
from google.genai import errors as genai_errors
from pydantic import ValidationError

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.llm_client import GeminiClient
from app.note_parser import NoteParseError, extract_text_from_upload, validate_note_text
from app.pipeline import (
    PipelineValidationError,
    compute_plan_window,
    grade_mcq_deterministically,
    run_plan_step,
    run_quiz_step,
    validate_and_normalize_plan_durations,
    validate_plan_day_structure,
)
from app.schemas import (
    DailyPlanItem,
    PlanRequest,
    QuizGenerationLLM,
    QuizOption,
    QuizQuestionLLM,
    StudyPlanLLM,
    StudySession,
    WeakTopic,
)
from app.text_quality import analyze_turkish_diacritics


class MockStructuredClient:
    """Yalnızca birim testleri için kullanılan sahte (mock) LLM istemcisi."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.call_count = 0

    def generate_structured(self, system_prompt, user_prompt, schema_cls):
        self.call_count += 1
        item = self._responses[min(self.call_count - 1, len(self._responses) - 1)]
        return item, item.model_dump_json(), 0.1


class DeterministicLogicTests(unittest.TestCase):
    def test_mcq_grading(self):
        qs = [
            QuizQuestionLLM(
                id=1,
                type="mcq",
                topic="Kapsülleme",
                question="Test 1?",
                options=[
                    QuizOption(key="A", text="Doğru"),
                    QuizOption(key="B", text="Yanlış"),
                    QuizOption(key="C", text="Diğer"),
                    QuizOption(key="D", text="Son"),
                ],
                correct_option="A",
                expected_answer="A doğru",
            ),
            QuizQuestionLLM(
                id=2,
                type="mcq",
                topic="Kalıtım",
                question="Test 2?",
                options=[
                    QuizOption(key="A", text="A"),
                    QuizOption(key="B", text="B"),
                    QuizOption(key="C", text="C"),
                    QuizOption(key="D", text="D"),
                ],
                correct_option="B",
                expected_answer="B doğru",
            ),
            QuizQuestionLLM(
                id=3,
                type="mcq",
                topic="OOP",
                question="Test 3?",
                options=[
                    QuizOption(key="A", text="A"),
                    QuizOption(key="B", text="B"),
                    QuizOption(key="C", text="C"),
                    QuizOption(key="D", text="D"),
                ],
                correct_option="C",
                expected_answer="C doğru",
            ),
        ]
        res = grade_mcq_deterministically(qs, {1: "a", 2: "D", 3: ""})
        self.assertEqual(res[1]["score"], 100)
        self.assertEqual(res[1]["status"], "dogru")
        self.assertEqual(res[2]["score"], 0)
        self.assertEqual(res[2]["status"], "yanlis")
        self.assertEqual(res[3]["score"], 0)
        self.assertEqual(res[3]["status"], "bos")

    def test_plan_window_past_date_rejected(self):
        with self.assertRaises(PipelineValidationError):
            compute_plan_window("2026-12-22", 2.0, reference_date=date(2026, 12, 23))
        with self.assertRaises(PipelineValidationError):
            compute_plan_window("2026-12-23", 2.0, reference_date=date(2026, 12, 23))

    def test_plan_window_14_day_cap(self):
        w = compute_plan_window("2027-01-12", 2.5, reference_date=date(2026, 12, 23))
        self.assertEqual(w["days_until_exam"], 20)
        self.assertEqual(w["planned_days"], 14)
        self.assertEqual(w["remaining_days_after_plan"], 6)
        self.assertEqual(w["daily_max_minutes"], 150)

    def test_duration_overflow_detection_and_clamp(self):
        llm_plan = StudyPlanLLM(
            is_realistic=True,
            feasibility_warning=None,
            daily_plan=[
                DailyPlanItem(
                    day=1,
                    date_label="Gün 1",
                    sessions=[
                        StudySession(topic="T1", duration_minutes=60, task="Oku"),
                        StudySession(topic="T2", duration_minutes=40, task="Çöz"),
                    ],
                )
            ],
            remaining_period_note=None,
            motivation_note="Başarılar!",
        )
        days, ok, violations, note = validate_and_normalize_plan_durations(
            llm_plan, daily_max_minutes=60, planned_days=1, adjust_overflow=True
        )
        self.assertFalse(ok)
        self.assertEqual(len(violations), 1)
        self.assertIsNotNone(note)
        self.assertEqual(days[0].total_minutes, 60)

    def test_note_length_and_invalid_upload(self):
        with self.assertRaises(NoteParseError):
            validate_note_text("kısa")
        with self.assertRaises(NoteParseError):
            validate_note_text("x" * 16000)
        with self.assertRaises(NoteParseError):
            extract_text_from_upload("not.docx", b"hello")
        with self.assertRaises(NoteParseError):
            extract_text_from_upload("bos.pdf", b"%PDF-1.4 invalid")

    def test_plan_day_structure_validation(self):
        def _make_plan(day_nums, empty_day=None):
            return StudyPlanLLM(
                is_realistic=True,
                feasibility_warning=None,
                daily_plan=[
                    DailyPlanItem(
                        day=d,
                        date_label=f"Gün {d}",
                        sessions=[] if d == empty_day else [StudySession(topic="Konu", duration_minutes=30, task="Özet")],
                    )
                    for d in day_nums
                ],
                remaining_period_note=None,
                motivation_note="Başarılar!",
            )

        ok, issues = validate_plan_day_structure(_make_plan([1, 2, 3]), planned_days=3)
        self.assertTrue(ok)
        self.assertEqual(issues, [])

        ok_missing, issues_missing = validate_plan_day_structure(_make_plan([1, 2]), planned_days=3)
        self.assertFalse(ok_missing)
        self.assertTrue(any("Beklenen gün sayısı 3" in i for i in issues_missing))

        ok_dup, issues_dup = validate_plan_day_structure(_make_plan([1, 2, 2]), planned_days=3)
        self.assertFalse(ok_dup)
        self.assertTrue(any("tekrar" in i for i in issues_dup))

        ok_start, issues_start = validate_plan_day_structure(_make_plan([2, 3, 4]), planned_days=3)
        self.assertFalse(ok_start)
        self.assertTrue(any("1..3" in i for i in issues_start))

        ok_empty, issues_empty = validate_plan_day_structure(_make_plan([1, 2], empty_day=2), planned_days=2)
        self.assertFalse(ok_empty)
        self.assertTrue(any("Oturum içermeyen" in i for i in issues_empty))

    def test_plan_retry_behavior_app_vs_test_mode(self):
        incomplete = StudyPlanLLM(
            is_realistic=True,
            feasibility_warning=None,
            daily_plan=[
                DailyPlanItem(
                    day=1,
                    date_label="Gün 1",
                    sessions=[StudySession(topic="T1", duration_minutes=30, task="Tekrar")],
                )
            ],
            remaining_period_note=None,
            motivation_note="Devam!",
        )
        complete = StudyPlanLLM(
            is_realistic=True,
            feasibility_warning=None,
            daily_plan=[
                DailyPlanItem(
                    day=d,
                    date_label=f"Gün {d}",
                    sessions=[StudySession(topic="T1", duration_minutes=30, task="Tekrar")],
                )
                for d in [1, 2, 3]
            ],
            remaining_period_note=None,
            motivation_note="Devam!",
        )
        weak = [WeakTopic(topic="T1", priority="yuksek", reason="Eksik")]

        # Uygulama modu (retry=True): ilk eksik, ikinci tam -> 2 çağrıda düzelir, uyarı yok
        mock_recover = MockStructuredClient([incomplete, complete])
        resp_ok, _, _, _ = run_plan_step(
            client=mock_recover,
            weak_topics=weak,
            exam_date_str="2026-12-26",
            daily_hours=2.0,
            overall_score=60,
            prompt_version="v3",
            reference_date=date(2026, 12, 23),
            retry_on_incomplete_days=True,
        )
        self.assertEqual(mock_recover.call_count, 2)
        self.assertTrue(resp_ok.day_count_check_passed)
        self.assertIsNone(resp_ok.day_count_warning)

        # Uygulama modu (retry=True): iki kez eksik -> Türkçe uyarı ile döner
        mock_still_bad = MockStructuredClient([incomplete, incomplete])
        resp_warn, _, _, _ = run_plan_step(
            client=mock_still_bad,
            weak_topics=weak,
            exam_date_str="2026-12-26",
            daily_hours=2.0,
            overall_score=60,
            prompt_version="v3",
            reference_date=date(2026, 12, 23),
            retry_on_incomplete_days=True,
        )
        self.assertEqual(mock_still_bad.call_count, 2)
        self.assertFalse(resp_warn.day_count_check_passed)
        self.assertIsNotNone(resp_warn.day_count_warning)

        # Test modu (retry=False): yeniden üretme yapmaz, ham hatayı gizlemez
        mock_test_mode = MockStructuredClient([incomplete, complete])
        resp_raw, _, _, _ = run_plan_step(
            client=mock_test_mode,
            weak_topics=weak,
            exam_date_str="2026-12-26",
            daily_hours=2.0,
            overall_score=60,
            prompt_version="v3",
            reference_date=date(2026, 12, 23),
            adjust_overflow=False,
            retry_on_incomplete_days=False,
        )
        self.assertEqual(mock_test_mode.call_count, 1)
        self.assertFalse(resp_raw.day_count_check_passed)

    def test_daily_hours_lower_bound_consistent(self):
        with self.assertRaises(ValidationError):
            PlanRequest(quiz_id="q1", exam_date="2026-12-30", daily_hours=0.4)
        valid_req = PlanRequest(quiz_id="q1", exam_date="2026-12-30", daily_hours=0.5)
        self.assertEqual(valid_req.daily_hours, 0.5)
        with self.assertRaises(PipelineValidationError):
            compute_plan_window("2026-12-30", 0.4, reference_date=date(2026, 12, 23))

    def test_turkish_diacritics_analysis_and_quiz_retry_guard(self):
        ascii_text = (
            "Bir ikili arama agacinda dugumlerin siralama ozelligi nasildir? "
            "Asagidakilerden hangisi hash tablolarinda carpismalari onlemek icin kullanilan dogru yontemdir?"
        )
        proper_text = (
            "Bir ikili arama ağacında düğümlerin sıralama özelliği nasıldır? "
            "Aşağıdakilerden hangisi hash tablolarında çarpışmaları önlemek için kullanılan doğru yöntemdir? "
            "(Binary Search Tree ve Linear Probing kavramlarını incele.)"
        )
        single_typo_text = proper_text + " Kendi cümlelerinle kısa bir özet hazirla."

        self.assertTrue(analyze_turkish_diacritics(ascii_text)["is_full_ascii"])
        self.assertEqual(analyze_turkish_diacritics(proper_text)["classification"], "clean")
        self.assertEqual(analyze_turkish_diacritics(single_typo_text)["classification"], "single_word_typo")

        ascii_quiz = QuizGenerationLLM(
            is_valid_notes=True,
            rejection_reason=None,
            detected_topics=["Ikili Arama Agaci", "Hash Tablolari"],
            questions=[
                QuizQuestionLLM(
                    id=1,
                    type="mcq",
                    topic="Ikili Arama Agaci",
                    question="Bir ikili arama agacinda dugumlerin siralama ozelligi asagidakilerden hangisidir?",
                    options=[
                        QuizOption(key="A", text="Sol alt agac daha kucuk degerleri icerir"),
                        QuizOption(key="B", text="Sag alt agac daha kucuk degerleri icerir"),
                        QuizOption(key="C", text="Dugumlerin siralamasi rastgele olusturulur"),
                        QuizOption(key="D", text="Yalnizca yaprak dugumler siralanir"),
                    ],
                    correct_option="A",
                    expected_answer="Sol alt agactaki dugumler dugumden kucuk, sag alt agactakiler buyuktur.",
                )
            ],
        )
        proper_quiz = QuizGenerationLLM(
            is_valid_notes=True,
            rejection_reason=None,
            detected_topics=["İkili Arama Ağacı", "Hash Tabloları"],
            questions=[
                QuizQuestionLLM(
                    id=1,
                    type="mcq",
                    topic="İkili Arama Ağacı",
                    question="Bir ikili arama ağacında düğümlerin sıralama özelliği aşağıdakilerden hangisidir?",
                    options=[
                        QuizOption(key="A", text="Sol alt ağaç daha küçük değerleri içerir"),
                        QuizOption(key="B", text="Sağ alt ağaç daha küçük değerleri içerir"),
                        QuizOption(key="C", text="Düğümlerin sıralaması rastgele oluşturulur"),
                        QuizOption(key="D", text="Yalnızca yaprak düğümler sıralanır"),
                    ],
                    correct_option="A",
                    expected_answer="Sol alt ağaçtaki düğümler düğümden küçük, sağ alt ağaçtakiler büyüktür.",
                )
            ],
        )

        # Uygulama modu: 1 kez yeniden üretip düzeltir
        mock_fix = MockStructuredClient([ascii_quiz, proper_quiz])
        _, _, _, warn_none = run_quiz_step(mock_fix, "Örnek ders notu metni", "v3", retry_on_ascii_turkish=True)
        self.assertEqual(mock_fix.call_count, 2)
        self.assertIsNone(warn_none)

        # Uygulama modu: 2. deneme de ASCII gelirse Türkçe uyarıyla döner
        mock_persist = MockStructuredClient([ascii_quiz, ascii_quiz])
        _, _, _, warn_tr = run_quiz_step(mock_persist, "Örnek ders notu metni", "v3", retry_on_ascii_turkish=True)
        self.assertEqual(mock_persist.call_count, 2)
        self.assertIsNotNone(warn_tr)

        # Test modu: yeniden üretmez, ilk ham çıktıyı ölçer
        mock_raw = MockStructuredClient([ascii_quiz, proper_quiz])
        q_raw, _, _, warn_raw = run_quiz_step(mock_raw, "Örnek ders notu metni", "v3", retry_on_ascii_turkish=False)
        self.assertEqual(mock_raw.call_count, 1)
        self.assertIn("agacinda", q_raw.questions[0].question)
        self.assertIsNotNone(warn_raw)

    def test_llm_error_mapping_by_status_code(self):
        # 404 mesajında "generateContent" geçse bile 429 değil model_not_found dönmelidir
        err_404 = genai_errors.ClientError(
            404,
            {"error": {"code": 404, "message": "models/bad-model is not found for generateContent", "status": "NOT_FOUND"}},
        )
        mapped_404 = GeminiClient._map_exception(err_404)
        self.assertEqual(mapped_404.error_code, "model_not_found")
        self.assertEqual(mapped_404.status_code, 502)
        self.assertFalse(mapped_404.retryable)

        # 429 rate limit
        err_429 = genai_errors.ClientError(
            429,
            {"error": {"code": 429, "message": "Resource has been exhausted", "status": "RESOURCE_EXHAUSTED"}},
        )
        mapped_429 = GeminiClient._map_exception(err_429)
        self.assertEqual(mapped_429.error_code, "rate_limit")
        self.assertEqual(mapped_429.status_code, 429)
        self.assertTrue(mapped_429.retryable)

        # 503 service unavailable
        err_503 = genai_errors.ServerError(
            503,
            {"error": {"code": 503, "message": "The service is currently unavailable", "status": "UNAVAILABLE"}},
        )
        mapped_503 = GeminiClient._map_exception(err_503)
        self.assertEqual(mapped_503.error_code, "service_unavailable")
        self.assertEqual(mapped_503.status_code, 503)
        self.assertTrue(mapped_503.retryable)

        # Geçersiz anahtar (400 API_KEY_INVALID ve 403 PERMISSION_DENIED)
        err_key_400 = genai_errors.ClientError(
            400,
            {"error": {"code": 400, "message": "API key not valid. Please pass a valid API key.", "status": "INVALID_ARGUMENT"}},
        )
        mapped_key = GeminiClient._map_exception(err_key_400)
        self.assertEqual(mapped_key.error_code, "auth_error")
        self.assertFalse(mapped_key.retryable)

        err_403 = genai_errors.ClientError(
            403,
            {"error": {"code": 403, "message": "Permission denied", "status": "PERMISSION_DENIED"}},
        )
        self.assertEqual(GeminiClient._map_exception(err_403).error_code, "auth_error")

        # Bağlantı hatası
        err_conn = httpx.ConnectError("Connection refused")
        mapped_conn = GeminiClient._map_exception(err_conn)
        self.assertEqual(mapped_conn.error_code, "connection_error")
        self.assertTrue(mapped_conn.retryable)


if __name__ == "__main__":
    unittest.main()
