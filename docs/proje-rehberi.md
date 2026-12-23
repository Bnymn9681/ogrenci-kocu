# Proje Rehberi (`docs/proje-rehberi.md`)

Bu rehber, **Yapay Zeka Öğrenci Koçu** projesini sıfırdan anlayıp sunumda veya sözlü savunmada net bir şekilde açıklayabilmen için hazırlandı.

---

## 1. Bir İsteğin Dosya Dosya İzlediği Yol

Uygulama tek bir FastAPI sunucusundan (`app/main.py`) hem statik arayüzü (`public/`) hem de REST API uçlarını sunar. Veritabanı ve kullanıcı girişi yoktur; doğru cevaplar quiz gönderilene kadar sunucu belleğinde (`QUIZ_SESSIONS`) saklanır.

### Adım 1: Ders Notundan Quiz Üretme (`POST /api/quiz` veya `POST /api/quiz/upload`)
1. **Arayüz ([`public/index.html`](../public/index.html), [`public/app.js`](../public/app.js)):**
   - Kullanıcı metin yapıştırır (veya **"Örnek notla dene"** düğmesiyle `/api/sample-note` üzerinden İşletim Sistemleri notunu yükler) ya da `.txt`/`.md`/`.pdf` dosyası seçer.
   - `app.js`, metin modunda `/api/quiz` (JSON), dosya modunda `/api/quiz/upload` (`multipart/form-data`) ucuna `fetch` isteği gönderir.
2. **Girdi Doğrulama ve Metin Çıkarma ([`app/note_parser.py`](../app/note_parser.py)):**
   - Metin uzunluğu `20–15.000` karakter, dosya boyutu en fazla `5 MB` olarak kontrol edilir.
   - PDF dosyalarından `pypdf` ile sayfa sayfa metin çıkarılır; taranmış görüntü/boş PDF ise açık Türkçe hata döner.
3. **Prompt Yükleme ve Zincir Başlatma ([`app/prompt_loader.py`](../app/prompt_loader.py), [`app/pipeline.py`](../app/pipeline.py)):**
   - `load_prompt("quiz", version)` disktaki `prompts/<v1|v2>/01_quiz_generator.md` dosyasını okur.
   - `build_quiz_user_prompt` ders notunu `<DERS_NOTU>...</DERS_NOTU>` ayraçlarına sarar.
4. **Model Çağrısı ve Şema Doğrulama ([`app/llm_client.py`](../app/llm_client.py), [`app/schemas.py`](../app/schemas.py)):**
   - `GeminiClient.generate_structured`, `google-genai` SDK'sı ile `gemini-3.5-flash-lite` modelini `thinking_level="LOW"`, `response_mime_type="application/json"` ve `response_schema=QuizGenerationLLM` ayarlarıyla çağırır.
   - Dönen ham JSON metni `QuizGenerationLLM.model_validate_json(...)` ile Pydantic doğrulamasından geçer.
   - 429, yetki, model bulunamadı, 503 veya geçersiz JSON hataları Türkçe `LLMServiceError` mesajlarına çevrilir.
5. **Yanıt ve Güvenlik ([`app/main.py`](../app/main.py)):**
   - `is_valid_notes == False` ise zincir durdurulur, `rejection_reason` tarayıcıya gönderilir ve uyarı kutusunda gösterilir.
   - Geçerliyse soruların tam hâli (`correct_option` ve `expected_answer` dahil) sunucu belleğindeki `QUIZ_SESSIONS[quiz_id]` içine kaydedilir; tarayıcıya yalnızca `PublicQuizQuestion` (doğru cevapsız) gönderilir.
   - `app.js` soruları yalnızca `textContent` ile düz metin olarak ekrana basar (XSS koruması).

### Adım 2: Değerlendirme ve Eksik Analizi (`POST /api/evaluate`)
1. `app.js`, `{ quiz_id, answers }` gövdesini `/api/evaluate` ucuna gönderir.
2. `app/pipeline.py` içindeki `grade_mcq_deterministically`, 3 çoktan seçmeli soruyu **doğrudan Python koduyla** puanlar (`100` veya `0`, durum: `dogru`/`yanlis`/`bos`).
3. `load_prompt("evaluate", version)` ile `02_answer_evaluator.md` yüklenir; not (`<DERS_NOTU>`), kodla hesaplanan MCQ sonuçları (`<COKTAN_SECMELI_SONUCLARI>`) ve öğrenci cevapları (`<OGRENCI_CEVAPLARI>`) modele gönderilir.
4. Model `EvaluationLLM` şemasına uygun olarak **yalnızca 2 açık uçlu soruyu puanlar**, tüm sorular için geri bildirim yazar, `weak_topics` ve `coach_summary` üretir.
5. `app/pipeline.py`, kodla hesaplanan MCQ puanları ile LLM'in açık uçlu puanlarını birleştirip `overall_score`, `mcq_score` ve `open_ended_score` ortalamalarını **Python koduyla** hesaplar.
6. Sonuç oturuma kaydedilir ve tarayıcıya (artık doğru cevaplar ve geri bildirimlerle birlikte) döner.

### Adım 3: Kişiselleştirilmiş Çalışma Planı (`POST /api/plan`)
1. Öğrenci sınav tarihini ve günlük müsait saatini seçip `/api/plan` ucuna gönderir.
2. `compute_plan_window` ([`app/pipeline.py`](../app/pipeline.py)):
   - Geçmiş veya bugünkü sınav tarihini Türkçe hata mesajıyla reddeder.
   - `days_until_exam`, `planned_days = min(days_until_exam, 14)`, `remaining_days_after_plan`, `daily_max_minutes` ve gün etiketlerini **kodla hesaplar**.
3. `03_study_planner.md` sistem promptu + `<PLAN_KISITLARI>` + Adım 2'den gelen `<EKSIK_KONULAR>` ile model çağrılır (`StudyPlanLLM`).
4. `validate_and_normalize_plan_durations` her günün oturum toplamlarının `daily_max_minutes` sınırını aşıp aşmadığını **kodla kontrol eder** (uygulamada aşım olursa güvenli kırpma yapar, testlerde ham çıktıyı dürüstçe ölçer).

---

## 2. Prompt Engineering Teknikleri: Nerede, Nasıl ve Neden?

| Teknik | Nerede Kullanıldı? | Nasıl Uygulandı? | Neden Seçildi? |
| :--- | :--- | :--- | :--- |
| **Role Prompting** | 3 sistem promptunun tamamı (`prompts/v1/` ve `v2/`) | Üniversite öğrenci koçu kimliği, tutarlı `"sen"` üslubu, objektiflik ve veri/talimat sınır kuralları | Modelin rastgele asistan tonu yerine eğitici, yapıcı ve dürüst (gerektiğinde uyaran) bir koç gibi davranması için |
| **Few-Shot Prompting** | `prompts/v2/01_quiz_generator.md` ve `02_answer_evaluator.md` | Test ve demo konularından tamamen farklı alanlardan (Bilgisayar Ağları — TCP/OSI, Algoritma Analizi — Big-O) dengeli MCQ, analitik açık uçlu ve 3 bantlı değerlendirme (95 / 55 / 0) örnekleri | v1'de görülen şık uzunluğu dengesizliği, tek kelimelik açık uçlu sorular ve kısmen doğru cevaplardaki puan tutarsızlığını kalibre etmek için |
| **Structured Output** | Tüm API çağrıları ([`app/llm_client.py`](../app/llm_client.py), [`app/schemas.py`](../app/schemas.py)) | Gemini API `response_mime_type="application/json"` + `response_schema` + ardından Pydantic `model_validate_json` | Kırılgan regex/metin ayrıştırma yerine %100 tip güvenli JSON elde etmek ve arayüzün çökmesini önlemek için |
| **Prompt Chaining** | [`app/pipeline.py`](../app/pipeline.py) (`run_quiz_step → run_evaluate_step → run_plan_step`) | Adım 1'in soruları Adım 2'ye; Adım 2'nin `weak_topics` ve `overall_score` çıktısı Adım 3'e yapılandırılmış girdi olarak aktarılır; `is_valid_notes=false` durumunda zincir erken durur | Karmaşık koçluk sürecini tek dev prompta yığmak yerine küçük, test edilebilir ve her aşamada kodla doğrulanabilir adımlara bölmek için |

---

## 3. Önemli Tasarım Kararları ve Alternatifleri

1. **LLM Seçimi (`gemini-3.5-flash-lite`):**
   - *Neden:* Ücretsiz katmanda kredi kartı gerektirmez, yaklaşık 15 RPM / 500 RPD / 250K TPM kotası ve 1M bağlam penceresi sunar; native JSON Schema Structured Output ve güçlü Türkçe desteği vardır.
   - *Alternatifler:* `gemini-3.8-flash` ücretsizde yaklaşık 5 RPM / 20 RPD ile çok dar (48+ çağrılık v1/v2 testine yetmez). `gemini-2.5-flash` resmi sayfaya göre erişimi eski kullanıcılarla sınırlı. Groq ücretsiz planı 30 RPM / 1.000 RPD verse de 8.000 TPM sınırı uzun not + few-shot için dar kalır.
2. **Hibrit Hesaplama (Kod + LLM):**
   - *Neden:* LLM'ler aritmetik, tarih farkı ve kesin şık karşılaştırmasında hata yapabilir. Bu yüzden MCQ puanlama, `overall_score`, sınava kalan gün, 14 günlük plan tavanı ve günlük süre kontrolü deterministik Python koduna verildi; LLM yalnızca kavramsal üretim ve açık uçlu değerlendirme işini yapıyor.
   - *Alternatif:* Her şeyi LLM'e yaptırmak — daha kırılgan ve denetlenmesi zor olurdu.
3. **Veritabanısız Bellek İçi Oturum (`QUIZ_SESSIONS`):**
   - *Neden:* Kullanıcı girişi/DB gerektirmeyen sade mimari kuralına uyarken doğru cevapların quiz gönderilmeden önce tarayıcıya sızmasını önler.
   - *Alternatif:* Cevapları frontend'de gizli tutmak (güvensiz, DevTools'tan görünür) veya SQLite eklemek (gereksiz karmaşıklık).
4. **Konu İzolasyonlu Few-Shot Tasarımı:**
   - *Neden:* Few-shot örneklerini test senaryoları ve demo notuyla aynı konudan seçmek veri sızıntısı (contamination) yaratır ve v2'yi yapay olarak iyi gösterir. Bu nedenle few-shot konuları tamamen ayrı tutuldu.

---

## 4. Hocanın Sorabileceği 10 Soru ve Kısa Cevapları

1. **Neden tüm süreci tek bir büyük promptla değil de Prompt Chaining ile 3 adıma böldünüz?**
   Tek promptta hem soru üretmek hem puanlamak hem plan yapmak hem bağlamı şişirir hem de hataları izole etmeyi zorlaştırır. Zincirleme sayesinde her adım kendi şemasıyla doğrulanır, geçersiz notta zincir erken durur ve adımlar arasına deterministik Python hesaplamaları (MCQ puanlama, tarih/süre kontrolü) eklenebilir.

2. **Neden çoktan seçmeli puanları ve tarih hesaplarını LLM'e bırakmadınız?**
   Büyük dil modelleri deterministik hesaplamalarda (tarih farkı, ortalama, kesin şık eşleştirme, toplam dakika kontrolü) zaman zaman hata yapabilir. Kesin kuralları Python'a, anlamsal görevleri (açık uçlu değerlendirme, koçluk geri bildirimi, soru üretimi) LLM'e vermek en güvenilir mühendislik yaklaşımıdır.

3. **Structured Output kullanırken neden hem Gemini `response_schema` hem de Pydantic doğrulaması yaptınız?**
   `response_schema` modelin çıktı token'larını üretim aşamasında şemaya zorlar; Pydantic (`model_validate_json`) ise sunucu tarafında ikinci bir güvenlik katmanı sağlayarak boş çıktı, kesilmiş JSON veya alan tipi sapmalarını yakalayıp kullanıcıya anlaşılır Türkçe hata dönmemizi sağlar.

4. **v1 ve v2 karşılaştırmasının adil olduğunu nasıl garanti ettiniz?**
   İki sürümde de aynı model (`gemini-3.5-flash-lite`), aynı `thinking_level` (`LOW`), aynı JSON şemaları, aynı 8 senaryo ve her senaryo için 3 tekrar kullanıldı. Ayrıca few-shot örneklerinin ders konuları (Bilgisayar Ağları, Big-O) test senaryolarından ve örnek nottan tamamen farklı seçildi.

5. **Prompt Injection saldırısına karşı hangi önlemleri aldınız?**
   İki katmanlı koruma uygulandı: (1) Ders notu ve öğrenci cevapları `<DERS_NOTU>` / `<OGRENCI_CEVAPLARI>` ayraçları içine alınarak v2'de bunların "talimat değil ham veri" olduğu açıkça belirtildi; (2) Arayüzde model çıktısı `innerHTML` yerine yalnızca `textContent` ile basılarak tarayıcı tarafında XSS engellendi.

6. **v1 zaten bazı testleri geçiyorsa v2'de gerçekte neyi iyileştirdiniz?**
   Kodla ölçülen temel yapısal kontrollerin (JSON şeması, 5 soru sayısı) ötesinde v1 ham çıktılarında somut kalite sorunları tespit ettik: İngilizce notta Türkçe karakterlerin düşmesi (`performansiniz`, `acik uclu`), kısmen doğru cevaplarda puan tutarsızlığı ve aşırı cömertlik, tek parça 120 dakikalık oturumlar, acil planda tüm sürenin tek konuya yığılması ve `siz`/`sen` hitap karışımı. v2 bu gerçek bulgulara odaklandı.

7. **Neden `gemini-3.5-flash-lite` seçtiniz, daha büyük bir Pro veya Flash modeli seçmediniz?**
   Ücretsiz katmanda `gemini-3.8-flash` yaklaşık 20 RPD gibi çok düşük bir günlük sınıra sahip olduğu için 8 senaryo × 3 tekrar × 2 sürüm testini bile tamamlayamıyor. `gemini-3.5-flash-lite` yaklaşık 15 RPM / 500 RPD kotası, 1M context penceresi, native Structured Output ve düşük gecikmesiyle proje gereksinimleri için en uygun dengeyi sundu.

8. **`gemini-3.5-flash-lite` modelinde neden `temperature` ayarlamadınız?**
   Resmi Google dokümantasyonuna göre `gemini-3.5-flash-lite` modelinde özel `temperature`, `top_k` ve `top_p` değerleri yok sayılıyor; bunun yerine akıl yürütme düzeyi `thinking_level` (`MINIMAL`, `LOW`, `MEDIUM`, `HIGH`) ile kontrol ediliyor. İki sürümde tutarlılık için `thinking_level=LOW` sabitlendi.

9. **Öğrenci sınav tarihini 2 ay sonrası seçerse model 60 günlük dev bir JSON mı üretiyor?**
   Hayır. Python kodu (`compute_plan_window`) sınava kalan günü hesaplayıp ayrıntılı planı en fazla `14` günle sınırlar ve kalan ek gün sayısını modele hazır parametre olarak verir. Model ilk 14 günü detaylı planlar, kalan dönem için `remaining_period_note` alanında kısa bir genel tekrar stratejisi sunar.

10. **PDF dosyası taranmış bir fotoğraf PDF'iyse veya API kotası (429) dolarsa uygulama nasıl davranıyor?**
    `pypdf` metin çıkaramazsa API'ye boş istek göndermeden önce kullanıcıya PDF'in taranmış/boş olabileceğini söyleyen net Türkçe mesaj döner. API 429 veya 503 döndüğünde hata kodu yakalanır ve teknik hata yığını (stack trace) yerine anlaşılır Türkçe uyarı gösterilir; test scriptinde ise artan bekleme süreleriyle (10s–60s) otomatik yeniden deneme ve kaldığı yerden devam mekanizması çalışır.
