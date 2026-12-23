# Yapay Zeka Öğrenci Koçu

Üniversite öğrencilerinin ders notlarından (`.txt`, `.md`, `.pdf` veya doğrudan metin) kişiselleştirilmiş **5 soruluk quiz**, **hibrit değerlendirme ve eksik konu analizi** ve **gerçekçi çalışma planı** üreten sade, mobil uyumlu web uygulaması.

Prompt Engineering dersi dönem projesi olarak geliştirilmiştir.

---

## Temel Özellikler

- **Üç Adımlı Prompt Chaining Akışı:** `Quiz Üretimi → Değerlendirme & Eksik Analizi → Çalışma Planı`
- **4 Prompt Engineering Tekniği:**
  - **Role Prompting:** Destekleyici, objektif ve gerçekçi üniversite öğrenci koçu kimliği
  - **Few-Shot Prompting:** Test ve demo konularından bağımsız (Bilgisayar Ağları & Big-O) kalibreli örnekler (`prompts/v2/`)
  - **Structured Output:** Gemini API `response_schema` + Pydantic doğrulaması
  - **Prompt Chaining:** Geçersiz notta zinciri durduran, çıktıları sonraki adıma aktaran 3 aşamalı boru hattı
- **Hibrit Hesaplama (Kod + LLM):**
  - Çoktan seçmeli (3 soru) puanlama, genel puan (`overall_score`), sınava kalan gün, en fazla 14 günlük plan ufku ve günlük süre aşımı kontrolü deterministik Python koduyla yapılır.
  - LLM yalnızca 2 açık uçlu soruyu puanlar, koçluk geri bildirimi yazar, eksik konuları çıkarır ve çalışma oturumlarını planlar.
- **Güvenlik ve Kullanılabilirlik:**
  - Doğru cevaplar quiz gönderilene kadar tarayıcıya gönderilmez.
  - Model çıktıları sayfaya yalnızca düz metin (`textContent`) olarak basılır (HTML/XSS engelli).
  - İngilizce ders notu yüklense bile çıktılar Türkçe üretilir.
  - "Örnek notla dene" düğmesi ile tek tıkla denenebilir.
  - API anahtarı yalnızca sunucu tarafında `.env` içinde saklanır (`.gitignore` ile hariç tutulur).

---

## LLM ve Model Bilgisi

- **Varsayılan model:** `gemini-3.5-flash-lite` (`.env` dosyasındaki `GEMINI_MODEL` ile değiştirilebilir)
- **Akıl yürütme düzeyi:** `GEMINI_THINKING_LEVEL=LOW` (bu modelde `temperature`/`top_p` yok sayılır; v1 ve v2 testlerinde `LOW` sabitlenmiştir)
- **Ücretsiz katman notu:** Google AI Studio ücretsiz katmanında kredi kartı gerekmez; proje bazlı kotalar dinamik yönetilir ve `gemini-3.5-flash-lite` için **yaklaşık 15 RPM / yaklaşık 500 RPD / yaklaşık 250.000 TPM** düzeyindedir (günlük kotalar Pasifik gece yarısı sıfırlanır; ücretsiz katman verileri Google ürün geliştirme için incelenebilir). Önceki nesil `gemini-2.5-flash` modeline erişim resmi sayfaya göre eski kullanıcılarla sınırlıdır.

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

# 2. Bağımlılıkları kur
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

# 2. Bağımlılıkları kur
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

## Testleri Çalıştırma

### 1. API Gerektirmeyen Birim Testleri (Kodla Hesaplama ve Doğrulama)
```bash
# Windows: .\.venv\Scripts\python.exe -m unittest tests/test_unit.py -v
# macOS/Linux:
python3 -m unittest tests/test_unit.py -v
```

### 2. v1 ve v2 Karşılaştırmalı LLM Test Seti (8 Senaryo × 3 Tekrar)
```bash
# Hem v1 hem v2 (kaldığı yerden devam destekli, 429/503 otomatik retry)
python tests/run_tests.py --version all --runs 3

# Sadece belirli sürümü yeniden analiz etme
python tests/analyze_results.py v1 v2
```

Ham çıktılar `tests/results/raw/<v1|v2>/` altında, özet karşılaştırma ise `tests/results/comparison_v1_vs_v2.md` ve `tests/results/nitel_degerlendirme_onerisi.md` dosyalarında saklanır.

---

## Klasör Yapısı

```text
├── app/
│   ├── config.py              # .env ve sabit sınırlar
│   ├── llm_client.py          # google-genai istemcisi, Structured Output ve Türkçe hata yönetimi
│   ├── main.py                # FastAPI uçları, statik arayüz ve bellek içi oturumlar
│   ├── note_parser.py         # Metin/.txt/.md/.pdf okuyucu ve uzunluk/boş PDF kontrolü
│   ├── pipeline.py            # 3 adımlı prompt chaining + deterministik Python hesaplamaları
│   ├── prompt_loader.py       # prompts/ klasöründen sürümlü prompt okuyucu
│   ├── sample_notes.py        # "Örnek notla dene" İşletim Sistemleri notu
│   └── schemas.py             # Pydantic LLM ve API şemaları
├── prompts/
│   ├── v1/                    # Few-shot olmayan başlangıç sistem promptları
│   ├── v2/                    # Test bulguları + few-shot + veri/talimat sınırlı promptlar
│   └── changelog.md           # v1 → v2 değişiklikleri, bulgular ve dürüst sonuçlar
├── public/
│   ├── index.html             # Türkçe, sade, 3 adımlı mobil uyumlu arayüz
│   ├── styles.css             # Modern, çerçevesiz CSS
│   └── app.js                 # Düz metin (textContent) render ve API akışı
├── tests/
│   ├── scenarios.json         # 8 zorunlu test senaryosu (1'i İngilizce not)
│   ├── run_tests.py           # Tek komutlu, kaldığı yerden devam eden test koşucusu
│   ├── analyze_results.py     # Derin nicel/nitel analiz scripti
│   ├── check_connection.py    # Tek istekli API bağlantı doğrulayıcı
│   ├── test_unit.py           # Deterministik birim testleri
│   └── results/               # Ham JSON çıktıları, özetler ve karşılaştırmalar
├── docs/
│   ├── rapor.md               # Proje raporu ve ders gereksinimleri kontrol listesi
│   ├── proje-rehberi.md       # Dosya dosya akış, teknikler ve 10 hoca sorusu
│   └── kararlar.md            # Geliştirme kararları günlüğü
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Belgeler

- [Proje Raporu ve Gereksinim Kontrol Listesi](docs/rapor.md)
- [Proje Rehberi (Mimari, Teknikler ve 10 Hoca Sorusu)](docs/proje-rehberi.md)
- [Prompt Değişiklik Günlüğü (v1 → v2)](prompts/changelog.md)
- [Otomatik v1–v2 Karşılaştırma Tablosu](tests/results/comparison_v1_vs_v2.md)
- [Nitel 1–5 Puan Önerileri (Kullanıcı Onayı Bekliyor)](tests/results/nitel_degerlendirme_onerisi.md)
- [Teknik Kararlar Günlüğü](docs/kararlar.md)
