# Yapay Zeka Destekli Öğrenci Koçu

- **Hazırlayan:** Bünyamin Öztürk (`1306230104`)
- **Ders:** Prompt Engineering Dönem Projesi (2026 Güz)
- **DOCX Proje Raporu:** [`docs/Prompt_Rapor.docx`](docs/Prompt_Rapor.docx)

Üniversite öğrencilerinin ders notlarından (`.txt`, `.md`, `.pdf` veya doğrudan metin) kişiselleştirilmiş **5 soruluk quiz**, **hibrit değerlendirme ve eksik konu analizi** ve **gerçekçi çalışma planı** üreten sade, mobil uyumlu web uygulaması.

---

## Temel Özellikler

- **Üç Adımlı Prompt Chaining Akışı:** `Quiz Üretimi → Değerlendirme & Eksik Analizi → Çalışma Planı`
- **4 Prompt Engineering Tekniği:**
  - **Role Prompting:** Destekleyici, objektif ve gerçekçi üniversite öğrenci koçu kimliği
  - **Few-Shot Prompting:** Test ve demo konularından bağımsız (Bilgisayar Ağları & Big-O) kalibreli örnekler (`prompts/v2/`, `v3/`)
  - **Structured Output:** Gemini API `response_schema` + Pydantic doğrulaması
  - **Prompt Chaining:** Geçersiz notta zinciri durduran, çıktıları sonraki adıma aktaran 3 aşamalı boru hattı
- **Hibrit Hesaplama ve Uygulama Korumaları (Kod + LLM):**
  - Çoktan seçmeli (3 soru) puanlama, genel puan (`overall_score`), sınava kalan gün, en fazla 14 günlük plan ufku, günlük süre üst sınırı (`0,5–12` saat), `1..planned_days` gün sırası ve quiz ASCII Türkçe kontrolü deterministik Python koduyla yapılır.
  - Web uygulamasında plan gün sayısı eksik kalırsa veya quiz tamamen ASCII Türkçe gelirse model 1 kez yeniden çağrılır; yine düzelmezse çıktı Türkçe uyarıyla gösterilir (test scripti ilk ham çıktıyı ölçer).
  - LLM yalnızca 2 açık uçlu soruyu puanlar, koçluk geri bildirimi yazar, eksik konuları çıkarır ve çalışma oturumlarını planlar.
- **Güvenlik ve Kullanılabilirlik:**
  - Doğru cevaplar quiz gönderilene kadar tarayıcıya gönderilmez.
  - Model çıktıları sayfaya yalnızca düz metin (`textContent`) olarak basılır (HTML/XSS engelli).
  - İngilizce ders notu yüklense bile çıktılar Türkçe üretilir.
  - "Örnek notla dene" düğmesi ile tek tıkla denenebilir; arayüzde tutarlı `"sen"` dili kullanılır.
  - API anahtarı yalnızca sunucu tarafında `.env` içinde saklanır (`.gitignore` ile hariç tutulur).

---

## LLM ve Model Bilgisi

- **Varsayılan model:** `gemini-3.5-flash-lite` (`.env` dosyasındaki `GEMINI_MODEL` ile değiştirilebilir)
- **Varsayılan prompt sürümü:** `v3` (`PROMPT_VERSION` ile değiştirilebilir)
- **Akıl yürütme düzeyi:** `GEMINI_THINKING_LEVEL=LOW` (bu modelde `temperature`/`top_p` yok sayılır; `v1`, `v2` ve `v3` testlerinde `LOW` sabitlenmiştir)
- **Ücretsiz katman notu:** Google AI Studio ücretsiz katmanında kredi kartı gerekmez. Kullanım kotaları **yaklaşık değerler olup hesaba ve zamana göre değişebilir; güncel sınırlar Google AI Studio Rate Limit panelinden kontrol edilmelidir**. Ücretsiz katmanda gönderilen veriler Google ürün geliştirme için incelenebilir. Önceki nesil `gemini-2.5-flash` modeline erişim resmi sayfaya göre eski kullanıcılarla sınırlıdır.

---

## Kurulum ve Çalıştırma

### Gereksinimler
- Python 3.10+
- Google AI Studio üzerinden alınmış ücretsiz bir `GEMINI_API_KEY`

### Windows (PowerShell)

```powershell
# 1. Sanal ortamı oluştur ve etkinleştir
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Sabitlenmiş bağımlılıkları kur
pip install -r requirements.txt

# 3. Ortam değişkenlerini hazırla
Copy-Item .env.example .env
# .env dosyasını açıp GEMINI_API_KEY= satırına kendi anahtarını yaz

# 4. (İsteğe bağlı) API bağlantısını tek istekle doğrula
python tests/check_connection.py

# 5. Uygulamayı başlat
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### macOS / Linux (bash / zsh)

```bash
# 1. Sanal ortamı oluştur ve etkinleştir
python3 -m venv .venv
source .venv/bin/activate

# 2. Sabitlenmiş bağımlılıkları kur
pip install -r requirements.txt

# 3. Ortam değişkenlerini hazırla
cp .env.example .env
# .env dosyasını açıp GEMINI_API_KEY= satırına kendi anahtarını yaz

# 4. (İsteğe bağlı) API bağlantısını tek istekle doğrula
python3 tests/check_connection.py

# 5. Uygulamayı başlat
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Sunucu başladıktan sonra tarayıcıda **http://127.0.0.1:8000** adresini aç.

---

## Ekran Görüntüleri

| Ders Notu Girişi | Quiz Ekranı |
| :---: | :---: |
| ![Ders Notu Girişi](docs/images/01_ders_notu_girisi.png) | ![Quiz Ekranı](docs/images/02_quiz_ekrani.png) |

| Değerlendirme ve Eksik Konular | Çalışma Planı |
| :---: | :---: |
| ![Değerlendirme ve Eksik Konular](docs/images/03_degerlendirme_eksikler.png) | ![Çalışma Planı](docs/images/04_calisma_plani.png) |

| Geçersiz Not Hatası | Mobil Görünüm |
| :---: | :---: |
| ![Geçersiz Not Hatası](docs/images/05_gecersiz_not_hatasi.png) | ![Mobil Görünüm](docs/images/06_mobil_gorunum.png) |

---

## Testleri Çalıştırma

### 1. API Gerektirmeyen Birim Testleri (10 Test)
```bash
# Windows: .\.venv\Scripts\python.exe -m unittest tests/test_unit.py -v
# macOS/Linux:
python3 -m unittest tests/test_unit.py -v
```

### 2. v1, v2 ve v3 Karşılaştırmalı LLM Test Seti (8 Senaryo × 3 Tekrar)
```bash
# Tüm sürümler (kaldığı yerden devam destekli, 429/503 otomatik retry)
python tests/run_tests.py --version all --runs 3

# Kayıtlı ham çıktılardan ek kalite ölçütleri ve v1-v2-v3 tablosunu yeniden hesaplama
python tests/compute_quality_metrics.py
```

---

## Klasör Yapısı

```text
├── app/
│   ├── config.py              # .env, varsayılan sürüm (v3) ve sabit sınırlar
│   ├── llm_client.py          # google-genai istemcisi, Structured Output ve durum kodlu hata yönetimi
│   ├── main.py                # FastAPI uçları (run_in_threadpool), statik arayüz ve oturumlar
│   ├── note_parser.py         # Metin/.txt/.md/.pdf okuyucu ve uzunluk/boş PDF kontrolü
│   ├── pipeline.py            # 3 adımlı prompt chaining + deterministik Python hesaplamaları/korumaları
│   ├── prompt_loader.py       # prompts/ klasöründen sürümlü prompt okuyucu
│   ├── sample_notes.py        # "Örnek notla dene" İşletim Sistemleri notu
│   ├── schemas.py             # Pydantic LLM ve API şemaları
│   └── text_quality.py        # Türkçe karakter (ASCII Türkçe) analiz modülü
├── prompts/
│   ├── v1/                    # Few-shot olmayan başlangıç sistem promptları
│   ├── v2/                    # Test bulguları + few-shot + veri/talimat sınırlı promptlar
│   ├── v3/                    # v2 quiz/değerlendirme + plan gün sayısı düzeltmeli planlayıcı
│   └── changelog.md           # v1 → v2 → v3 değişiklikleri, bulgular ve sonuçlar
├── public/
│   ├── index.html             # Türkçe, sade, 3 adımlı mobil uyumlu arayüz
│   ├── styles.css             # Modern, çerçevesiz CSS
│   └── app.js                 # Düz metin (textContent) render ve API akışı
├── tests/
│   ├── scenarios.json         # 8 zorunlu test senaryosu (1'i İngilizce not)
│   ├── run_tests.py           # Tek komutlu, kaldığı yerden devam eden test koşucusu (ilk ham çıktı)
│   ├── compute_quality_metrics.py # Ham çıktılardan ek kalite ölçütleri ve v1-v2-v3 raporu
│   ├── analyze_results.py     # Derin nitel/nicel inceleme scripti
│   ├── check_connection.py    # Tek istekli API bağlantı doğrulayıcı
│   ├── test_unit.py           # Deterministik birim testleri (10 test)
│   └── results/               # Ham JSON çıktıları, özetler ve karşılaştırmalar
├── docs/
│   ├── Prompt_Rapor.docx      # Teslime hazır Word proje raporu
│   ├── rapor.md               # Markdown proje raporu, sınırlılıklar ve kontrol listesi
│   ├── proje-rehberi.md       # Dosya dosya akış, teknikler ve 10 hoca sorusu
│   ├── kararlar.md            # Geliştirme kararları günlüğü
│   └── images/                # Gerçek API akışı ekran görüntüleri ve mimari diyagram
├── .env.example
├── .gitignore
├── requirements.txt           # .venv'de test edilmiş sabit sürümler
└── README.md
```

---

## Belgeler

- [DOCX Proje Raporu](docs/Prompt_Rapor.docx)
- [Markdown Proje Raporu, Sınırlılıklar ve Kontrol Listesi](docs/rapor.md)
- [Proje Rehberi (Mimari, Teknikler ve 10 Hoca Sorusu)](docs/proje-rehberi.md)
- [Prompt Değişiklik Günlüğü (v1 → v2 → v3)](prompts/changelog.md)
- [Otomatik v1–v2–v3 Karşılaştırma ve Ek Kalite Ölçütleri](tests/results/comparison_v1_v2_v3.md)
- [Nitel 1–5 Puan Değerlendirmesi (YZ Önerisi, Öğrenci Onayladı)](tests/results/nitel_degerlendirme_onerisi.md)
- [Teknik Kararlar Günlüğü](docs/kararlar.md)
