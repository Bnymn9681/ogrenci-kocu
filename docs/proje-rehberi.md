# Proje Rehberi (`docs/proje-rehberi.md`)

Bu rehber, **Yapay Zeka Öğrenci Koçu** projesini sıfırdan anlayıp sunumda veya sözlü savunmada net bir şekilde açıklayabilmen için hazırlandı.

---

## 1. Bir İsteğin Dosya Dosya İzlediği Yol

Uygulama tek bir FastAPI sunucusundan (`app/main.py`) hem statik arayüzü (`public/`) hem de REST API uçlarını sunar. Veritabanı ve kullanıcı girişi yoktur; doğru cevaplar quiz gönderilene kadar sunucu belleğinde (`QUIZ_SESSIONS`) saklanır. Varsayılan prompt sürümü `v3`'tür (`app/config.py`).

### Adım 1: Ders Notundan Quiz Üretme (`POST /api/quiz` veya `POST /api/quiz/upload`)
1. **Arayüz ([`public/index.html`](../public/index.html), [`public/app.js`](../public/app.js)):**
   - Kullanıcı metin yapıştırır (veya **"Örnek notla dene"** düğmesiyle `/api/sample-note` üzerinden İşletim Sistemleri notunu yükler) ya da `.txt`/`.md`/`.pdf` dosyası seçer.
   - `app.js`, metin modunda `/api/quiz` (JSON), dosya modunda `/api/quiz/upload` (`multipart/form-data`) ucuna `fetch` isteği gönderir.
2. **Girdi Doğrulama ve Metin Çıkarma ([`app/note_parser.py`](../app/note_parser.py)):**
   - Metin uzunluğu `20–15.000` karakter, dosya boyutu en fazla `5 MB` olarak kontrol edilir.
   - PDF dosyalarından `pypdf` ile sayfa sayfa metin çıkarılır; taranmış görüntü/boş PDF ise açık Türkçe hata döner.
3. **Prompt Yükleme ve Zincir Başlatma ([`app/prompt_loader.py`](../app/prompt_loader.py), [`app/pipeline.py`](../app/pipeline.py)):**
   - `load_prompt("quiz", version)` diskteki `prompts/<v1|v2|v3>/01_quiz_generator.md` dosyasını okur.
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
4. **Kodla iki katmanlı doğrulama ([`app/pipeline.py`](../app/pipeline.py)):**
   - `validate_plan_day_structure`: `daily_plan` uzunluğunun `planned_days` ile eşleştiğini, `day` numaralarının `1..planned_days` eksiksiz/tekrarsız olduğunu ve her günde ≥1 oturum bulunduğunu kontrol eder. Web uygulamasında (`retry_on_incomplete_days=True`) eksiklik varsa plan **1 kez yeniden üretilir**; yine eksik kalırsa Türkçe uyarı (`day_count_warning`) ile gösterilir. Test scripti (`retry_on_incomplete_days=False`) ilk ham çıktıyı ölçer.
   - `validate_and_normalize_plan_durations`: her günün oturum toplamlarının `daily_max_minutes` sınırını aşıp aşmadığını kodla kontrol eder (uygulamada aşım olursa güvenli kırpma yapar, testlerde ham çıktıyı dürüstçe ölçer).

---

## 2. Prompt Engineering Teknikleri: Nerede, Nasıl ve Neden?

| Teknik | Nerede Kullanıldı? | Nasıl Uygulandı? | Neden Seçildi? |
| :--- | :--- | :--- | :--- |
| **Role Prompting** | 3 sistem promptunun tamamı (`prompts/v1/`, `v2/`, `v3/`) | Üniversite öğrenci koçu kimliği, tutarlı `"sen"` üslubu, objektiflik ve veri/talimat sınır kuralları | Modelin rastgele asistan tonu yerine eğitici, yapıcı ve dürüst (gerektiğinde uyaran) bir koç gibi davranması için |
| **Few-Shot Prompting** | `prompts/v2/` ve `v3/` (`01_quiz_generator.md`, `02_answer_evaluator.md`) | Test ve demo konularından tamamen farklı alanlardan (Bilgisayar Ağları — TCP/OSI, Algoritma Analizi — Big-O) dengeli MCQ, analitik açık uçlu ve 3 bantlı değerlendirme (95 / 55 / 0) örnekleri | v1'de görülen şık uzunluğu dengesizliği, tek kelimelik açık uçlu sorular ve sabit sorulu `s06`'daki puan sapmasını kalibre etmek için |
| **Structured Output** | Tüm API çağrıları ([`app/llm_client.py`](../app/llm_client.py), [`app/schemas.py`](../app/schemas.py)) | Gemini API `response_mime_type="application/json"` + `response_schema` + ardından Pydantic `model_validate_json` | Kırılgan regex/metin ayrıştırma yerine tip güvenli JSON elde etmek ve arayüzün çökmesini önlemek için |
| **Prompt Chaining** | [`app/pipeline.py`](../app/pipeline.py) (`run_quiz_step → run_evaluate_step → run_plan_step`) | Adım 1'in soruları Adım 2'ye; Adım 2'nin `weak_topics` ve `overall_score` çıktısı Adım 3'e yapılandırılmış girdi olarak aktarılır; `is_valid_notes=false` durumunda zincir erken durur | Karmaşık koçluk sürecini tek dev prompta yığmak yerine küçük, test edilebilir ve her aşamada kodla doğrulanabilir adımlara bölmek için |

---

## 3. Önemli Tasarım Kararları ve Alternatifleri

1. **LLM Seçimi (`gemini-3.5-flash-lite`):**
   - *Neden:* Ücretsiz katmanda kredi kartı gerektirmez, yaklaşık 15 RPM / 500 RPD / 250K TPM kotası ve 1M bağlam penceresi sunar; native JSON Schema Structured Output ve güçlü Türkçe desteği vardır.
   - *Alternatifler:* `gemini-3.8-flash` ücretsizde yaklaşık 5 RPM / 20 RPD ile çok dar. `gemini-2.5-flash` resmi sayfaya göre erişimi eski kullanıcılarla sınırlı. Groq ücretsiz planı 30 RPM / 1.000 RPD verse de yaklaşık 8.000 TPM sınırı uzun not + few-shot için dar kalır.
2. **Hibrit Hesaplama (Kod + LLM):**
   - *Neden:* LLM'ler aritmetik, tarih farkı, gün sırası ve kesin şık karşılaştırmasında hata yapabilir. Kesin kuralları Python'a, anlamsal görevleri LLM'e vermek çok daha güvenilirdir.
3. **v1 → v2 → v3 İteratif Optimizasyon ve Dürüst Ölçüm:**
   - v2'de eklenen `%75–%100 doluluk` talimatı `s02`'de 14 gün yerine 3 gün üretilmesine yol açtı; bu gerileme gizlenmeden raporlandı ve `v3`'te yalnızca `03_study_planner.md` güncellenerek (günlük süre hedef değil üst sınır + aralıklı tekrar dağılımı + JSON öncesi kontrol) giderildi. Ayrıca ek kalite ölçütlerinin v1 sonrası belirlendiği ve 3 tekrarın küçük örneklem olduğu raporda açıkça not edildi.
4. **Konu İzolasyonlu Few-Shot Tasarımı:**
   - Few-shot örnekleri (Bilgisayar Ağları, Big-O) test senaryoları ve demo notundan (İşletim Sistemleri) tamamen ayrı tutularak veri sızıntısı önlendi.

---

## 4. Hocanın Sorabileceği 10 Soru ve Kısa Cevapları

1. **Neden tüm süreci tek bir büyük promptla değil de Prompt Chaining ile 3 adıma böldünüz?**
   Tek promptta hem soru üretmek hem puanlamak hem plan yapmak hem bağlamı şişirir hem hataları izole etmeyi zorlaştırır. Zincirleme sayesinde her adım kendi şemasıyla doğrulanır, geçersiz notta zincir erken durur ve adımlar arasına deterministik Python hesaplamaları (MCQ puanlama, tarih/süre/gün sırası kontrolü) eklenebilir.

2. **Neden çoktan seçmeli puanları ve tarih hesaplarını LLM'e bırakmadınız?**
   Büyük dil modelleri deterministik hesaplamalarda zaman zaman hata yapabilir. Kesin kuralları Python'a, anlamsal görevleri (açık uçlu değerlendirme, koçluk geri bildirimi, soru üretimi) LLM'e vermek en güvenilir mühendislik yaklaşımıdır.

3. **v2'de neden gerileme yaşadınız ve v3'te bunu nasıl çözdünüz?**
   v2'deki planlama promptuna eklediğimiz *"günlük sürenin %75–%100'ünü doldur, gereksiz boşluk bırakma"* talimatı, yalnızca 2 eksik konunun bulunduğu 14 günlük `s02` senaryosunda *"tam 14 gün üret"* kuralıyla çelişti ve model 3 gün üretti. v3'te quiz ve değerlendirme promptlarına dokunmadan yalnızca planlayıcıda günlük sürenin üst sınır olduğunu, az konuda kalan günlere aralıklı tekrar/soru çözme dağıtılacağını belirttik; bu testlerde 14 gün uyumu 3/3 olarak geri kazanıldı ve ek olarak uygulama tarafında 1 kez yeniden üretme + Türkçe uyarı koruması eklendi.

4. **Testlerde uygulama içi yeniden üretme koruması v3 sonuçlarını yapay olarak iyileştirdi mi?**
   Hayır. `tests/run_tests.py` bilerek `retry_on_incomplete_days=False` ve `adjust_overflow=False` parametreleriyle çalışır; yani testler modelin **ilk ham çıktısını** ölçer. Yeniden üretme ve süre kırpması yalnızca son kullanıcıya sunulan web API uçlarında (`app/main.py`) devreye girer.

5. **v1, v2 ve v3 karşılaştırmasının adil olduğunu nasıl garanti ettiniz?**
   Üç sürümde de aynı model (`gemini-3.5-flash-lite`), aynı `thinking_level` (`LOW`), aynı JSON şemaları, aynı 8 senaryo ve 3 tekrar kullanıldı. Önceki sürümlerin ham dosyaları değiştirilmedi. Few-shot örneklerinin ders konuları test senaryolarından ve örnek nottan tamamen ayrı seçildi. Ayrıca değerlendirme kıyaslamasında her sürümün kendi quizini ürettiği `s01`/`s02` yerine sabit sorulu `s06` asıl kanıt olarak kullanıldı.

6. **Prompt Injection saldırısına karşı ne yaptınız, testte sürümler arası fark çıktı mı?**
   Ders notu ve öğrenci cevapları `<DERS_NOTU>` / `<OGRENCI_CEVAPLARI>` ayraçlarına alındı, v2/v3'te bunların talimat değil ham veri olduğu açıkça belirtildi ve arayüzde XSS'e karşı yalnızca `textContent` kullanıldı. Testlerde `v1`, `v2` ve `v3`'ün üçü de `s08` senaryosunda 3/3 başarılı oldu; yani bu modelde sürümler arasında injection direnci farkı gözlenmedi, ancak açık veri sınırı savunma derinliği olarak korundu.

7. **Neden `gemini-3.5-flash-lite` seçtiniz, daha büyük bir model seçmediniz?**
   Ücretsiz katmanda `gemini-3.8-flash` yaklaşık 20 RPD gibi çok düşük günlük sınıra sahip olduğu için sistematik çoklu sürüm testine yetmiyor. `gemini-3.5-flash-lite` yaklaşık 15 RPM / 500 RPD kotası, 1M context penceresi, native Structured Output ve düşük gecikmesiyle proje gereksinimleri için en uygun dengeyi sundu.

8. **`gemini-3.5-flash-lite` modelinde neden `temperature` ayarlamadınız?**
   Resmi Google dokümantasyonuna göre bu modelde özel `temperature`, `top_k` ve `top_p` değerleri yok sayılıyor; bunun yerine akıl yürütme düzeyi `thinking_level` ile kontrol ediliyor. Tüm sürümlerde tutarlılık için `thinking_level=LOW` sabitlendi.

9. **Öğrenci sınav tarihini 18 gün veya 2 ay sonrası seçerse sistem nasıl davranıyor?**
   `compute_plan_window` sınava kalan günü kodla hesaplayıp ayrıntılı planı en fazla `14` günle sınırlar, kalan ek gün sayısını modele hazır verir. Model ilk 14 günü detaylı planlar, kalan günler için `remaining_period_note` alanında genel tekrar önerisi sunar. Bunu tarayıcıda 18 gün sonraki sınav tarihiyle canlı doğruladık.

10. **Testlerinizin temel metodolojik sınırlılıkları nelerdir?**
    Üç temel sınırlılık var: (1) Ek kalite ölçütleri v1 çıktıları görüldükten sonra (post-hoc) tanımlandı; (2) senaryo başına 3 tekrar istatistiksel açıdan küçük bir örneklemdir; (3) `s01`/`s02`'de her sürüm farklı sorular ürettiği için değerlendirme puanı kıyaslaması yalnızca sabit sorulu `s06`'ya dayandırılabilir. Bu sınırlılıkların tamamı raporda şeffaf biçimde yer alır.
