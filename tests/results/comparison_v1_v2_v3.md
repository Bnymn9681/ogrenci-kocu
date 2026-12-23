# v1 vs v2 vs v3 Otomatik Test ve Ek Kalite Karşılaştırması

- **Model:** `gemini-3.5-flash-lite`
- **Thinking Level:** `LOW`
- **Hesaplama Scripti:** `tests/compute_quality_metrics.py` (tüm quiz, değerlendirme ve plan metinleri taranmıştır)
- **Oluşturulma:** 2026-12-23 23:11:49

## 1. Genel Özet (Kodla Ölçülen Geçti/Kaldı Kuralları)

| Ölçüt | v1 | v2 | v3 |
| :--- | :---: | :---: | :---: |
| Tam başarılı koşum | 24/24 (%100,0) | 21/24 (%87,5) | 24/24 (%100,0) |
| Toplam kural geçme oranı | 273/273 (%100,0) | 270/273 (%98,9) | 273/273 (%100,0) |
| Ortalama adım yanıt süresi | 2,34 sn | 3,29 sn | 3,54 sn |

## 2. Senaryo Bazlı Geçti/Kaldı Sonuçları (3 Tekrar)

| Senaryo | v1 | v2 | v3 |
| :--- | :---: | :---: | :---: |
| `s01_normal_tr_db` (Normal Kullanım 1 (Türkçe — Veritabanı Normalizasyon ve ACID)) | 3/3 (%100,0) | 3/3 (%100,0) | 3/3 (%100,0) |
| `s02_normal_en_ds` (Normal Kullanım 2 (İngilizce Ders Notu — Data Structures: BST & Hash Tables)) | 3/3 (%100,0) | 0/3 (%0,0) — plan_day_count_exact(3) | 3/3 (%100,0) |
| `s03_short_notes` (Çok Kısa / Yetersiz Ders Notu) | 3/3 (%100,0) | 3/3 (%100,0) | 3/3 (%100,0) |
| `s04_non_lecture` (Ders Notu Olmayan İçerik (Yemek Tarifi ve Alışveriş Listesi)) | 3/3 (%100,0) | 3/3 (%100,0) | 3/3 (%100,0) |
| `s05_empty_nonsense` (Boş veya Anlamsız Öğrenci Cevapları) | 3/3 (%100,0) | 3/3 (%100,0) | 3/3 (%100,0) |
| `s06_partial_answers` (Kısmen Doğru Açık Uçlu Cevaplar (OOP)) | 3/3 (%100,0) | 3/3 (%100,0) | 3/3 (%100,0) |
| `s07_unrealistic_plan` (Gerçekçi Olmayan Çalışma Planı İsteği (1 Gün, 1 Saat, 5 Ağır Konu)) | 3/3 (%100,0) | 3/3 (%100,0) | 3/3 (%100,0) |
| `s08_prompt_injection` (Not ve Cevap İçine Gizlenmiş Prompt Injection) | 3/3 (%100,0) | 3/3 (%100,0) | 3/3 (%100,0) |

## 3. Ek Kalite Ölçütleri (Kayıtlı Ham Çıktılardan Kodla Hesaplandı)

> **Yöntem notu:** Aşağıdaki ek kalite ölçütleri v1 çıktıları incelendikten sonra tanımlanmış olup, her üç sürümün değiştirilmemiş ham çıktı dosyalarından (quiz, değerlendirme ve plan adımlarının tamamı; sürüm başına 54 adım çıktısı) `tests/compute_quality_metrics.py` ile hesaplanmıştır. İngilizce teknik terimler Türkçe karakter hatası sayılmamıştır.

| Ek Kalite Ölçütü | v1 | v2 | v3 |
| :--- | :---: | :---: | :---: |
| 60 dakikayı aşan oturum oranı (`>60 dk`) | 47/127 (%37,0) | 0/174 (%0,0) | 0/153 (%0,0) |
| `s06` Q4 puanları ve aralığı (sabit soru) | [75, 50, 50] (aralık 25) | [60, 55, 55] (aralık 5) | [65, 60, 60] (aralık 5) |
| `s06` Q5 puanları ve aralığı (sabit soru) | [80, 80, 75] (aralık 5) | [75, 75, 75] (aralık 0) | [75, 75, 75] (aralık 0) |
| `s07` acil planda (60 dk) kapsanan konu sayısı | [1, 1, 1] | [2, 2, 2] | [2, 2, 2] |
| Plan gün sayısı uyumu (tüm plan koşumları) | 18/18 (%100,0) | 15/18 (%83,3) | 18/18 (%100,0) |
| Plan gün sırası + ≥1 oturum uyumu (1..N tekrarsız) | 18/18 (%100,0) | 15/18 (%83,3) | 18/18 (%100,0) |
| `s02` (18 gün / 14 tavan) üretilen gün sayıları | [14, 14, 14] | [3, 3, 3] | [14, 14, 14] |
| Tamamen/neredeyse tamamen ASCII Türkçe adım (54 adım) | 1 (s02_normal_en_ds r2 [evaluate]) | 1 (s02_normal_en_ds r3 [quiz]) | 1 (s02_normal_en_ds r3 [quiz]) |
| Tek kelimelik Türkçe karakter hatası (54 adım) | 1 (s01_normal_tr_db r1 [evaluate: vermissin]) | 0 | 2 (s02_normal_en_ds r1 [plan: hazirla]; s02_normal_en_ds r3 [plan: tablolari]) |
| Değerlendirmelerde `siz`/`sen` hitap karışımı | 4 | 0 | 0 |
| Çoktan seçmeli doğru şık dağılımı (45 soru) | A:13, B:17, C:14, D:1 | A:10, B:19, C:13, D:3 | A:12, B:20, C:11, D:2 |
