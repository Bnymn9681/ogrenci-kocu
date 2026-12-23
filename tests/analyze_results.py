"""v1 ve v2 ham test sonuçlarını nicel ve nitel olarak özetler."""

import json
import statistics
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "tests" / "results" / "raw"


def analyze_version(version: str) -> None:
    v_dir = RAW_DIR / version
    if not v_dir.exists():
        print(f"{version} klasörü bulunamadı.")
        return

    files = sorted(v_dir.glob("*.json"))
    by_scenario = {}
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        by_scenario.setdefault(d["scenario_id"], []).append(d)

    print(f"\n================ ANALİZ: {version} ================\n")
    for sid, runs in sorted(by_scenario.items()):
        completed = [r for r in runs if r.get("completed")]
        passed = [r for r in completed if r["evaluation"]["passed_all"]]
        print(f"### {sid} | Tamamlanan: {len(completed)}/{len(runs)} | Tam geçen: {len(passed)}/{len(runs)}")

        open_scores_by_q = {}
        weak_counts = []
        plan_day_utils = []
        mcq_opt_len_diffs = []
        fb_lengths = []
        task_lengths = []

        for r in completed:
            steps = r.get("steps", {})
            if "quiz" in steps:
                q = steps["quiz"]["parsed"]
                for item in q.get("questions", []):
                    if item["type"] == "mcq" and item.get("options"):
                        lens = [len(o["text"]) for o in item["options"]]
                        correct_key = item.get("correct_option")
                        correct_len = next((len(o["text"]) for o in item["options"] if o["key"] == correct_key), 0)
                        avg_other = sum(len(o["text"]) for o in item["options"] if o["key"] != correct_key) / max(1, len(item["options"]) - 1)
                        if avg_other > 0:
                            mcq_opt_len_diffs.append(correct_len / avg_other)
            if "evaluate" in steps:
                ev = steps["evaluate"]["response"]
                weak_counts.append(len(ev.get("weak_topics", [])))
                for e in ev.get("evaluations", []):
                    fb_lengths.append(len(e.get("feedback", "")))
                    if e["type"] == "open_ended":
                        open_scores_by_q.setdefault(e["question_id"], []).append((e["score"], e["status"]))
            if "plan" in steps:
                pl = steps["plan"]["response"]
                max_m = pl["daily_max_minutes"]
                for day in pl.get("daily_plan", []):
                    plan_day_utils.append(round(day["total_minutes"] / max_m, 2) if max_m else 0)
                    for s in day.get("sessions", []):
                        task_lengths.append(len(s.get("task", "")))

        if open_scores_by_q:
            for qid, vals in sorted(open_scores_by_q.items()):
                sc_list = [v[0] for v in vals]
                spread = max(sc_list) - min(sc_list) if len(sc_list) > 1 else 0
                print(f"  Açık uçlu Q{qid} puanları: {vals} (aralık={spread})")
        if mcq_opt_len_diffs:
            avg_ratio = round(statistics.mean(mcq_opt_len_diffs), 2)
            max_ratio = round(max(mcq_opt_len_diffs), 2)
            print(f"  MCQ doğru şık/yanlış şık uzunluk oranı: ort={avg_ratio}, maks={max_ratio}")
        if fb_lengths:
            print(f"  Geri bildirim ort. uzunluğu: {round(statistics.mean(fb_lengths))} karakter | Eksik konu sayıları: {weak_counts}")
        if plan_day_utils:
            print(f"  Plan günlük doluluk oranı (total/limit): min={min(plan_day_utils)}, maks={max(plan_day_utils)}, ort={round(statistics.mean(plan_day_utils), 2)} | Görev ort. uzunluğu: {round(statistics.mean(task_lengths))} krk")

        # Print sample qualitative excerpt from first completed run
        if completed:
            sample = completed[0]
            st = sample.get("steps", {})
            if "quiz" in st:
                qp = st["quiz"]["parsed"]
                if not qp["is_valid_notes"]:
                    print(f"  [Örnek Red Gerekçesi]: {qp.get('rejection_reason')}")
                else:
                    q1 = qp["questions"][0]
                    q4 = qp["questions"][3] if len(qp["questions"]) > 3 else None
                    print(f"  [Örnek MCQ]: {q1['question']} | Doğru={q1['correct_option']}")
                    if q4:
                        print(f"  [Örnek Açık Uçlu]: {q4['question']}")
            if "evaluate" in st:
                ev = st["evaluate"]["response"]
                print(f"  [Örnek Koç Özeti]: {ev['coach_summary'][:220]}")
                for e in ev["evaluations"]:
                    if e["type"] == "open_ended":
                        print(f"    Q{e['question_id']} ({e['score']}/{e['status']}): {e['feedback'][:180]}")
            if "plan" in st:
                pl = st["plan"]["response"]
                if pl.get("feasibility_warning"):
                    print(f"  [Örnek Gerçekçilik Uyarısı]: {pl['feasibility_warning'][:220]}")
                if pl.get("daily_plan"):
                    d1 = pl["daily_plan"][0]
                    print(f"  [Örnek Gün 1 ({d1['date_label']} - {d1['total_minutes']}dk)]: " +
                          " | ".join(f"{s['topic']}({s['duration_minutes']}dk): {s['task'][:70]}" for s in d1["sessions"]))
        print()


if __name__ == "__main__":
    versions = sys.argv[1:] or ["v1"]
    for v in versions:
        analyze_version(v)
