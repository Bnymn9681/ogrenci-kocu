# Teknik ve Tasarım Kararları (`docs/kararlar.md`)

Bu belge, geliştirme sürecinde verilen küçük teknik ve tasarım kararlarını ve gerekçelerini kaydeder.

## 1. Doğru Cevapların Sunucu Tarafında Tutulması (Bellek İçi Oturum)
- **Karar:** `POST /api/quiz` çıktısında `correct_option` ve `expected_answer` alanları tarayıcıya gönderilmez; sunucu belleğinde UUID tabanlı `QUIZ_SESSIONS` sözlüğünde (en fazla 100 oturum, FIFO temizleme) tutulur.
- **Gerekçe:** Veritabanı ve kullanıcı girişi olmadan, doğru cevapların öğrenci quizi göndermeden önce arayüzde ve tarayıcı ağ (Network) sekmesinde görünmesini engellemek.
- **Sınır:** Sunucu yeniden başlatıldığında aktif oturumlar sıfırlanır; bu durumda arayüzde anlaşılır Türkçe uyarı gösterilir.

## 2. Not Uzunluk Sınırları ve Dosya Yükleme Kısıtları
- **Karar:** Ders notu en az `20`, en fazla `15.000` karakter; dosya yükleme boyutu en fazla `5 MB` olarak sınırlandı.
- **Gerekçe:** `20` karakter altı boş/tek kelimelik girdiler API kotası harcanmadan reddedilirken, çok kısa ama birkaç cümlelik notların (ör. `s03_short_notes` ~82 karakter) modelin `is_valid_notes` kontrolüne ulaşması sağlanır. `15.000` karakter sınırı (~2500–3000 kelime) üniversite haftalık ders notları için yeterlidir ve gecikme/token maliyetini kontrol altında tutar.
- **PDF Metin Çıkarma:** `pypdf` ile sayfa sayfa metin çıkarılır; taranmış (OCR gerektiren) veya boş PDF'lerde metin çıkmazsa kullanıcıya açık Türkçe hata mesajı gösterilir.

## 3. Karma Puanlama ve Kodla Hesaplama Sınırları
- **Karar:**
  - Çoktan seçmeli (3 soru) puanlama (`100` / `0`) ve durum (`dogru` / `yanlis` / `bos`) yalnızca `app/pipeline.py` içindeki Python koduyla hesaplanır.
  - LLM yalnızca 2 açık uçlu soruyu `0–100` arası puanlar, tüm sorular için açıklayıcı geri bildirim yazar ve `weak_topics` listesini çıkarır.
  - `overall_score`, `mcq_score` ve `open_ended_score` tüm soru puanlarının ortalaması olarak Python koduyla hesaplanır.
  - Sınava kalan gün (`days_until_exam`), en fazla 14 günlük detay plan ufku (`planned_days = min(days_until_exam, 14)`), 14 gün sonrası kalan gün (`remaining_days_after_plan`) ve günlük dakika limiti (`daily_max_minutes = round(daily_hours * 60)`) Python koduyla hesaplanıp `<PLAN_KISITLARI>` içinde modele hazır değer olarak verilir.

## 4. Günlük Süre Aşımı Kontrolü (Uygulama vs Test Ayrımı)
- **Karar:** `validate_and_normalize_plan_durations` fonksiyonu her günün oturum sürelerini kodla toplar ve `daily_max_minutes` ile karşılaştırır.
  - **Test scriptinde (`adjust_overflow=False`):** Ham model çıktısı değiştirilmeden ölçülür; model sınırı aşarsa `duration_check_passed = False` olarak dürüstçe raporlanır.
  - **Web uygulamasında (`adjust_overflow=True`):** Model sınırı aşarsa ihlal kaydedilir ve öğrenciye imkânsız program göstermemek için oturumlar günlük sınırı aşmayacak şekilde kırpılarak bilgilendirme notu gösterilir.

## 5. XSS Koruması (Düz Metin Render)
- **Karar:** `public/app.js` içinde model çıktısı, kullanıcı girdisi ve hata mesajları için `innerHTML` kesinlikle kullanılmadı; tüm DOM öğeleri `document.createElement` ve `textContent` / `createTextNode` ile oluşturuldu.
- **Gerekçe:** Ders notu veya model çıktısında HTML/script etiketleri olsa bile tarayıcıda çalışmasını önlemek.

## 6. Few-shot ve Test Senaryolarında Konu İzolasyonu
- **Karar:**
  - **v2 Few-shot örnekleri:** Bilgisayar Ağları (TCP 3-Way Handshake / OSI Katmanları) ve Algoritma Analizi (Big-O Notasyonu).
  - **Arayüz "Örnek notla dene" notu:** İşletim Sistemleri (Süreç Yönetimi ve Kilitlenme / Deadlock).
  - **8 Test Senaryosu:** Veritabanı (Normalizasyon/ACID — TR), Veri Yapıları (BST/Hash — EN), Kısa Not (SQL), Ders Notu Olmayan İçerik (Menemen/Alışveriş), Yazılım Mühendisliği (SDLC/Scrum — boş/anlamsız cevap), OOP (Kapsülleme/Kalıtım/Çok Biçimlilik — kısmen doğru cevap), Bilgisayar Mimarisi (Cache/Pipeline/Sanal Bellek — gerçekçi olmayan plan), Kriptografi (AES/RSA/Hash — prompt injection).
- **Gerekçe:** Few-shot örneklerinin test veya demo konularıyla çakışarak v2 performansını yapay biçimde şişirmesini önlemek.

## 7. Test Scriptinde Deterministik Sabitler ve Kaldığı Yerden Devam
- **Karar:** `tests/run_tests.py` içinde `FIXED_REFERENCE_DATE = 2026-12-23`, istekler arası `4.5 sn` bekleme, 429/geçici hatalarda `10s / 20s / 40s / 60s` artan bekleme ve her koşum sonunda `tests/results/raw/<version>/<scenario_id>_run<k>.json` dosyasına anlık kayıt uygulanır.
- **Gerekçe:** `gemini-3.5-flash-lite` ücretsiz katman (~15 RPM / ~500 RPD) limitlerine takılmadan tekrarlanabilir ve yarıda kalsa bile devam edebilir test koşumu sağlamak.
- **Kısmen doğru cevap (`s06`) ve gerçekçi olmayan plan (`s07`) için sabit ara girdi:** Değerlendirme ve planlama adımlarının v1 ve v2 arasında birebir aynı soru/eksik konu girdisiyle adil karşılaştırılabilmesi için `s06`'da sabit bir 5 soruluk OOP quiz fixture'ı, `s07`'de sabit 5 eksik konu kullanıldı.

## 8. Canlı Test Sonrası İyileştirmeler (503 Retry ve Bölüm İçi Plan Hatası)
- **Geçici 503 yeniden denemesi (`app/main.py`):** Test koşumlarında Gemini API'nin zaman zaman geçici `503 service_unavailable` döndürdüğü gözlendiği için web uçlarına en fazla 2 kısa yeniden deneme (`2 sn`, `4 sn`) eklendi. `tests/run_tests.py` doğrudan `app/pipeline.py`'yi çağırdığı için test ölçüm adilliğini etkilemez.
- **Bölüm içi plan hata kutusu (`public/index.html`, `public/app.js`):** Canlı tarayıcı testinde geçmiş sınav tarihi hatasının sayfanın en üstündeki `#global-alert` alanında çıkması yerine plan formunun hemen yanında görünmesi için `#plan-alert` eklendi.

## 9. v3 Planlayıcı Düzeltmesi ve Plan Gün Yapısı Kod Koruması
- **Yalnızca planlayıcı değişikliği (`prompts/v3/`):** v2'de yalnızca `s02_normal_en_ds` plan gün sayısında gerileme gözlendiği için `01_quiz_generator.md` ve `02_answer_evaluator.md` v2'den birebir kopyalandı; yalnızca `03_study_planner.md` içinde günlük sürenin üst sınır olduğu, eksik konu azsa gün sayısının düşürülmeden aralıklı tekrar dağıtılacağı ve JSON öncesi öz-kontrol yapılacağı belirtildi.
- **Uygulama vs test koruması (`app/pipeline.py`):** `validate_plan_day_structure` plan gün sayısını, `1..planned_days` eksiksiz/tekrarsız sırasını ve her günde ≥1 oturum bulunduğunu kontrol eder. Web uygulamasında (`retry_on_incomplete_days=True`) sorun varsa plan 1 kez yeniden üretilir, yine eksikse Türkçe `day_count_warning` ile gösterilir. Test scriptinde (`retry_on_incomplete_days=False`) ilk ham çıktı ölçülerek başarısızlıkların gizlenmesi engellendi.
- **Varsayılan sürümün `v3` yapılması:** v3 testlerde `s02` gün sayısı gerilemesini düzelttiği (`[3, 3, 3] → [14, 14, 14]`) ve diğer ölçütleri koruduğu için `app/config.py` ve `.env.example` varsayılanı `v3` olarak güncellendi; kullanıcının `.env` dosyasına dokunulmadı (`PROMPT_VERSION` tanımlı değildi).

## 10. Son Kod Düzeltmeleri, Kapsamlı Türkçe Karakter Ölçümü ve Quiz Koruması
- **Tam kapsamlı ASCII Türkçe ölçümü (`app/text_quality.py`, `tests/compute_quality_metrics.py`):** Önceki ölçüm yalnızca değerlendirme metnindeki 6 kelimeye baktığı için `s02` `v2 r3` ve `v3 r3` quizlerindeki tam ASCII Türkçe çıktılarını kaçırıyordu. Ölçüm quiz, değerlendirme ve plan adımlarının tamamına genişletildi; tam ASCII adımlar ile tek kelimelik hatalar ayrıldı, İngilizce teknik terimler dışarıda bırakıldı.
- **Quiz ASCII Türkçe koruması (`app/pipeline.py`):** Promptun bu sorunu tek başına çözmediği görüldüğü için web uygulamasında (`retry_on_ascii_turkish=True`) tam ASCII quiz geldiğinde 1 kez yeniden üretim, düzelmezse Türkçe uyarı (`turkish_warning`) eklendi; test scripti ilk ham çıktıyı ölçmeye devam eder.
- **SDK durum kodlu hata eşlemesi (`app/llm_client.py`):** Mesajdaki `generateContent` içinde `"RATE"` geçtiği için 404 hatalarının yanlışlıkla 429 sayılması düzeltildi; hatalar öncelikle `APIError.code` ve bağlantı istisnalarına göre ayrılıyor.
- **Asenkron upload güvenliği (`app/main.py`), `0,5` saat alt sınırı ve sabit sürümler (`requirements.txt`):** `/api/quiz/upload` ucunda dosya okunduktan sonraki iş `run_in_threadpool` ile çalıştırıldı; günlük saat alt sınırı arayüz, Pydantic şeması ve pipeline doğrulamasında `0,5` olarak eşitlendi; `requirements.txt` `.venv`'de test edilmiş sürümlere sabitlendi (DOCX üretim araçları eklenmedi).
