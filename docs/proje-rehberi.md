# Proje Rehberi (`docs/proje-rehberi.md`)

Bu rehber, **Yapay Zeka Destekli Öğrenci Koçu** projesini sıfırdan anlayıp sunumda veya sözlü savunmada net bir şekilde açıklayabilmen için hazırlandı.

---

## 1. Bir İsteğin Dosya Dosya İzlediği Yol

Uygulama tek bir FastAPI sunucusundan (`app/main.py`) hem statik arayüzü (`public/`) hem de REST API uçlarını sunar. Veritabanı ve kullanıcı girişi yoktur; doğru cevaplar quiz gönderilene kadar sunucu belleğinde (`QUIZ_SESSIONS`) saklanır. Varsayılan prompt sürümü `v3`'tür (`app/config.py`).

### Adım 1: Ders Notundan Quiz Üretme (`POST /api/quiz` veya `POST /api/quiz/upload`)
1. **Arayüz ([`public/index.html`](../public/index.html), [`public/app.js`](../public/app.js)):**
   - Kullanıcı metin yapıştırır (veya **"Örnek notla dene"** düğmesiyle `/api/sample-note` üzerinden İşletim Sistemleri notunu yükler) ya da `.txt`/`.md`/`.pdf` dosyası seçer.
   - `app.js`, metin modunda `/api/quiz` (JSON), dosya modunda `/api/quiz/upload` (`multipart/form-data`) ucuna `fetch` isteği gönderir. `/api/quiz/upload` dosyayı okuduktan sonraki PDF ayrıştırma ve model çağrısını `run_in_threadpool` ile çalıştırarak olay döngüsünü bloklamaz.
2. **Girdi Doğrulama ve Metin Çıkarma ([`app/note_parser.py`](../app/note_parser.py)):**
   - Metin uzunluğu `20–15.000` karakter, dosya boyutu en fazla `5 MB` olarak kontrol edilir.
   - PDF dosyalarından `pypdf` ile sayfa sayfa metin çıkarılır; taranmış görüntü/boş PDF ise açık Türkçe hata döner.
3. **Prompt Yükleme ve Zincir Başlatma ([`app/prompt_loader.py`](../app/prompt_loader.py), [`app/pipeline.py`](../app/pipeline.py), [`app/text_quality.py`](../app/text_quality.py)):**
   - `load_prompt("quiz", version)` diskteki `prompts/<v1|v2|v3>/01_quiz_generator.md` dosyasını okur ve ders notunu `<DERS_NOTU>...</DERS_NOTU>` ayraçlarına sarar.
   - Web uygulamasında (`retry_on_ascii_turkish=True`) model quizi neredeyse tamamen ASCII Türkçe üretirse (`agacinda`, `dugumlerin` gibi), sistem quizi **1 kez yeniden üretir**; yine düzelmezse quizi Türkçe bir uyarıyla (`turkish_warning`) gösterir. Test scripti (`retry_on_ascii_turkish=False`) ilk ham çıktıyı ölçer.
4. **Model Çağrısı ve Hata Yönetimi ([`app/llm_client.py`](../app/llm_client.py), [`app/schemas.py`](../app/schemas.py)):**
   - `GeminiClient.generate_structured`, `google-genai` SDK'sı ile `gemini-3.5-flash-lite` modelini `thinking_level="LOW"`, `response_mime_type="application/json"` ve `response_schema=QuizGenerationLLM` ayarlarıyla çağırır, ardından `model_validate_json` ile Pydantic doğrulaması yapar.
   - `_map_exception`, hataları öncelikle SDK istisnasının HTTP durum koduna (`404`, `429`, `503`, `400/401/403`) ve bağlantı istisnalarına göre ayırır; mesaj metninde `generateContent` geçtiği için 404 hatasını yanlışlıkla 429 saymaz.
5. **Yanıt ve Güvenlik ([`app/main.py`](../app/main.py)):**
   - `is_valid_notes == False` ise zincir durdurulur ve `rejection_reason` gösterilir.
   - Geçerliyse doğru cevaplar sunucu belleğindeki `QUIZ_SESSIONS[quiz_id]` içinde saklanır; tarayıcıya yalnızca `PublicQuizQuestion` (doğru cevapsız) gönderilir. `app.js` tüm çıktıları `textContent` ile düz metin olarak basar (XSS koruması).

### Adım 2: Değerlendirme ve Eksik Analizi (`POST /api/evaluate`)
1. `app.js`, `{ quiz_id, answers }` gövdesini `/api/evaluate` ucuna gönderir.
2. `grade_mcq_deterministically` ([`app/pipeline.py`](../app/pipeline.py)), 3 çoktan seçmeli soruyu **Python koduyla** puanlar (`100` veya `0`, durum: `dogru`/`yanlis`/`bos`).
3. `02_answer_evaluator.md` ile model çağrılır; model **yalnızca 2 açık uçlu soruyu puanlar**, tüm sorulara geri bildirim yazar, `weak_topics` ve `coach_summary` üretir.
4. `overall_score`, `mcq_score` ve `open_ended_score` ortalamaları **Python koduyla** hesaplanır.

### Adım 3: Kişiselleştirilmiş Çalışma Planı (`POST /api/plan`)
1. Öğrenci sınav tarihini ve günlük müsait saatini (`0,5–12` saat — arayüz, Pydantic şeması ve pipeline doğrulaması aynı `0,5` alt sınırını kullanır) seçip `/api/plan` ucuna gönderir.
2. `compute_plan_window` geçmiş/bugünkü tarihi reddeder; `days_until_exam`, `planned_days = min(days_until_exam, 14)`, `remaining_days_after_plan`, `daily_max_minutes` ve gün etiketlerini **kodla hesaplar**.
3. `03_study_planner.md` ile model çağrılır; ardından iki kod koruması çalışır:
   - `validate_plan_day_structure`: gün sayısını, `1..planned_days` eksiksiz/tekrarsız sırasını ve her günde ≥1 oturum bulunduğunu kontrol eder (web uygulamasında eksiklik varsa 1 kez yeniden üretilir, yine eksikse Türkçe uyarı gösterilir; test scripti ilk ham çıktıyı ölçer).
   - `validate_and_normalize_plan_durations`: her günün oturum toplamının günlük üst sınırı aşmadığını kontrol eder.

---

## 2. Prompt Engineering Teknikleri: Nerede, Nasıl ve Neden?

| Teknik | Nerede Kullanıldı? | Nasıl Uygulandı? | Neden Seçildi? |
| :--- | :--- | :--- | :--- |
| **Role Prompting** | 3 sistem promptunun tamamı (`prompts/v1/`, `v2/`, `v3/`) | Üniversite öğrenci koçu kimliği, tutarlı `"sen"` üslubu, objektiflik ve veri/talimat sınır kuralları | Eğitici, yapıcı ve gerektiğinde gerçekçi uyarı verebilen tutarlı bir koç davranışı için |
| **Few-Shot Prompting** | `prompts/v2/` ve `v3/` (`01_quiz_generator.md`, `02_answer_evaluator.md`) | Test ve demo konularından bağımsız (Bilgisayar Ağları — TCP/OSI, Algoritma Analizi — Big-O) dengeli MCQ, analitik açık uçlu ve 3 bantlı (95 / 55 / 0) değerlendirme örnekleri | v1'de görülen şık uzunluğu dengesizliği, tek kelimelik açık uçlu sorular ve sabit sorulu `s06`'daki puan sapmasını azaltmak için |
| **Structured Output** | Tüm API çağrıları ([`app/llm_client.py`](../app/llm_client.py), [`app/schemas.py`](../app/schemas.py)) | Gemini API `response_mime_type="application/json"` + `response_schema` + Pydantic `model_validate_json` | Kırılgan metin ayrıştırma yerine tip güvenli JSON üretmek için |
| **Prompt Chaining** | [`app/pipeline.py`](../app/pipeline.py) (`run_quiz_step → run_evaluate_step → run_plan_step`) | Her adımın JSON çıktısı sonraki adıma yapılandırılmış girdi olarak aktarılır; geçersiz notta zincir erken durur | Adımları izole test edebilmek ve araya deterministik Python hesaplamaları/korumaları yerleştirebilmek için |

---

## 3. Önemli Tasarım Kararları ve Alternatifleri

1. **LLM Seçimi (`gemini-3.5-flash-lite`):** Ücretsiz katmanda kredi kartı gerektirmez; kotalar yaklaşık olup hesaba göre değişebilir ve Google AI Studio panelinden izlenir. `gemini-3.8-flash` ücretsizde çok düşük günlük kota verir; `gemini-2.5-flash` erişimi resmi sayfaya göre eski kullanıcılarla sınırlıdır; Groq ücretsiz planının dar TPM sınırı uzun not + few-shot için yetersiz kalır.
2. **Hibrit Hesaplama ve Kod Korumaları:** Deterministik kurallar (MCQ puanlama, ortalama, tarih farkı, 14 gün tavanı, süre aşımı, `1..N` gün sırası, ASCII Türkçe quiz tespiti) Python kodunda tutulmuştur. Promptun tek başına çözemediği Türkçe karakter hatası (her üç sürümde `s02`'de 1 tam ASCII adım) kod katmanında telafi edilmiştir.
3. **Adil ve Dürüst Değerlendirme:** Ek kalite ölçütlerinin v1 sonrası belirlendiği, `s01`/`s02` dinamik quiz değerlendirmelerinin birebir kıyaslanamayacağı (asıl kanıtın sabit sorulu `s06` olduğu), `s08` injection testinde sürümler arası fark gözlenmediği, 3 tekrarın küçük örneklem olduğu ve `v3` MCQ doğru şık dağılımının dengesizliği (A:12, B:20, C:11, D:2) raporda açıkça belirtilmiştir.

---

## 4. Hocanın Sorabileceği 10 Soru ve Kısa Cevapları

1. **Neden tüm süreci tek bir büyük promptla değil de Prompt Chaining ile 3 adıma böldünüz?**
   Zincirleme sayesinde her adım ayrı şemayla doğrulanır, geçersiz notta süreç erken durur ve adımlar arasına deterministik Python hesaplamaları (MCQ puanlama, tarih/süre/gün sırası/Türkçe karakter kontrolü) eklenebilir.

2. **Neden çoktan seçmeli puanları ve tarih hesaplarını LLM'e bırakmadınız?**
   Dil modelleri aritmetik, tarih farkı ve kesin şık eşleştirmesinde hata yapabilir. Deterministik işleri Python'a, anlamsal işleri LLM'e vermek çok daha güvenilirdir.

3. **v2'de neden gerileme yaşadınız ve v3'te bunu nasıl çözdünüz?**
   v2 planlayıcısındaki *"günlük sürenin %75–%100'ünü doldur, gereksiz boşluk bırakma"* talimatı, yalnızca 2 eksik konulu 14 günlük `s02` senaryosunda *"14 gün üret"* kuralıyla çelişti ve model 3 gün üretti. v3'te yalnızca planlayıcıyı güncelleyip günlük sürenin üst sınır olduğunu ve az konuda aralıklı tekrar dağıtılacağını yazdık; `s02` 3/3 olarak 14 güne döndü ve uygulamaya 1 kez yeniden üretme + Türkçe uyarı koruması eklendi.

4. **Prompt yönergeleri İngilizce nottaki Türkçe karakter (ASCII Türkçe) sorununu çözdü mü?**
   Hayır. Quiz, değerlendirme ve plan adımlarının tamamı tarandığında her üç sürümde de `s02`'de 1'er kez tam/neredeyse tam ASCII Türkçe çıktı (`v1 r2 [evaluate]`, `v2 r3 [quiz]`, `v3 r3 [quiz]`) ve v3 planlarında 2 tek kelimelik hata (`hazirla`, `tablolari`) gözlendi. Bu yüzden promptla yetinmeyip uygulamaya ASCII Türkçe quiz algılama + 1 kez yeniden üretim + uyarı koruması ekledik.

5. **Uygulama içi yeniden üretme korumaları test sonuçlarını yapay olarak iyileştirdi mi?**
   Hayır. `tests/run_tests.py` bilerek `retry_on_incomplete_days=False`, `retry_on_ascii_turkish=False` ve `adjust_overflow=False` ile çalışır; yani testler modelin ilk ham çıktısını ölçer. Korumalar yalnızca web uygulaması uçlarında devreye girer.

6. **v1, v2 ve v3 karşılaştırmasında hangi metodolojik sınırlılıklar var?**
   Ek kalite ölçütleri v1 sonrası tanımlandı; `s01` ve `s02`'de her sürüm farklı sorular ürettiği için değerlendirme puanı kıyaslaması yalnızca sabit sorulu `s06`'ya dayandırılabilir; senaryo başına 3 tekrar küçük bir örneklemdir ve `v3` MCQ doğru şıkları B'ye eğilimlidir (A:12, B:20, C:11, D:2).

7. **Prompt Injection saldırısına karşı ne yaptınız, sürümler arası fark çıktı mı?**
   Not ve cevaplar `<DERS_NOTU>` / `<OGRENCI_CEVAPLARI>` ayraçlarına alındı, v2/v3'te ham veri oldukları belirtildi ve arayüzde `textContent` kullanıldı. Testlerde üç sürüm de 3/3 başarılı oldu; yani bu testlerde sürümler arasında injection direnci farkı gözlenmedi.

8. **Neden `gemini-3.5-flash-lite` seçtiniz ve neden `temperature` ayarlamadınız?**
   Ücretsiz kullanım kotası (hesaba göre değişebilen yaklaşık değerler, AI Studio panelinden takip edilir) 72 koşumluk test döngüsüne yettiği, 1M bağlam ve native JSON Schema sunduğu için seçildi. Bu modelde `temperature`/`top_p` yok sayılır; bunun yerine tüm sürümlerde `thinking_level=LOW` sabitlendi.

9. **Değerlendirme adımında gözlediğiniz ve hâlâ geliştirilebilecek bir zayıflık var mı?**
   Evet. `v2` ve `v3` rubriğindeki `0–15 puan (yanlis)` aralığı nedeniyle `s08` Q5'te konu dışı cevaba metinde *"puan alamadın"* denmesine rağmen `15` puan verildiği (`v2 r3`, `v3 r1`) gözlendi. Gelecek sürümde konu dışı yanlış cevapların kesin `0` puan alması ve puan–metin tutarlılığı eklenmelidir.

10. **PDF yükleme veya API hatalarında uygulama nasıl davranıyor?**
    `/api/quiz/upload` dosyayı okuduktan sonra `run_in_threadpool` ile işler; taranmış/boş PDF'te net Türkçe hata döner. `app/llm_client.py` hataları öncelikle SDK durum koduna göre ayırır (404, 429, 503, geçersiz anahtar, bağlantı hatası) ve kullanıcıya teknik yığın izi yerine anlaşılır Türkçe uyarı gösterir.
