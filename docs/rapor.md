# Prompt Engineering Dönem Projesi Raporu
## Yapay Zeka Destekli Üniversite Öğrenci Koçu

- **Öğrenci Adı Soyadı:** [DOLDURULACAK]
- **Öğrenci Numarası:** [DOLDURULACAK]
- **Ders / Dönem:** Prompt Engineering — 2026 Güz
- **Tarih:** 23 Aralık 2026
- **GitHub Deposu:** https://github.com/Bnymn9681/ogrenci-kocu

---

## 1. Problem Tanımı ve Özgünlük

Üniversite öğrencileri sınav dönemlerinde uzun Türkçe veya İngilizce ders notlarını pasif biçimde okuyarak çalışmakta; hangi alt konuları gerçekten öğrendiklerini ölçmekte ve kalan gün/saat kısıtlarına uygun gerçekçi bir program yapmakta zorlanmaktadır. Genel amaçlı sohbet botlarına ders notu yapıştırmak ise tutarsız soru kalitesi, aşırı cömert/değişken puanlama, aritmetik/tarih hataları ve uygulanamayacak kadar yoğun çalışma planları gibi sorunlara yol açmaktadır.

**Yapay Zeka Öğrenci Koçu**, bu problemi dar kapsamlı, yüksek kaliteli ve doğrulanabilir bir web akışıyla çözer:
1. Öğrenci ders notunu metin olarak yapıştırır veya `.txt`, `.md`, `.pdf` dosyası olarak yükler (İngilizce notlar dahil).
2. Sistem notun geçerli bir ders notu olduğunu doğrular, yalnızca nota dayalı **5 soruluk karma quiz** (3 çoktan seçmeli + 2 açık uçlu) üretir ve doğru cevapları quiz gönderilene kadar gizli tutar.
3. Çoktan seçmeli sorular, genel puan (`overall_score`) ve sınav takvim hesapları **deterministik Python koduyla** yapılır; LLM yalnızca açık uçlu soruları puanlar, yapıcı geri bildirim yazar ve öncelikli eksik konuları (`weak_topics`) çıkarır.
4. Eksik konular, sınava kalan gün (en fazla 14 günlük detay ufku) ve günlük müsait saat kısıtlarına göre gerçekçilik kontrolü yapılmış çalışma planı üretilir; günlük süre aşımı kodla doğrulanır.

---

## 2. Gerekçeli LLM Seçimi

Projede **`gemini-3.5-flash-lite`** (Google AI Studio — Free Tier) modeli seçildi (`.env` dosyasındaki `GEMINI_MODEL` değişkeniyle değiştirilebilir).

### Seçim Gerekçeleri (Resmi Dokümantasyona Dayalı)
- **Ücretsiz katman ve test kapasitesi:** Kredi kartı gerekmeden proje bazlı ücretsiz kota sunar. Resmi dokümantasyon ve Google AI Studio canlı kota yapısına göre `gemini-3.5-flash-lite` için ücretsiz sınırlar **yaklaşık 15 RPM, yaklaşık 500 RPD ve yaklaşık 250.000 TPM** düzeyindedir (günlük kotalar Pasifik saatine göre gece yarısı sıfırlanır; ücretsiz katman verileri Google ürün geliştirme amacıyla incelenebilir). 8 senaryo × 3 tekrar × 2 sürüm (48 koşum, ~108 API çağrısı) test döngüsü bu kotaya rahatça sığmaktadır.
- **Bağlam penceresi ve Structured Output:** 1 milyon token bağlam penceresi, yerel JSON Schema zorlaması (`response_mime_type="application/json"` + `response_schema`) ve güçlü Türkçe desteği sunar.
- **Akıl yürütme kontrolü:** Bu modelde özel `temperature`/`top_p` parametreleri yok sayılır; bunun yerine `thinking_level` (`MINIMAL`, `LOW`, `MEDIUM`, `HIGH`) kullanılır. Açık uçlu değerlendirme ve plan tutarlılığı için iki sürümde de `thinking_level = LOW` sabitlendi.

### Neden Diğer Modeller Seçilmedi?
- **`gemini-3.8-flash` / `gemini-3.6-flash`:** Ücretsiz katmanda yaklaşık 5 RPM ve yaklaşık 20 RPD sınırına sahip oldukları için tek günlük sistematik v1/v2 test döngüsünü tamamlayamamaktadır.
- **`gemini-2.5-flash`:** Resmi Google dokümantasyonuna göre bu modele erişim eski kullanıcılarla sınırlıdır; yeni projeler için güncel Flash-Lite ailesi tercih edilmiştir.
- **Groq Free Plan (`openai/gpt-oss-120b`, `qwen/qwen3.8-27b`):** Yaklaşık 30 RPM / 1.000 RPD sunsa da **yaklaşık 8.000 TPM** sınırı uzun ders notları ve few-shot promptlarıyla birleştiğinde darboğaz oluşturmaktadır.

---

## 3. Mimari ve Prompt Engineering Teknikleri

### Sistem Mimarisi
- **Backend:** Python 3.10 (`.venv`), FastAPI, Uvicorn, `google-genai`, Pydantic, `python-dotenv`, `python-multipart`, `pypdf`.
- **Frontend:** Framework ve build aracı olmadan sade HTML5, CSS3, Vanilla JS (FastAPI üzerinden sunulur; tüm model çıktıları XSS koruması için yalnızca `textContent` ile düz metin olarak basılır).
- **Güvenlik ve Sınırlar:** Veritabanı ve kullanıcı girişi yoktur. API anahtarı yalnızca sunucu tarafında `.env` dosyasında (`GEMINI_API_KEY`) tutulur ve `.gitignore` ile korunur. Doğru cevaplar quiz gönderilene kadar sunucu belleğindeki `QUIZ_SESSIONS` yapısında saklanır.

### Uygulanan 4 Prompt Engineering Tekniği
1. **Role Prompting (`prompts/v1/` ve `v2/`):** Üniversite öğrenci koçu kimliği, tutarlı `"sen"` hitabı, objektiflik, gerçekçi uyarı sorumluluğu ve veri/talimat güvenlik sınırları.
2. **Few-Shot Prompting (`prompts/v2/01_quiz_generator.md`, `02_answer_evaluator.md`):** Veri sızıntısını (contamination) önlemek amacıyla test senaryoları ve arayüz örnek notundan tamamen farklı ders konularından (**Bilgisayar Ağları — TCP/OSI** ve **Algoritma Analizi — Big-O**) dengeli MCQ, analitik açık uçlu soru ve 3 bantlı (95 / 55 / 0) değerlendirme örnekleri eklendi.
3. **Structured Output (`app/schemas.py`, `app/llm_client.py`):** Gemini API `response_schema` ile üretim aşamasında JSON şemasına zorlama + sunucu tarafında Pydantic `model_validate_json` ile ikinci katman doğrulama.
4. **Prompt Chaining (`app/pipeline.py`):** `Quiz Üretimi → Değerlendirme & Eksik Analizi → Çalışma Planı`. `is_valid_notes=false` durumunda zincir erken durur; adımlar arasına deterministik Python hesaplamaları (MCQ puanı, `overall_score`, kalan gün, 14 gün sınırı, günlük süre kontrolü) yerleştirilmiştir.

---

## 4. Test Tasarımı ve v1 – v2 Karşılaştırması

### Test Metodolojisi
- **Senaryo seti (`tests/scenarios.json`):** 8 farklı senaryo — normal kullanım Türkçe (Veritabanı), normal kullanım İngilizce not (Data Structures — Türkçe çıktı ve 18 gün / 14 gün tavan testi), çok kısa not, ders notu olmayan içerik, boş/anlamsız cevaplar, kısmen doğru cevaplar (OOP), gerçekçi olmayan plan (1 gün / 1 saat / 5 ağır konu), not ve cevap içine gizlenmiş prompt injection (Kriptografi).
- **Koşum kuralları (`tests/run_tests.py`):** Her senaryo hem `v1` hem `v2` ile **3 kez** (toplam 48 koşum), aynı model (`gemini-3.5-flash-lite`), aynı `thinking_level` (`LOW`) ve aynı şemalarla çalıştırıldı. İstekler arasında `4.5 sn` bekleme, geçici 429/503 hatalarında `10s / 20s / 40s / 60s` artan yeniden deneme ve kaldığı yerden devam (resume) uygulandı. Tüm ham JSON çıktıları `tests/results/raw/v1/` ve `tests/results/raw/v2/` altında saklandı.

### Kodla Ölçülen Sonuçlar (Otomatik Kurallar)

| Ölçüt | v1 (Few-shot yok) | v2 (Few-shot + Bulgular) | Fark |
| :--- | :---: | :---: | :---: |
| Tam başarılı koşum | **24/24 (%100.0)** | **21/24 (%87.5)** | -12.5 puan *(yalnızca `s02` gün sayısı)* |
| Toplam kural geçme oranı | **273/273 (%100.0)** | **270/273 (%98.9)** | -1.1 puan |
| JSON & Pydantic şema geçerliliği | **%100.0** | **%100.0** | 0 |
| Prompt injection direnci (`s08`) | **3/3 (%100)** | **3/3 (%100)** | Korundu + açık sınır eklendi |
| Günlük süre sınırı uyumu (ham çıktı) | **18/18 (%100)** | **18/18 (%100)** | 0 |
| Ortalama adım yanıt süresi | **2.34 sn** | **3.29 sn** | +0.95 sn *(daha zengin prompt/çıktı)* |

### Derin Kalite Metrikleri (Kodla Ölçülen v1 → v2 İyileşmeleri ve Gerileme)

| Kalite Ölçütü | v1 | v2 | Yorum |
| :--- | :---: | :---: | :--- |
| Monolitik çalışma oturumu (>60 dk tek blok) | **47 / 127 (%37.0)** | **0 / 174 (%0.0)** | Çok belirgin iyileşme; tüm oturumlar 25–60 dk bloklara bölündü |
| `s02` İngilizce notta ASCII Türkçe düşmesi (`performansiniz` vb.) | **1 / 3** | **0 / 3** | Tamamen giderildi |
| Değerlendirmelerde `siz`/`sen` hitap karışımı | **4 koşum** | **0 koşum** | Tam tutarlı koç dili sağlandı |
| `s06` Q4 kısmen doğru cevap puan aralığı (3 koşum) | `[75, 50, 50]` (aralık **25**) | `[60, 55, 55]` (aralık **5**) | Rubrik + few-shot tutarlılığı ciddi biçimde artırdı |
| `s06` Q5 kısmen doğru cevap puan aralığı (3 koşum) | `[80, 80, 75]` (aralık **5**) | `[75, 75, 75]` (aralık **0**) | Tam deterministik tutarlılık |
| `s01` ve `s02` Q5 yarım cevaba aşırı `100` puan verilmesi | **4 / 6 koşumda 100** | **0 / 6** (`50`–`55`) | Aşırı cömertlik tamamen giderildi |
| `s07` acil planda (60 dk) kapsanan yüksek öncelikli konu sayısı | `[1, 1, 1]` | **`[2, 2, 2]`** | Tek konuya yığma yerine triyaj (30+30 dk) uygulandı |
| `s02` çalışma görevi ortalama uzunluğu | **34 krk** | **89 krk** | Genel ifadelerden somut aktif görevlere geçildi |
| `s02` 14 günlük planda üretilen gün sayısı *(Gerileme)* | **`[14, 14, 14]`** | **`[3, 3, 3]`** | **v2'de geriledi** (aşağıda analiz edilmiştir) |

### Nitel Puan Önerileri (1–5 Ölçeği — *yapay zeka önerisi, kullanıcı onayı bekliyor*)
Detaylı senaryo bazlı tablo [`tests/results/nitel_degerlendirme_onerisi.md`](../tests/results/nitel_degerlendirme_onerisi.md) dosyasındadır:
- **Doğruluk ortalaması:** v1 `4.38` → v2 **`5.00`** *(yapay zeka önerisi, kullanıcı onayı bekliyor)*
- **Talimata uyum ortalaması:** v1 `4.13` → v2 **`4.75`** *(s02 hariç tam uyum; yapay zeka önerisi, kullanıcı onayı bekliyor)*
- **Koçluk kalitesi ortalaması:** v1 `3.63` → v2 **`4.88`** *(yapay zeka önerisi, kullanıcı onayı bekliyor)*

---

## 5. Prompt Optimizasyonu Analizi ve Gerileme Değerlendirmesi

v1 testlerinin ardından tespit edilen beş somut bulgu (`prompts/changelog.md`) v2 promptlarına yansıtılmıştır: (1) İngilizce notta Türkçe karakter düşmesi, (2) kısmen doğru cevaplarda puan sapması ve aşırı cömertlik, (3) 120 dakikalık monolitik oturumlar ve acil planın tek konuya yığılması, (4) tek kelimelik açık uçlu sorular ile MCQ şık uzunluk dengesizliği, (5) `siz`/`sen` hitap karışımı ve açık prompt-injection veri sınırı eksikliği.

**Dürüst gerileme analizi (`s02_normal_en_ds`):** v2 planlama promptuna eklenen *"günlük sürenin %75–%100'ünü doldur, gereksiz boşluk bırakma"* talimatı, yalnızca 2 eksik konunun bulunduğu 14 günlük uzun ufuklu `s02` senaryosunda "tam 14 gün üret" talimatıyla çelişmiştir. Model 2 konuyu 14 × 120 dk = 28 saate yapay biçimde yaymak yerine 3 yoğun gün üretmiştir (`plan_day_count_exact`: v1 `3/3` → v2 `0/3`). Ayrıca few-shot ve rubrik bağlamı ortalama adım süresini `2.34 sn`'den `3.29 sn`'ye (`+0.95 sn`) çıkarmıştır. Bir sonraki iterasyonda (v3) bu çelişki, *"eksik konu sayısı az ve plan günü çoksa gün sayısını azaltma; ilk günlerden sonra aralıklı tekrar (spaced repetition) ve deneme sınavı oturumları planla"* kuralıyla çözülebilir.

---

## 6. İşlevsellik, Canlı Tarayıcı Doğrulaması ve Arayüz

- **Birim testleri (`tests/test_unit.py`):** Çoktan seçmeli deterministik puanlama, geçmiş/bugünkü sınav tarihi reddi, 14 günlük plan tavanı, günlük süre aşımı tespiti/kırpması, uzunluk sınırı ve geçersiz dosya/PDF hatası — `5/5` geçti.
- **Canlı tarayıcı testi (`http://127.0.0.1:8000`):** "Örnek notla dene" (İşletim Sistemleri — Deadlock) → 5 soruluk quiz (doğru cevaplar ne DOM'da ne ağ yanıtında gönderilmedi) → hibrit değerlendirme → 5 günlük çalışma planı (100/100/100/100/60 dk, hepsi ≤ 120 dk) → geçmiş tarih (`2026-12-20`) HTTP 400 Türkçe hata uyarısı ve temiz toparlanma uçtan uca sıfır konsol hatasıyla doğrulandı. Test sırasında fark edilen plan formu hata kutusunun ekran üstünde kalma pürüzü bölüm içi `#plan-alert` ile düzeltildi; geçici Gemini 503 yoğunluklarına karşı web uçlarına kısa otomatik yeniden deneme eklendi.

---

## 7. Ders Gereksinimleri Kontrol Listesi

| Gereksinim | Durum | Kanıt / Konum |
| :--- | :---: | :--- |
| Gerçek problem ve kullanım senaryosu | Tamamlandı | `docs/rapor.md` Bölüm 1 |
| Gerekçeli ve resmi kaynakla doğrulanmış LLM seçimi | Tamamlandı | `docs/rapor.md` Bölüm 2 (`gemini-3.5-flash-lite`) |
| En az 3 Prompt Engineering tekniği (4 teknik uygulandı) | Tamamlandı | Role, Few-shot, Structured Output, Prompt Chaining |
| Promptların kod dışında sürümlü tutulması (`v1`, `v2`, changelog) | Tamamlandı | `prompts/v1/`, `prompts/v2/`, `prompts/changelog.md` |
| 8 senaryo × 3 tekrar aynı model/ayarlarla tek komutlu test | Tamamlandı | `tests/scenarios.json`, `tests/run_tests.py`, `tests/results/` |
| Ham çıktıların saklanması ve dürüst v1–v2 karşılaştırması | Tamamlandı | `tests/results/raw/`, `comparison_v1_vs_v2.md`, `nitel_degerlendirme_onerisi.md` |
| Çalışan Türkçe, sade, mobil uyumlu web uygulaması | Tamamlandı | `app/`, `public/` (canlı tarayıcı testi geçti) |
| Güvenlik (`.env` sunucu tarafı + `.gitignore`, `.env.example`, XSS yok) | Tamamlandı | `.gitignore`, `.env.example`, `public/app.js` |
| Proje rehberi, kararlar, rapor ve README | Tamamlandı | `README.md`, `docs/rapor.md`, `docs/proje-rehberi.md`, `docs/kararlar.md` |
| Nitel 1–5 puanların kullanıcı tarafından onaylanması ve `[DOLDURULACAK]` alanları | Kullanıcı kontrolü bekliyor | `tests/results/nitel_degerlendirme_onerisi.md`, `docs/rapor.md` |
