"""API anahtarı gerektirmeyen deterministik iş mantığı birim testleri."""

import sys
import unittest
from datetime import date
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.note_parser import NoteParseError, extract_text_from_upload, validate_note_text
from app.pipeline import (
    PipelineValidationError,
    compute_plan_window,
    grade_mcq_deterministically,
    validate_and_normalize_plan_durations,
)
from app.schemas import DailyPlanItem, QuizOption, QuizQuestionLLM, StudyPlanLLM, StudySession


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


if __name__ == "__main__":
    unittest.main()
