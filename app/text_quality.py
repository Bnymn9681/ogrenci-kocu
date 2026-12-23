"""Türkçe özel karakter (ç, ğ, ı, İ, ö, ş, ü) kalitesi ve ASCII Türkçe tespiti."""

import re
from typing import Any, Dict, List

TR_DIACRITICS = set("çğıöşüÇĞİÖŞÜ")

# İngilizce teknik terimlerle çakışmayan, yalnızca ASCII'ye dönüştürülmüş Türkçe kelimeler.
ASCII_TURKISH_WORDS = {
    "acik", "acikla", "aciklama", "aciklamasi", "aciklanmasi", "aciklayin", "aciklayiniz",
    "agac", "agaci", "agacin", "agacinda", "agacinin", "agaclar", "agaclari", "agactaki",
    "anahtarlari", "anahtarindan", "aninda", "ardili", "ardil", "asagidaki", "asagidakilerden",
    "asama", "asamalari", "astiginda", "ayni",
    "bagli", "baglama", "baglanti", "basari", "basarilar", "basarili", "basarisiz",
    "belirtmissin", "belirtmissiniz", "bolum", "bolunmezlik", "butunluk", "butunlugunu",
    "cakisma", "cakismalar", "cakismalari", "calis", "calisir", "calisma", "calisman",
    "calismalarinda", "calismalarinizda", "carpisma", "carpismalar", "carpismalari",
    "cevabiniz", "cift", "cocuk", "cocuklu", "coktan", "cozerek", "cozme", "cozum", "cozumleri", "cozumu",
    "deger", "degerleri", "degerlendirme", "degil", "degildir", "degisiklik", "degistirilir",
    "dogru", "dogrudan", "dogrudur", "dugum", "dugumler", "dugumlerin", "dugumu", "dugumun",
    "duzen", "duzenli", "duzey",
    "eksikligin", "esik", "esit", "esleme", "eslestirme",
    "farkliligi",
    "gecerli", "gecersiz", "gecis", "gecisli", "gelistirici", "gelistirme", "goster", "gosterir",
    "guncelleme", "gunluk", "guvenilir", "guvenli",
    "hazirla", "hazirlama", "hazirlanir",
    "iceren", "icerir", "icin", "icinde", "icindeki", "iliski", "iliskisel",
    "islem", "islemi", "islemler", "islev",
    "kalicilik", "kapsulleme", "karsilasilan", "karsilastirma", "karsilik", "kisim", "kismi",
    "kisit", "kisitlar", "kucuk", "kullanicinin", "kullanilan", "kullanilarak", "kullanilir", "kullanim",
    "mantigi", "musteri",
    "nasil",
    "ogren", "ogrenci", "ogrendigin", "olustur", "olusturma", "olusturulur",
    "oncelik", "oncelikli", "onemli", "onler", "onleme", "ornek", "ornegin", "ornekler",
    "ozellik", "ozellikleri", "ozet", "ozetle", "ozetleme",
    "performansin", "performansiniz",
    "saglanir", "saglar", "sagliyor", "sayisal", "secenek", "secenekler", "secimli", "secmeli",
    "sekilde", "sifre", "sifreleme", "sinif", "siniflar", "siniflarda", "sinir",
    "siralama", "sirali", "sure", "surec", "sureci", "surekli",
    "tablolari", "tanim", "tanimlanir", "turu", "turleri", "tutarlilik",
    "uclu", "ucuncu", "uzerinde",
    "verdigi", "vermissin", "vermissiniz",
    "yalitim", "yanlis", "yapi", "yapilar", "yapilari", "yapisi", "yapisinda",
    "yigilma", "yonlu", "yontem", "yontemi", "yontemleri", "yuk", "yukleme", "yuksek",
}


def analyze_turkish_diacritics(text: str) -> Dict[str, Any]:
    """
    Metindeki Türkçe karakter kullanımını analiz eder:
    - is_full_ascii: Uzun metinde Türkçe özel harf yoğunluğu <%0,5 ve en az 5 ASCII-Türkçe kelime varsa True.
    - has_single_word_typo: Genel olarak düzgün Türkçe metinde 1 veya daha fazla ASCII-Türkçe kelime hatası varsa True.
    İngilizce teknik terimler ASCII_TURKISH_WORDS dışında tutulduğu için hata sayılmaz.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return {
            "char_count": 0,
            "tr_char_count": 0,
            "tr_char_ratio": 0.0,
            "ascii_hits": [],
            "ascii_hit_count": 0,
            "is_full_ascii": False,
            "has_single_word_typo": False,
            "classification": "clean",
        }

    words = re.findall(r"[A-Za-zçğıöşüÇĞİÖŞÜ]+", cleaned)
    ascii_hits: List[str] = [w.lower() for w in words if w.lower() in ASCII_TURKISH_WORDS]
    tr_char_count = sum(1 for ch in cleaned if ch in TR_DIACRITICS)
    char_count = len(cleaned)
    tr_char_ratio = tr_char_count / char_count if char_count else 0.0

    is_full_ascii = (
        char_count >= 120
        and tr_char_ratio < 0.005
        and len(ascii_hits) >= 5
    )
    has_single_word_typo = (not is_full_ascii) and len(ascii_hits) >= 1

    if is_full_ascii:
        classification = "full_ascii"
    elif has_single_word_typo:
        classification = "single_word_typo"
    else:
        classification = "clean"

    return {
        "char_count": char_count,
        "tr_char_count": tr_char_count,
        "tr_char_ratio": round(tr_char_ratio, 5),
        "ascii_hits": sorted(set(ascii_hits)),
        "ascii_hit_count": len(ascii_hits),
        "is_full_ascii": is_full_ascii,
        "has_single_word_typo": has_single_word_typo,
        "classification": classification,
    }


def collect_quiz_text(parsed_quiz: Dict[str, Any]) -> str:
    parts: List[str] = []
    if parsed_quiz.get("rejection_reason"):
        parts.append(str(parsed_quiz["rejection_reason"]))
    for topic in parsed_quiz.get("detected_topics") or []:
        parts.append(str(topic))
    for q in parsed_quiz.get("questions") or []:
        parts.extend(
            [
                str(q.get("topic") or ""),
                str(q.get("question") or ""),
                str(q.get("expected_answer") or ""),
            ]
        )
        for opt in q.get("options") or []:
            parts.append(str(opt.get("text") or ""))
    return " ".join(p for p in parts if p)


def collect_eval_text(eval_response: Dict[str, Any]) -> str:
    parts: List[str] = [str(eval_response.get("coach_summary") or "")]
    for wt in eval_response.get("weak_topics") or []:
        parts.extend([str(wt.get("topic") or ""), str(wt.get("reason") or "")])
    for ev in eval_response.get("evaluations") or []:
        parts.append(str(ev.get("feedback") or ""))
    return " ".join(p for p in parts if p)


def collect_plan_text(plan_response: Dict[str, Any]) -> str:
    parts: List[str] = [
        str(plan_response.get("feasibility_warning") or ""),
        str(plan_response.get("remaining_period_note") or ""),
        str(plan_response.get("motivation_note") or ""),
    ]
    for day in plan_response.get("daily_plan") or []:
        parts.append(str(day.get("date_label") or ""))
        for sess in day.get("sessions") or []:
            parts.extend([str(sess.get("topic") or ""), str(sess.get("task") or "")])
    return " ".join(p for p in parts if p)
