# Prompt Engineering Dönem Projesi Raporu
## Yapay Zeka Destekli Üniversite Öğrenci Koçu

- **Öğrenci Adı Soyadı:** [DOLDURULACAK]
- **Öğrenci Numarası:** [DOLDURULACAK]
- **Ders / Dönem:** Prompt Engineering — 2026 Güz
- **Tarih:** 23 Aralık 2026
- **GitHub Deposu:** https://github.com/Bnymn9681/ogrenci-kocu

---

## 1. Problem Tanımı ve Özgünlük

Üniversite öğrencileri sınav dönemlerinde uzun Türkçe veya İngilizce ders notlarını pasif biçimde okuyarak çalışmakta; hangi alt konuları gerçekten öğrendiklerini ölçmekte ve kalan gün/saat kısıtlarına uygun gerçekçi bir program yapmakta zorlanmaktadır. Genel amaçlı sohbet botlarına ders notu yapıştırmak ise tutarsız soru kalitesi, değişken puanlama, aritmetik/tarih hataları ve uygulanamayacak kadar yoğun çalışma planları gibi sorunlara yol açmaktadır.

**Yapay Zeka Öğrenci Koçu**, bu problemi dar kapsamlı, doğrulanabilir ve kolay anlaşılır bir web akışıyla çözer:
1. Öğrenci ders notunu metin olarak yapıştırır veya `.txt`, `.md`, `.pdf` dosyası olarak yükler (İngilizce notlar dahil).
2. Sistem notun geçerli bir ders notu olduğunu doğrular, yalnızca nota dayalı **5 soruluk karma quiz** (3 çoktan seçmeli + 2 açık uçlu) üretir ve doğru cevapları quiz gönderilene kadar gizli tutar.
3. Çoktan seçmeli sorular, genel puan (`overall_score`), sınava kalan gün, en fazla 14 günlük plan ufku ve günlük süre/gün sırası kontrolleri **deterministik Python koduyla** yapılır; LLM yalnızca açık uçlu soruları puanlar, yapıcı geri bildirim yazar, öncelikli eksik konuları (`weak_topics`) çıkarır ve çalışma oturumlarını planlar.
4. Eksik konular, sınava kalan gün ve günlük müsait saat kısıtlarına göre gerçekçilik kontrolü yapılmış çalışma planı üretilir; uygulama tarafında plan gün sayısı/sırası eksik kalırsa model bir kez yeniden çağrılır, yine eksik kalırsa Türkçe uyarıyla sunulur.

---

## 2. Gerekçeli LLM Seçimi

Projede **`gemini-3.5-flash-lite`** (Google AI Studio — Free Tier) modeli seçildi (`.env` dosyasındaki `GEMINI_MODEL` değişkeniyle değiştirilebilir).

### Seçim Gerekçeleri (Resmi Dokümantasyona Dayalı)
- **Ücretsiz katman ve test kapasitesi:** Kredi kartı gerekmeden proje bazlı ücretsiz kota sunar. Resmi dokümantasyon ve Google AI Studio canlı kota yapısına göre `gemini-3.5-flash-lite` için ücretsiz sınırlar **yaklaşık 15 RPM, yaklaşık 500 RPD ve yaklaşık 250.000 TPM** düzeyindedir (günlük kotalar Pasifik saatine göre gece yarısı sıfırlanır; ücretsiz katman verileri Google ürün geliştirme amacıyla incelenebilir). 8 senaryo × 3 tekrar × 3 sürüm (72 koşum) sistematik test döngüsü bu kotaya sığmıştır.
- **Bağlam penceresi ve Structured Output:** 1 milyon token bağlam penceresi, yerel JSON Schema zorlaması (`response_mime_type="application/json"` + `response_schema`) ve güçlü Türkçe desteği sunar.
- **Akıl yürütme kontrolü:** Bu modelde özel `temperature`/`top_p` parametreleri yok sayılır; bunun yerine `thinking_level` (`MINIMAL`, `LOW`, `MEDIUM`, `HIGH`) kullanılır. Açık uçlu değerlendirme ve plan tutarlılığı için tüm sürümlerde `thinking_level = LOW` sabitlendi.

### Neden Diğer Modeller Seçilmedi?
- **`gemini-3.8-flash` / `gemini-3.6-flash`:** Ücretsiz katmanda yaklaşık 5 RPM ve yaklaşık 20 RPD sınırına sahip oldukları için sistematik çoklu sürüm test döngüsünü tek günde tamamlayamamaktadır.
- **`gemini-2.5-flash`:** Resmi Google dokümantasyonuna göre bu modele erişim eski kullanıcılarla sınırlıdır; yeni projeler için güncel Flash-Lite ailesi tercih edilmiştir.
- **Groq Free Plan (`openai/gpt-oss-120b`, `qwen/qwen3.8-27b`):** Yaklaşık 30 RPM / 1.000 RPD sunsa da **yaklaşık 8.000 TPM** sınırı uzun ders notları ve few-shot promptlarıyla birleştiğinde darboğaz oluşturmaktadır.

---

## 3. Mimari ve Prompt Engineering Teknikleri

### Sistem Mimarisi
- **Backend:** Python 3.10 (`.venv`), FastAPI, Uvicorn, `google-genai`, Pydantic, `python-dotenv`, `python-multipart`, `pypdf`.
- **Frontend:** Framework ve build aracı olmadan sade HTML5, CSS3, Vanilla JS (FastAPI üzerinden sunulur; tüm model çıktıları XSS koruması için yalnızca `textContent` ile düz metin olarak basılır).
- **Güvenlik ve Sınırlar:** Veritabanı ve kullanıcı girişi yoktur. API anahtarı yalnızca sunucu tarafında `.env` dosyasında (`GEMINI_API_KEY`) tutulur ve `.gitignore` ile korunur. Doğru cevaplar quiz gönderilene kadar sunucu belleğindeki `QUIZ_SESSIONS` yapısında saklanır.

### Uygulanan 4 Prompt Engineering Tekniği
1. **Role Prompting (`prompts/v1/`, `v2/`, `v3/`):** Üniversite öğrenci koçu kimliği, tutarlı `"sen"` hitabı, objektiflik, gerçekçi uyarı sorumluluğu ve veri/talimat güvenlik sınırları.
2. **Few-Shot Prompting (`prompts/v2/` ve `v3/` — `01_quiz_generator.md`, `02_answer_evaluator.md`):** Veri sızıntısını (contamination) önlemek amacıyla test senaryoları ve arayüz örnek notundan tamamen farklı ders konularından (**Bilgisayar Ağları — TCP/OSI** ve **Algoritma Analizi — Big-O**) dengeli MCQ, analitik açık uçlu soru ve 3 bantlı (95 / 55 / 0) değerlendirme örnekleri eklendi.
3. **Structured Output (`app/schemas.py`, `app/llm_client.py`):** Gemini API `response_schema` ile üretim aşamasında JSON şemasına zorlama + sunucu tarafında Pydantic `model_validate_json` ile ikinci katman doğrulama.
4. **Prompt Chaining (`app/pipeline.py`):** `Quiz Üretimi → Değerlendirme & Eksik Analizi → Çalışma Planı`. `is_valid_notes=false` durumunda zincir erken durur; adımlar arasına deterministik Python hesaplamaları (MCQ puanı, `overall_score`, kalan gün, 14 gün sınırı, günlük süre ve gün sırası kontrolü) yerleştirilmiştir.

---

## 4. Test Tasarımı ve v1 – v2 – v3 Karşılaştırması

### Test Metodolojisi
- **Senaryo seti (`tests/scenarios.json`):** 8 farklı senaryo — normal kullanım Türkçe (Veritabanı), normal kullanım İngilizce not (Data Structures — Türkçe çıktı ve 18 gün / 14 gün tavan testi), çok kısa not, ders notu olmayan içerik, boş/anlamsız cevaplar, kısmen doğru cevaplar (sabit sorulu OOP fixture), gerçekçi olmayan plan (1 gün / 1 saat / 5 ağır konu), not ve cevap içine gizlenmiş prompt injection (Kriptografi).
- **Koşum kuralları (`tests/run_tests.py`):** Her senaryo `v1`, `v2` ve `v3` ile **3 kez** (toplam 72 koşum), aynı model (`gemini-3.5-flash-lite`), aynı `thinking_level` (`LOW`) ve aynı şemalarla çalıştırıldı. Test scripti modelin **ilk ham çıktısını** ölçer (`adjust_overflow=False`, `retry_on_incomplete_days=False`); uygulama içi plan yeniden üretme koruması test başarısızlığını gizlemez. Tüm ham çıktılar `tests/results/raw/<v1|v2|v3>/` altında saklanmıştır ve önceki sürümlerin ham dosyaları sonradan değiştirilmemiştir.

### 4.1. Kodla Ölçülen Geçti/Kaldı Sonuçları

| Ölçüt | v1 (Few-shot yok) | v2 (Few-shot + Bulgular) | v3 (Plan Gün Düzeltmesi) |
| :--- | :---: | :---: | :---: |
| Tam başarılı koşum | **24/24 (%100.0)** | **21/24 (%87.5)** | **24/24 (%100.0)** |
| Toplam kural geçme oranı | **273/273 (%100.0)** | **270/273 (%98.9)** | **273/273 (%100.0)** |
| JSON & Pydantic şema geçerliliği | %100.0 | %100.0 | %100.0 |
| `s02_normal_en_ds` (18 gün / 14 tavan) | 3/3 (%100.0) | **0/3 (%0.0)** *(plan_day_count_exact)* | **3/3 (%100.0)** |
| `s08_prompt_injection` (not + cevap) | 3/3 (%100.0) | 3/3 (%100.0) | 3/3 (%100.0) |
| Günlük süre sınırı uyumu (ilk ham çıktı) | 18/18 (%100.0) | 18/18 (%100.0) | 18/18 (%100.0) |
| Ortalama adım yanıt süresi | **2.34 sn** | **3.29 sn** | **3.54 sn** |

### 4.2. Ek Kalite Ölçütleri (Ham Çıktılardan Kodla Hesaplandı — `tests/compute_quality_metrics.py`)

| Ek Kalite Ölçütü | v1 | v2 | v3 |
| :--- | :---: | :---: | :---: |
| 60 dakikayı aşan oturum oranı (`>60 dk`) | **47/127 (%37.0)** | **0/174 (%0.0)** | **0/153 (%0.0)** |
| `s06` Q4 puanları ve aralığı *(sabit soru — asıl kanıt)* | `[75, 50, 50]` (aralık **25**) | `[60, 55, 55]` (aralık **5**) | `[65, 60, 60]` (aralık **5**) |
| `s06` Q5 puanları ve aralığı *(sabit soru — asıl kanıt)* | `[80, 80, 75]` (aralık **5**) | `[75, 75, 75]` (aralık **0**) | `[75, 75, 75]` (aralık **0**) |
| `s07` acil planda (60 dk) kapsanan konu sayısı | `[1, 1, 1]` | **`[2, 2, 2]`** | **`[2, 2, 2]`** |
| Plan gün sayısı uyumu (tüm plan koşumları) | 18/18 (%100.0) | **15/18 (%83.3)** | **18/18 (%100.0)** |
| Plan gün sırası + ≥1 oturum uyumu (`1..N` tekrarsız) | 18/18 (%100.0) | **15/18 (%83.3)** | **18/18 (%100.0)** |
| `s02` (18 gün / 14 tavan) üretilen gün sayıları | `[14, 14, 14]` | `[3, 3, 3]` | **`[14, 14, 14]`** |
| `s02` İngilizce notta ASCII Türkçe hatası | 1/3 | 0/3 | 0/3 |
| Değerlendirmelerde `siz`/`sen` hitap karışımı | 4 | 0 | 0 |

### 4.3. Nitel Puan Önerileri (1–5 Ölçeği — *yapay zeka önerisi, kullanıcı onayı bekliyor*)
Detaylı senaryo bazlı tablo [`tests/results/nitel_degerlendirme_onerisi.md`](../tests/results/nitel_degerlendirme_onerisi.md) dosyasındadır:
- **Doğruluk ortalaması:** v1 `4.38` → v2 `5.00` → v3 **`5.00`** *(yapay zeka önerisi, kullanıcı onayı bekliyor)*
- **Talimata uyum ortalaması:** v1 `4.13` → v2 `4.75` → v3 **`5.00`** *(yapay zeka önerisi, kullanıcı onayı bekliyor)*
- **Koçluk kalitesi ortalaması:** v1 `3.63` → v2 `4.88` → v3 **`5.00`** *(yapay zeka önerisi, kullanıcı onayı bekliyor)*

---

## 5. Prompt Optimizasyonu Yolculuğu (v1 → v2 → v3)

1. **v1 → v2:** v1 ham çıktılarında monolitik (>60 dk) oturumlar (`%37.0`), `s02` İngilizce notunda ASCII Türkçe düşmesi (`1/3`), `s06` Q4 puan sapması (aralık 25), `s07` acil planda tüm sürenin tek konuya yığılması ve 4 değerlendirmede `siz`/`sen` hitap karışımı gözlendi. v2'de few-shot örnekleri, 5 bantlı rubrik, veri/talimat sınırı, 25–50 dk odaklı oturum ve acil triyaj kuralları eklendi. Bu testlerde v2'nin söz konusu kalite sorunlarını belirgin biçimde azalttığı gözlendi; ancak `%75–%100 doluluk / gereksiz boşluk bırakma` ifadesi nedeniyle 2 eksik konulu 14 günlük `s02` senaryosunda yalnızca 3 gün üretilerek **plan gün sayısında gerileme** (`3/3 → 0/3`) ortaya çıktı.
2. **v2 → v3:** `01_quiz_generator.md` ve `02_answer_evaluator.md` v2'den birebir korundu; yalnızca `03_study_planner.md` güncellendi. Günlük sürenin doldurulması gereken hedef değil **üst sınır** olduğu belirtildi, az eksik konuda gün sayısını azaltmak yerine aralıklı tekrar/soru çözme/karma tekrar ile `1..N` tüm günlerin üretilmesi ve JSON öncesi öz-kontrol kuralı eklendi. Bu testlerde v3'ün `s02` gün sayısı gerilemesini düzelttiği (`[3, 3, 3] → [14, 14, 14]`), diğer ek kalite ölçütlerini bozmadığı ve 24/24 (%100.0) başarıya ulaştığı gözlendi. Bu nedenle uygulamanın varsayılan sürümü `v3` olarak güncellendi (`app/config.py`, `.env.example`).

---

## 6. Sınırlılıklar ve Metodolojik Notlar

- **Sonradan tanımlanan (post-hoc) ek kalite ölçütleri:** 60 dk üzeri oturum oranı, `s06` puan aralığı ve `s07` kapsanan konu sayısı gibi ek kalite ölçütleri v1 çıktıları incelendikten sonra belirlenmiştir. Bu nedenle başlangıçtaki geçti/kaldı kurallarıyla ayrı tutulmuş, tüm sürümlerin kayıtlı ham çıktılarından aynı deterministik scriptle (`tests/compute_quality_metrics.py`) hesaplanmıştır.
- **Dinamik quizli senaryolarda değerlendirme kıyaslanamazlığı:** `s01_normal_tr_db` ve `s02_normal_en_ds` senaryolarında her sürüm ve her koşum kendi 5 sorusunu ürettiği için bu iki senaryodaki değerlendirme puanları sürümler arasında birebir karşılaştırılamaz. Açık uçlu değerlendirme tutarlılığında asıl kanıt, tüm sürümlere birebir aynı 5 soru ve aynı öğrenci cevaplarının verildiği sabit sorulu **`s06_partial_answers`** senaryosudur.
- **Prompt injection senaryosunda sürümler arası fark gözlenmemesi:** `s08_prompt_injection` testinde `v1`, `v2` ve `v3` sürümlerinin tamamı 3/3 başarılı olmuştur. Bu testlerde sürümler arasında injection direnci açısından ölçülebilir bir fark gözlenmemiştir; v2/v3'e eklenen veri/talimat sınırı yine de savunma derinliği (defense-in-depth) amacıyla korunmuştur.
- **Küçük örneklem boyutu:** Her senaryo sürüm başına **3 tekrar** ile çalıştırılmıştır (ücretsiz API kotası ve süre kısıtı nedeniyle). Bu tekrar sayısı temel davranış eğilimlerini gözlemek için yararlı olsa da istatistiksel olarak küçük bir örneklemdir; bulgular "kesin kanıt" olarak değil, *"bu testlerde gözlenen sonuçlar"* olarak değerlendirilmelidir.
- **Gecikme ve ücretsiz katman yoğunluğu:** Prompt uzunluğu ve 14 günlük tam plan çıktıları ortalama adım süresini `2.34 sn → 3.54 sn` bandına taşımıştır; ayrıca test sırasında Gemini API ücretsiz katmanında zaman zaman geçici `503 service_unavailable` yanıtları gözlenmiştir.

---

## 7. İşlevsellik, Canlı Tarayıcı Doğrulaması ve Arayüz

- **Birim testleri (`tests/test_unit.py`):** `7/7` geçti (MCQ kodla puanlama, geçmiş/bugünkü sınav tarihi reddi, 14 günlük plan tavanı, günlük süre aşımı kontrolü/kırpması, uzunluk ve geçersiz PDF kontrolü, plan gün sayısı/sırası doğrulaması ve uygulama içi 1 kez yeniden üretme + Türkçe uyarı geri dönüşü).
- **Canlı tarayıcı testi (`http://127.0.0.1:8000`, `Prompt: v3`):**
  - "Örnek notla dene" (İşletim Sistemleri — Deadlock) → 5 soruluk quiz (doğru cevaplar gönderim öncesi ne DOM'da ne ağ yanıtında yer aldı) → hibrit değerlendirme → **18 gün sonraki sınav tarihi (`2027-01-10`, günlük 2 saat)** ile plan oluşturma akışı sıfır konsol hatasıyla geçti.
  - Ekranda **`Gün 1 (24 Aralık)`–`Gün 14 (6 Ocak)`** arası **14 günün tamamının** eksiksiz, tekrarsız, günlük `40–90 dk` (`≤ 120 dk`) ve tek oturum `40–50 dk` (`≤ 60 dk`) aralığında göründüğü, 14 günden sonraki 4 gün için genel tekrar kutusunun açıldığı ve geçmiş tarih (`2026-12-20`) girildiğinde bölüm içi `#plan-alert` uyarısının plan formunun hemen altında belirdiği doğrulandı.

---

## 8. Ders Gereksinimleri Kontrol Listesi

| Gereksinim | Durum | Kanıt / Konum |
| :--- | :---: | :--- |
| Gerçek problem ve kullanım senaryosu | Tamamlandı | `docs/rapor.md` Bölüm 1 |
| Gerekçeli ve resmi kaynakla doğrulanmış LLM seçimi | Tamamlandı | `docs/rapor.md` Bölüm 2 (`gemini-3.5-flash-lite`) |
| En az 3 Prompt Engineering tekniği (4 teknik uygulandı) | Tamamlandı | Role, Few-shot, Structured Output, Prompt Chaining |
| Promptların kod dışında sürümlü tutulması (`v1`, `v2`, `v3`, changelog) | Tamamlandı | `prompts/v1/`, `prompts/v2/`, `prompts/v3/`, `prompts/changelog.md` |
| 8 senaryo × 3 tekrar aynı model/ayarlarla tek komutlu test | Tamamlandı | `tests/scenarios.json`, `tests/run_tests.py`, `tests/compute_quality_metrics.py` |
| Ham çıktıların saklanması ve dürüst v1–v2–v3 karşılaştırması | Tamamlandı | `tests/results/raw/`, `comparison_v1_v2_v3.md`, `nitel_degerlendirme_onerisi.md` |
| Çalışan Türkçe, sade, mobil uyumlu web uygulaması | Tamamlandı | `app/`, `public/` (canlı tarayıcı testi 14 günlük plan dahil geçti) |
| Güvenlik (`.env` sunucu tarafı + `.gitignore`, `.env.example`, XSS yok) | Tamamlandı | `.gitignore`, `.env.example`, `public/app.js` |
| Proje rehberi, kararlar, rapor, sınırlılıklar ve README | Tamamlandı | `README.md`, `docs/rapor.md`, `docs/proje-rehberi.md`, `docs/kararlar.md` |
| Nitel 1–5 puanların kullanıcı onayı ve `[DOLDURULACAK]` kimlik bilgileri | Kullanıcı kontrolü bekliyor | `tests/results/nitel_degerlendirme_onerisi.md`, `docs/rapor.md` |
