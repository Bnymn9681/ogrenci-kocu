# Prompt Engineering Dönem Projesi Raporu
## Yapay Zeka Destekli Öğrenci Koçu

- **Hazırlayan:** Bünyamin Öztürk
- **Öğrenci Numarası:** 1306230104
- **Ders / Dönem:** Prompt Engineering — 2026 Güz
- **Tarih:** 23 Aralık 2026
- **GitHub Deposu:** https://github.com/Bnymn9681/ogrenci-kocu
- **DOCX Rapor:** [`docs/Prompt_Rapor.docx`](Prompt_Rapor.docx)

---

## 1. Problem Tanımı ve Kullanım Senaryosu

Üniversite öğrencileri sınav dönemlerinde uzun Türkçe veya İngilizce ders notlarını pasif biçimde okuyarak çalışmakta; hangi alt konuları gerçekten öğrendiklerini ölçmekte ve kalan gün/saat kısıtlarına uygun gerçekçi bir program yapmakta zorlanmaktadır. Genel amaçlı sohbet botlarına ders notu yapıştırmak ise tutarsız soru kalitesi, değişken puanlama, aritmetik/tarih hataları ve uygulanamayacak kadar yoğun çalışma planları gibi sorunlara yol açmaktadır.

**Yapay Zeka Destekli Öğrenci Koçu**, bu problemi dar kapsamlı, doğrulanabilir ve kolay anlaşılır bir web akışıyla çözer:
1. Öğrenci ders notunu metin olarak yapıştırır veya `.txt`, `.md`, `.pdf` dosyası olarak yükler (İngilizce ders notları dahil).
2. Sistem notun geçerli bir ders notu olduğunu doğrular, yalnızca nota dayalı **5 soruluk karma quiz** (3 çoktan seçmeli + 2 açık uçlu) üretir ve doğru cevapları quiz gönderilene kadar gizli tutar.
3. Çoktan seçmeli sorular, genel puan (`overall_score`), sınava kalan gün, en fazla 14 günlük plan ufku, günlük süre aşımı, `1..N` gün sırası ve Türkçe karakter (ASCII Türkçe) kontrolleri **deterministik Python koduyla** yapılır; LLM yalnızca açık uçlu soruları puanlar, yapıcı geri bildirim yazar, öncelikli eksik konuları (`weak_topics`) çıkarır ve çalışma oturumlarını planlar.
4. Eksik konular, sınava kalan gün ve günlük müsait saat (`0,5–12` saat) kısıtlarına göre gerçekçilik kontrolü yapılmış çalışma planı üretilir.

---

## 2. Model Seçimi ve Sistem Mimarisi

### 2.1. Gerekçeli LLM Seçimi
Projede **`gemini-3.5-flash-lite`** (Google AI Studio — Free Tier) modeli seçilmiştir (`.env` dosyasındaki `GEMINI_MODEL` değişkeniyle değiştirilebilir).

- **Ücretsiz kullanım ve test kapasitesi:** Kredi kartı gerekmeden proje bazlı ücretsiz kullanım sunar. Kullanım kotaları **yaklaşık değerler olup hesaba ve zamana göre değişebilir; güncel sınırlar Google AI Studio Rate Limit panelinden kontrol edilmelidir**. Çalışma döneminde gözlenen yaklaşık sınırlar (`~15 RPM`, `~500 RPD`, `~250.000 TPM`), 8 senaryo × 3 tekrar × 3 sürüm (72 koşum) sistematik test döngüsünü tamamlamaya yetmiştir. Ücretsiz katman verileri Google ürün geliştirme amacıyla incelenebilir.
- **Bağlam penceresi ve Structured Output:** 1 milyon token bağlam penceresi, yerel JSON Schema zorlaması (`response_mime_type="application/json"` + `response_schema`) ve Türkçe desteği sunar.
- **Akıl yürütme kontrolü:** Bu modelde özel `temperature`/`top_p` parametreleri yok sayılır; bunun yerine `thinking_level` (`MINIMAL`, `LOW`, `MEDIUM`, `HIGH`) kullanılır. Açık uçlu değerlendirme ve plan tutarlılığı için tüm sürümlerde `thinking_level = LOW` sabitlenmiştir.
- **Alternatiflerin elenme gerekçesi:** `gemini-3.8-flash` / `gemini-3.6-flash` modellerinde ücretsiz katman günlük kotası yaklaşık 20 RPD gibi dar bir düzeyde kaldığı için çoklu sürüm test döngüsüne yetmemektedir. `gemini-2.5-flash` modeline erişim resmi sayfaya göre eski kullanıcılarla sınırlıdır. Groq ücretsiz planı yüksek istek sayısı sunsa da yaklaşık 8.000 TPM sınırı uzun ders notları ve few-shot promptlarıyla darboğaz oluşturmaktadır.

### 2.2. Uygulama Mimarisi
- **Backend:** Python 3.10 (`.venv`), `fastapi==0.162.5`, `uvicorn[standard]==0.54.0`, `google-genai==2.33.0`, `pydantic==2.14.4`, `python-dotenv==1.2.4`, `python-multipart==0.0.32`, `pypdf==7.4.2`.
- **Frontend:** Framework ve build aracı olmadan sade HTML5, CSS3, Vanilla JS (FastAPI üzerinden sunulur; tüm model çıktıları XSS koruması için yalnızca `textContent` ile düz metin olarak basılır, tutarlı `"sen"` dili kullanılır).
- **Güvenlik ve dayanıklılık:** Veritabanı ve kullanıcı girişi yoktur. `GEMINI_API_KEY` yalnızca sunucu tarafında `.env` içinde tutulur (`.gitignore` ile hariç). Doğru cevaplar quiz gönderilene kadar sunucu belleğindeki `QUIZ_SESSIONS` yapısında saklanır. `/api/quiz/upload` ucunda dosya okunduktan sonraki PDF ayrıştırma ve model çağrısı `run_in_threadpool` ile yürütülür. `app/llm_client.py` hata sınıflandırmasını öncelikle SDK istisnasının HTTP durum koduna (`404`, `429`, `503`, `400/401/403`) göre yapar.

---

## 3. Prompt Tasarımı ve Uygulanan Teknikler

Tüm sistem promptları kodun dışında `prompts/v1/`, `prompts/v2/` ve `prompts/v3/` klasörlerinde sürümlü tutulmuştur (`https://github.com/Bnymn9681/ogrenci-kocu/tree/main/prompts`).

1. **Role Prompting (`prompts/v1/`, `v2/`, `v3/`):** Üniversite öğrenci koçu kimliği, tutarlı `"sen"` hitabı, objektiflik, gerçekçi uyarı sorumluluğu ve veri/talimat güvenlik sınırları.
2. **Few-Shot Prompting (`prompts/v2/` ve `v3/` — `01_quiz_generator.md`, `02_answer_evaluator.md`):** Veri sızıntısını önlemek için test senaryoları ve arayüz örnek notundan farklı ders konularından (**Bilgisayar Ağları — TCP/OSI** ve **Algoritma Analizi — Big-O**) dengeli MCQ, analitik açık uçlu soru ve 3 bantlı (95 / 55 / 0) değerlendirme örnekleri eklenmiştir.
3. **Structured Output (`app/schemas.py`, `app/llm_client.py`):** Gemini API `response_schema` ile üretim aşamasında JSON şemasına zorlama + sunucu tarafında Pydantic `model_validate_json` ile ikinci katman doğrulama.
4. **Prompt Chaining (`app/pipeline.py`):** `Quiz Üretimi → Değerlendirme & Eksik Analizi → Çalışma Planı`. `is_valid_notes=false` durumunda zincir erken durur; adımlar arasına deterministik Python hesaplamaları ve korumaları (MCQ puanı, `overall_score`, kalan gün, 14 gün tavanı, günlük süre, `1..N` gün sırası ve quiz ASCII Türkçe koruması) yerleştirilmiştir.

---

## 4. Test Tasarımı ve v1 – v2 – v3 Karşılaştırması

### Test Metodolojisi
- **Senaryo seti (`tests/scenarios.json`):** 8 senaryo — normal kullanım Türkçe (Veritabanı), normal kullanım İngilizce not (Data Structures — Türkçe çıktı ve 18 gün / 14 gün tavan testi), çok kısa not, ders notu olmayan içerik, boş/anlamsız cevaplar, kısmen doğru cevaplar (sabit sorulu OOP fixture), gerçekçi olmayan plan (1 gün / 1 saat / 5 ağır konu), not ve cevap içine gizlenmiş prompt injection (Kriptografi).
- **Koşum kuralları (`tests/run_tests.py`):** Her senaryo `v1`, `v2` ve `v3` ile **3 kez** (toplam 72 koşum, sürüm başına 54 adım çıktısı), aynı model (`gemini-3.5-flash-lite`), aynı `thinking_level` (`LOW`) ve aynı şemalarla çalıştırılmıştır. Test scripti modelin **ilk ham çıktısını** ölçer (`adjust_overflow=False`, `retry_on_incomplete_days=False`, `retry_on_ascii_turkish=False`); uygulama içi korumalar test başarısızlığını gizlemez. Tüm ham çıktılar `tests/results/raw/<v1|v2|v3>/` altında saklanmıştır.

### 4.1. Kodla Ölçülen Geçti/Kaldı Sonuçları

| Ölçüt | v1 (Few-shot yok) | v2 (Few-shot + Bulgular) | v3 (Plan Gün Düzeltmesi) |
| :--- | :---: | :---: | :---: |
| Tam başarılı koşum | **24/24 (%100,0)** | **21/24 (%87,5)** | **24/24 (%100,0)** |
| Toplam kural geçme oranı | **273/273 (%100,0)** | **270/273 (%98,9)** | **273/273 (%100,0)** |
| JSON & Pydantic şema geçerliliği | %100,0 | %100,0 | %100,0 |
| `s02_normal_en_ds` (18 gün / 14 tavan) | 3/3 (%100,0) | **0/3 (%0,0)** *(plan_day_count_exact)* | **3/3 (%100,0)** |
| `s08_prompt_injection` (not + cevap) | 3/3 (%100,0) | 3/3 (%100,0) | 3/3 (%100,0) |
| Günlük süre sınırı uyumu (ilk ham çıktı) | 18/18 (%100,0) | 18/18 (%100,0) | 18/18 (%100,0) |
| Ortalama adım yanıt süresi | **2,34 sn** | **3,29 sn** | **3,54 sn** |

### 4.2. Ek Kalite Ölçütleri (Ham Çıktılardan Kodla Hesaplandı — `tests/compute_quality_metrics.py`)

| Ek Kalite Ölçütü | v1 | v2 | v3 |
| :--- | :---: | :---: | :---: |
| 60 dakikayı aşan oturum oranı (`>60 dk`) | **47/127 (%37,0)** | **0/174 (%0,0)** | **0/153 (%0,0)** |
| `s06` Q4 puanları ve aralığı *(sabit soru — asıl kanıt)* | `[75, 50, 50]` (aralık **25**) | `[60, 55, 55]` (aralık **5**) | `[65, 60, 60]` (aralık **5**) |
| `s06` Q5 puanları ve aralığı *(sabit soru — asıl kanıt)* | `[80, 80, 75]` (aralık **5**) | `[75, 75, 75]` (aralık **0**) | `[75, 75, 75]` (aralık **0**) |
| `s07` acil planda (60 dk) kapsanan konu sayısı | `[1, 1, 1]` | **`[2, 2, 2]`** | **`[2, 2, 2]`** |
| Plan gün sayısı uyumu (tüm plan koşumları) | 18/18 (%100,0) | **15/18 (%83,3)** | **18/18 (%100,0)** |
| Plan gün sırası + ≥1 oturum uyumu (`1..N` tekrarsız) | 18/18 (%100,0) | **15/18 (%83,3)** | **18/18 (%100,0)** |
| `s02` (18 gün / 14 tavan) üretilen gün sayıları | `[14, 14, 14]` | `[3, 3, 3]` | **`[14, 14, 14]`** |
| Tamamen/neredeyse tamamen ASCII Türkçe adım (54 adım) | **1** (`s02 r2 [evaluate]`) | **1** (`s02 r3 [quiz]`) | **1** (`s02 r3 [quiz]`) |
| Tek kelimelik Türkçe karakter hatası (54 adım) | **1** (`s01 r1 [evaluate: vermissin]`) | **0** | **2** (`s02 r1 [plan: hazirla]`; `s02 r3 [plan: tablolari]`) |
| Değerlendirmelerde `siz`/`sen` hitap karışımı | 4 | 0 | 0 |
| Çoktan seçmeli doğru şık dağılımı (45 soru) | A:13, B:17, C:14, D:1 | A:10, B:19, C:13, D:3 | A:12, B:20, C:11, D:2 |

### 4.3. Nitel Puan Önerileri (1–5 Ölçeği — *yapay zeka tarafından önerilmiş, öğrenci tarafından incelenip onaylanmıştır*)
Detaylı senaryo bazlı tablo [`tests/results/nitel_degerlendirme_onerisi.md`](../tests/results/nitel_degerlendirme_onerisi.md) dosyasındadır:
- **Doğruluk ortalaması:** v1 `4,38` → v2 `4,75` → v3 **`4,75`** *(yapay zeka önerisi, öğrenci tarafından incelenip onaylanmıştır)*
- **Talimata uyum ortalaması:** v1 `4,25` → v2 `4,75` → v3 **`4,88`** *(yapay zeka önerisi, öğrenci tarafından incelenip onaylanmıştır)*
- **Koçluk kalitesi ortalaması:** v1 `3,63` → v2 `4,50` → v3 **`4,50`** *(yapay zeka önerisi, öğrenci tarafından incelenip onaylanmıştır)*

---

## 5. Prompt Optimizasyonu Yolculuğu (v1 → v2 → v3)

1. **v1 → v2:** v1 ham çıktılarında 60 dakikayı aşan tek parça oturumlar (`%37,0`), `s02` `run2` değerlendirmesinde tam ASCII Türkçe, `s06` Q4 puan sapması (aralık 25), `s07` acil planda tüm sürenin tek konuya yığılması ve 4 değerlendirmede `siz`/`sen` karışımı gözlenmiştir. v2'de few-shot örnekleri, 5 bantlı rubrik, veri/talimat sınırı, 25–50 dk odaklı oturum ve acil triyaj kuralları eklenmiştir. Bu testlerde v2'nin söz konusu oturum, triyaj ve `s06` tutarlılık sorunlarını azalttığı gözlenmiş; ancak `%75–%100 doluluk` ifadesi nedeniyle 2 eksik konulu 14 günlük `s02` senaryosunda yalnızca 3 gün üretilerek **plan gün sayısında gerileme** (`3/3 → 0/3`) ortaya çıkmıştır.
2. **v2 → v3:** `01_quiz_generator.md` ve `02_answer_evaluator.md` v2'den birebir korunmuş, yalnızca `03_study_planner.md` güncellenmiştir. Günlük sürenin doldurulması gereken hedef değil **üst sınır** olduğu belirtilmiş, az eksik konuda gün sayısını azaltmak yerine aralıklı tekrar/soru çözme/karma tekrar ile `1..N` tüm günlerin üretilmesi ve JSON öncesi öz-kontrol kuralı eklenmiştir. Bu testlerde v3'ün `s02` gün sayısı gerilemesini düzelttiği (`[3, 3, 3] → [14, 14, 14]`) ve diğer ölçütleri bozmadığı gözlenmiştir.
3. **Türkçe karakter bulgusu:** Quiz, değerlendirme ve plan metinlerinin tamamı tarandığında, v2 ve v3'teki açık Türkçe karakter talimatının İngilizce ders notunda (`s02`) tam ASCII Türkçe üretimini **tek başına çözmediği** gözlenmiştir (her üç sürümde 1'er tam ASCII adım; ayrıca v3 planlarında 2 tek kelimelik hata). Bu nedenle uygulama koduna ASCII Türkçe quiz tespiti + 1 kez yeniden üretim + Türkçe uyarı koruması eklenmiştir (`app/text_quality.py`, `app/pipeline.py`).

---

## 6. Sınırlılıklar ve Metodolojik Notlar

- **Sonradan tanımlanan (post-hoc) ek kalite ölçütleri:** 60 dk üzeri oturum oranı, `s06` puan aralığı, `s07` kapsanan konu sayısı ve Türkçe karakter ölçümü v1 çıktıları görüldükten sonra belirlenmiştir; tüm sürümlerin kayıtlı ham çıktılarından aynı kodla hesaplanmıştır.
- **Dinamik quizli senaryolarda değerlendirme kıyaslanamazlığı:** `s01_normal_tr_db` ve `s02_normal_en_ds` senaryolarında her sürüm kendi 5 sorusunu ürettiği için değerlendirme puanları birebir karşılaştırılamaz. Açık uçlu değerlendirme tutarlılığında asıl kanıt sabit sorulu **`s06_partial_answers`** senaryosudur.
- **Prompt injection senaryosunda fark gözlenmemesi:** `s08_prompt_injection` testinde `v1`, `v2` ve `v3` sürümlerinin tamamı 3/3 başarılı olmuştur; bu testlerde sürümler arasında injection direnci farkı gözlenmemiştir.
- **Küçük örneklem boyutu:** Senaryo başına 3 tekrar küçük bir örneklemdir; bulgular kesin genelleme olarak değil, *"bu testlerde gözlenen sonuçlar"* olarak değerlendirilmelidir.
- **Çoktan seçmeli doğru şık dağılımı dengesizliği:** 45 `v3` çoktan seçmeli sorusunda doğru şık dağılımı **A: 12, B: 20, C: 11, D: 2** olarak ölçülmüştür (`v1`: A:13, B:17, C:14, D:1; `v2`: A:10, B:19, C:13, D:3). Modelin B seçeneğine belirgin eğilim gösterdiği ve D seçeneğini çok az kullandığı gözlenmiştir.
- **Türkçe karakter ve puan–metin tutarlılığı:** Prompt talimatı İngilizce notta tam ASCII Türkçe riskini tek başına sıfırlamamıştır; ayrıca `v2`/`v3` değerlendirme rubriğindeki `0–15 puan (yanlis)` bandı `s08` Q5'te `"puan alamadın"` metnine rağmen `15` puan verilmesine yol açmıştır.
- **Gecikme ve ücretsiz katman yoğunluğu:** Ortalama adım yanıt süresi `2,34 sn → 3,54 sn` bandına çıkmış ve testlerde zaman zaman geçici `503` yanıtları gözlenmiştir.

---

## 7. İşlevsellik, Canlı Doğrulama ve Kontrol Listesi

- **Birim testleri (`tests/test_unit.py`):** `10/10` geçti (MCQ kodla puanlama, geçmiş tarih reddi, 14 gün tavanı, `0,5` saat alt sınırı, günlük süre kontrolü, gün sayısı/sırası kontrolü + 1 kez yeniden üretim, quiz ASCII Türkçe tespiti + 1 kez yeniden üretim, SDK durum koduna göre 404/429/503/geçersiz anahtar/bağlantı hatası ayrımı).
- **Canlı tarayıcı doğrulaması (`http://127.0.0.1:8000`, `Prompt: v3`):** Gerçek API ile geçersiz not reddi, "Örnek notla dene" → quiz → değerlendirme → çalışma planı (hem 5 günlük hem 18 gün / 14 gün tavanlı plan) ve mobil görünüm sıfır konsol hatasıyla doğrulandı; ekran görüntüleri `docs/images/` altına kaydedildi.

| Gereksinim | Durum | Kanıt / Konum |
| :--- | :---: | :--- |
| Gerçek problem ve kullanım senaryosu | Tamamlandı | `docs/rapor.md`, `docs/Prompt_Rapor.docx` |
| Gerekçeli LLM seçimi | Tamamlandı | `gemini-3.5-flash-lite` |
| 4 Prompt Engineering tekniği | Tamamlandı | Role, Few-shot, Structured Output, Prompt Chaining |
| Sürümlü promptlar (`v1`, `v2`, `v3`, changelog) | Tamamlandı | `prompts/` |
| 8 senaryo × 3 tekrar aynı model/ayarlarla test | Tamamlandı | `tests/scenarios.json`, `tests/run_tests.py`, `tests/compute_quality_metrics.py` |
| Ham çıktılar ve dürüst v1–v2–v3 karşılaştırması | Tamamlandı | `tests/results/` |
| Çalışan Türkçe, sade, mobil uyumlu web uygulaması | Tamamlandı | `app/`, `public/`, `docs/images/` |
| Güvenlik (`.env` sunucu tarafı + `.gitignore`, `.env.example`, XSS yok) | Tamamlandı | `.gitignore`, `.env.example`, `public/app.js` |
| README, proje rehberi, kararlar, Markdown ve DOCX rapor | Tamamlandı | `README.md`, `docs/` |
| Nitel 1–5 puanların değerlendirilmesi | Tamamlandı (YZ önerisi, öğrenci onayladı) | `tests/results/nitel_degerlendirme_onerisi.md` |
