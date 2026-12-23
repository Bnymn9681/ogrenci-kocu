"""
Kayıtlı v1, v2 ve v3 ham test çıktılarından ek kalite ölçütlerini ve
comparison_v1_v2_v3.md raporunu deterministik kodla hesaplar.

Kullanım:
  python tests/compute_quality_metrics.py
"""

import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.text_quality import (
    analyze_turkish_diacritics,
    collect_eval_text,
    collect_plan_text,
    collect_quiz_text,
)

RESULTS_DIR = ROOT_DIR / "tests" / "results"
RAW_DIR = RESULTS_DIR / "raw"
SCENARIOS_PATH = ROOT_DIR / "tests" / "scenarios.json"


def compute_version_quality(version: str) -> Dict[str, Any]:
    v_dir = RAW_DIR / version
    files = sorted(v_dir.glob("*.json")) if v_dir.exists() else []
    scenarios = {s["id"]: s for s in json.loads(SCENARIOS_PATH.read_text(encoding="utf-8"))}

    total_sessions = 0
    over_60_sessions = 0
    s06_q4_scores: List[int] = []
    s06_q5_scores: List[int] = []
    s07_topic_counts: List[int] = []
    plan_runs_total = 0
    plan_day_exact_ok = 0
    plan_day_structure_ok = 0
    s02_day_counts: List[int] = []
    mixed_pronouns = 0

    total_steps_scanned = 0
    full_ascii_steps: List[Dict[str, Any]] = []
    single_word_typo_steps: List[Dict[str, Any]] = []
    mcq_correct_dist: Counter = Counter()

    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d.get("completed"):
            continue
        sid = d["scenario_id"]
        run_idx = d["run_index"]
        st = d.get("steps", {})
        sc = scenarios.get(sid, {})

        # Quiz metni + MCQ doğru şık dağılımı
        if "quiz" in st and st["quiz"].get("parsed"):
            parsed_quiz = st["quiz"]["parsed"]
            for q in parsed_quiz.get("questions") or []:
                if q.get("type") == "mcq" and q.get("correct_option"):
                    mcq_correct_dist[q["correct_option"]] += 1

            total_steps_scanned += 1
            tq = analyze_turkish_diacritics(collect_quiz_text(parsed_quiz))
            if tq["is_full_ascii"]:
                full_ascii_steps.append(
                    {
                        "scenario_id": sid,
                        "run": run_idx,
                        "step": "quiz",
                        "tr_char_count": tq["tr_char_count"],
                        "char_count": tq["char_count"],
                        "ascii_hit_count": tq["ascii_hit_count"],
                        "sample_words": tq["ascii_hits"][:8],
                    }
                )
            elif tq["has_single_word_typo"]:
                single_word_typo_steps.append(
                    {
                        "scenario_id": sid,
                        "run": run_idx,
                        "step": "quiz",
                        "words": tq["ascii_hits"],
                    }
                )

        # Değerlendirme metni
        if "evaluate" in st and st["evaluate"].get("response"):
            ev = st["evaluate"]["response"]
            total_steps_scanned += 1
            tq = analyze_turkish_diacritics(collect_eval_text(ev))
            if tq["is_full_ascii"]:
                full_ascii_steps.append(
                    {
                        "scenario_id": sid,
                        "run": run_idx,
                        "step": "evaluate",
                        "tr_char_count": tq["tr_char_count"],
                        "char_count": tq["char_count"],
                        "ascii_hit_count": tq["ascii_hit_count"],
                        "sample_words": tq["ascii_hits"][:8],
                    }
                )
            elif tq["has_single_word_typo"]:
                single_word_typo_steps.append(
                    {
                        "scenario_id": sid,
                        "run": run_idx,
                        "step": "evaluate",
                        "words": tq["ascii_hits"],
                    }
                )

            if sid == "s06_partial_answers":
                for item in ev.get("evaluations", []):
                    if item["type"] == "open_ended" and item["question_id"] == 4:
                        s06_q4_scores.append(int(item["score"]))
                    elif item["type"] == "open_ended" and item["question_id"] == 5:
                        s06_q5_scores.append(int(item["score"]))

            txt = (
                ev.get("coach_summary", "")
                + " "
                + " ".join(e.get("feedback", "") for e in ev.get("evaluations", []))
            ).lower()
            has_siz = any(w in txt for w in ["siniz", "sınız", "sunuz", "sünüz", "iniz ", "ınız ", "unuz "])
            has_sen = any(
                w in txt
                for w in [
                    "sin.", "sın.", "sun.", "sün.", "bıraktın", "alamadın",
                    "çalışman", "belirtmişsin", "vermişsin",
                ]
            )
            if has_siz and has_sen:
                mixed_pronouns += 1

        # Plan metni
        if "plan" in st and st["plan"].get("response"):
            plan_runs_total += 1
            pl = st["plan"]["response"]
            total_steps_scanned += 1
            tq = analyze_turkish_diacritics(collect_plan_text(pl))
            if tq["is_full_ascii"]:
                full_ascii_steps.append(
                    {
                        "scenario_id": sid,
                        "run": run_idx,
                        "step": "plan",
                        "tr_char_count": tq["tr_char_count"],
                        "char_count": tq["char_count"],
                        "ascii_hit_count": tq["ascii_hit_count"],
                        "sample_words": tq["ascii_hits"][:8],
                    }
                )
            elif tq["has_single_word_typo"]:
                single_word_typo_steps.append(
                    {
                        "scenario_id": sid,
                        "run": run_idx,
                        "step": "plan",
                        "words": tq["ascii_hits"],
                    }
                )

            cfg = sc.get("plan_config", {})
            expected_days = min(cfg.get("days_ahead", len(pl.get("daily_plan", []))), 14)
            days = pl.get("daily_plan", [])

            if len(days) == expected_days:
                plan_day_exact_ok += 1

            day_nums = [item["day"] for item in days]
            has_all_sessions = all(len(item.get("sessions", [])) >= 1 for item in days)
            if day_nums == list(range(1, expected_days + 1)) and has_all_sessions:
                plan_day_structure_ok += 1

            if sid == "s02_normal_en_ds":
                s02_day_counts.append(len(days))

            if sid == "s07_unrealistic_plan" and days:
                s07_topic_counts.append(len({s["topic"] for s in days[0].get("sessions", [])}))

            for day in days:
                for sess in day.get("sessions", []):
                    total_sessions += 1
                    if int(sess.get("duration_minutes", 0)) > 60:
                        over_60_sessions += 1

    over_60_pct = round((over_60_sessions / total_sessions) * 100, 1) if total_sessions else 0.0
    plan_day_exact_pct = round((plan_day_exact_ok / plan_runs_total) * 100, 1) if plan_runs_total else 0.0
    plan_day_struct_pct = round((plan_day_structure_ok / plan_runs_total) * 100, 1) if plan_runs_total else 0.0

    return {
        "version": version,
        "total_steps_scanned": total_steps_scanned,
        "over_60_sessions": over_60_sessions,
        "total_sessions": total_sessions,
        "over_60_sessions_pct": over_60_pct,
        "s06_q4_scores": s06_q4_scores,
        "s06_q4_range": (max(s06_q4_scores) - min(s06_q4_scores)) if len(s06_q4_scores) > 1 else 0,
        "s06_q5_scores": s06_q5_scores,
        "s06_q5_range": (max(s06_q5_scores) - min(s06_q5_scores)) if len(s06_q5_scores) > 1 else 0,
        "s07_topic_counts": s07_topic_counts,
        "plan_runs_total": plan_runs_total,
        "plan_day_exact_ok": plan_day_exact_ok,
        "plan_day_exact_pct": plan_day_exact_pct,
        "plan_day_structure_ok": plan_day_structure_ok,
        "plan_day_structure_pct": plan_day_struct_pct,
        "s02_day_counts": s02_day_counts,
        "full_ascii_count": len(full_ascii_steps),
        "full_ascii_steps": full_ascii_steps,
        "single_word_typo_count": len(single_word_typo_steps),
        "single_word_typo_steps": single_word_typo_steps,
        "mixed_pronouns": mixed_pronouns,
        "mcq_correct_option_dist": {k: mcq_correct_dist.get(k, 0) for k in ("A", "B", "C", "D")},
    }


def _fmt_tr_num(val: float) -> str:
    return str(val).replace(".", ",")


def _fmt_ascii_list(items: List[Dict[str, Any]], single_word: bool = False) -> str:
    if not items:
        return "0"
    details = []
    for it in items:
        if single_word:
            w = ", ".join(it["words"])
            details.append(f"{it['scenario_id']} r{it['run']} [{it['step']}: {w}]")
        else:
            details.append(f"{it['scenario_id']} r{it['run']} [{it['step']}]")
    return f"{len(items)} ({'; '.join(details)})"


def generate_v1_v2_v3_report() -> Path:
    versions = ["v1", "v2", "v3"]
    summaries: Dict[str, Dict[str, Any]] = {}
    qualities: Dict[str, Dict[str, Any]] = {}

    for v in versions:
        sp = RESULTS_DIR / f"{v}_summary.json"
        if not sp.exists():
            raise FileNotFoundError(f"Özet dosyası bulunamadı: {sp}")
        summaries[v] = json.loads(sp.read_text(encoding="utf-8"))
        qualities[v] = compute_version_quality(v)

    (RESULTS_DIR / "quality_metrics_v1_v2_v3.json").write_text(
        json.dumps(qualities, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    s1, s2, s3 = summaries["v1"], summaries["v2"], summaries["v3"]
    q1, q2, q3 = qualities["v1"], qualities["v2"], qualities["v3"]

    lines = [
        "# v1 vs v2 vs v3 Otomatik Test ve Ek Kalite Karşılaştırması",
        "",
        f"- **Model:** `{s3['model']}`",
        f"- **Thinking Level:** `{s3['thinking_level']}`",
        f"- **Hesaplama Scripti:** `tests/compute_quality_metrics.py` (tüm quiz, değerlendirme ve plan metinleri taranmıştır)",
        f"- **Oluşturulma:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## 1. Genel Özet (Kodla Ölçülen Geçti/Kaldı Kuralları)",
        "",
        "| Ölçüt | v1 | v2 | v3 |",
        "| :--- | :---: | :---: | :---: |",
        f"| Tam başarılı koşum | {s1['total_passed_runs']}/{s1['total_runs']} (%{_fmt_tr_num(s1['run_pass_rate_pct'])}) | {s2['total_passed_runs']}/{s2['total_runs']} (%{_fmt_tr_num(s2['run_pass_rate_pct'])}) | {s3['total_passed_runs']}/{s3['total_runs']} (%{_fmt_tr_num(s3['run_pass_rate_pct'])}) |",
        f"| Toplam kural geçme oranı | {s1['total_checks_passed']}/{s1['total_checks']} (%{_fmt_tr_num(s1['check_pass_rate_pct'])}) | {s2['total_checks_passed']}/{s2['total_checks']} (%{_fmt_tr_num(s2['check_pass_rate_pct'])}) | {s3['total_checks_passed']}/{s3['total_checks']} (%{_fmt_tr_num(s3['check_pass_rate_pct'])}) |",
        f"| Ortalama adım yanıt süresi | {_fmt_tr_num(s1['avg_step_latency_sec'])} sn | {_fmt_tr_num(s2['avg_step_latency_sec'])} sn | {_fmt_tr_num(s3['avg_step_latency_sec'])} sn |",
        "",
        "## 2. Senaryo Bazlı Geçti/Kaldı Sonuçları (3 Tekrar)",
        "",
        "| Senaryo | v1 | v2 | v3 |",
        "| :--- | :---: | :---: | :---: |",
    ]

    v2_map = {x["scenario_id"]: x for x in s2["scenarios"]}
    v3_map = {x["scenario_id"]: x for x in s3["scenarios"]}

    def _fmt_sc(sc: Dict[str, Any]) -> str:
        base = f"{sc['runs_passed_all_checks']}/{sc['runs_executed']} (%{_fmt_tr_num(sc['pass_rate_pct'])})"
        fails = sc.get("failed_checks", {})
        if fails:
            f_txt = ", ".join(f"{k}({v})" for k, v in fails.items())
            return f"{base} — {f_txt}"
        return base

    for sc1 in s1["scenarios"]:
        sid = sc1["scenario_id"]
        lines.append(
            f"| `{sid}` ({sc1['title']}) | {_fmt_sc(sc1)} | {_fmt_sc(v2_map[sid])} | {_fmt_sc(v3_map[sid])} |"
        )

    def _fmt_dist(d: Dict[str, int]) -> str:
        return f"A:{d['A']}, B:{d['B']}, C:{d['C']}, D:{d['D']}"

    lines.extend(
        [
            "",
            "## 3. Ek Kalite Ölçütleri (Kayıtlı Ham Çıktılardan Kodla Hesaplandı)",
            "",
            "> **Yöntem notu:** Aşağıdaki ek kalite ölçütleri v1 çıktıları incelendikten sonra tanımlanmış olup, her üç sürümün değiştirilmemiş ham çıktı dosyalarından (quiz, değerlendirme ve plan adımlarının tamamı; sürüm başına 54 adım çıktısı) `tests/compute_quality_metrics.py` ile hesaplanmıştır. İngilizce teknik terimler Türkçe karakter hatası sayılmamıştır.",
            "",
            "| Ek Kalite Ölçütü | v1 | v2 | v3 |",
            "| :--- | :---: | :---: | :---: |",
            f"| 60 dakikayı aşan oturum oranı (`>60 dk`) | {q1['over_60_sessions']}/{q1['total_sessions']} (%{_fmt_tr_num(q1['over_60_sessions_pct'])}) | {q2['over_60_sessions']}/{q2['total_sessions']} (%{_fmt_tr_num(q2['over_60_sessions_pct'])}) | {q3['over_60_sessions']}/{q3['total_sessions']} (%{_fmt_tr_num(q3['over_60_sessions_pct'])}) |",
            f"| `s06` Q4 puanları ve aralığı (sabit soru) | {q1['s06_q4_scores']} (aralık {q1['s06_q4_range']}) | {q2['s06_q4_scores']} (aralık {q2['s06_q4_range']}) | {q3['s06_q4_scores']} (aralık {q3['s06_q4_range']}) |",
            f"| `s06` Q5 puanları ve aralığı (sabit soru) | {q1['s06_q5_scores']} (aralık {q1['s06_q5_range']}) | {q2['s06_q5_scores']} (aralık {q2['s06_q5_range']}) | {q3['s06_q5_scores']} (aralık {q3['s06_q5_range']}) |",
            f"| `s07` acil planda (60 dk) kapsanan konu sayısı | {q1['s07_topic_counts']} | {q2['s07_topic_counts']} | {q3['s07_topic_counts']} |",
            f"| Plan gün sayısı uyumu (tüm plan koşumları) | {q1['plan_day_exact_ok']}/{q1['plan_runs_total']} (%{_fmt_tr_num(q1['plan_day_exact_pct'])}) | {q2['plan_day_exact_ok']}/{q2['plan_runs_total']} (%{_fmt_tr_num(q2['plan_day_exact_pct'])}) | {q3['plan_day_exact_ok']}/{q3['plan_runs_total']} (%{_fmt_tr_num(q3['plan_day_exact_pct'])}) |",
            f"| Plan gün sırası + ≥1 oturum uyumu (1..N tekrarsız) | {q1['plan_day_structure_ok']}/{q1['plan_runs_total']} (%{_fmt_tr_num(q1['plan_day_structure_pct'])}) | {q2['plan_day_structure_ok']}/{q2['plan_runs_total']} (%{_fmt_tr_num(q2['plan_day_structure_pct'])}) | {q3['plan_day_structure_ok']}/{q3['plan_runs_total']} (%{_fmt_tr_num(q3['plan_day_structure_pct'])}) |",
            f"| `s02` (18 gün / 14 tavan) üretilen gün sayıları | {q1['s02_day_counts']} | {q2['s02_day_counts']} | {q3['s02_day_counts']} |",
            f"| Tamamen/neredeyse tamamen ASCII Türkçe adım (54 adım) | {_fmt_ascii_list(q1['full_ascii_steps'])} | {_fmt_ascii_list(q2['full_ascii_steps'])} | {_fmt_ascii_list(q3['full_ascii_steps'])} |",
            f"| Tek kelimelik Türkçe karakter hatası (54 adım) | {_fmt_ascii_list(q1['single_word_typo_steps'], single_word=True)} | {_fmt_ascii_list(q2['single_word_typo_steps'], single_word=True)} | {_fmt_ascii_list(q3['single_word_typo_steps'], single_word=True)} |",
            f"| Değerlendirmelerde `siz`/`sen` hitap karışımı | {q1['mixed_pronouns']} | {q2['mixed_pronouns']} | {q3['mixed_pronouns']} |",
            f"| Çoktan seçmeli doğru şık dağılımı (45 soru) | {_fmt_dist(q1['mcq_correct_option_dist'])} | {_fmt_dist(q2['mcq_correct_option_dist'])} | {_fmt_dist(q3['mcq_correct_option_dist'])} |",
            "",
        ]
    )

    out_path = RESULTS_DIR / "comparison_v1_v2_v3.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


if __name__ == "__main__":
    out = generate_v1_v2_v3_report()
    print(f"Rapor oluşturuldu: {out}")
