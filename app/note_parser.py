from io import BytesIO
from pathlib import Path
from pypdf import PdfReader
from app.config import MAX_NOTES_CHARS, MAX_UPLOAD_BYTES, MIN_NOTES_CHARS


class NoteParseError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def validate_note_text(text: str) -> str:
    cleaned = (text or "").strip()
    if not cleaned:
        raise NoteParseError("Lütfen bir ders notu yapıştırın veya dosya yükleyin.")
    if len(cleaned) < MIN_NOTES_CHARS:
        raise NoteParseError(
            f"Ders notu çok kısa ({len(cleaned)} karakter). En az {MIN_NOTES_CHARS} karakterlik içerik girin."
        )
    if len(cleaned) > MAX_NOTES_CHARS:
        raise NoteParseError(
            f"Ders notu uzunluk sınırını aşıyor ({len(cleaned)} / {MAX_NOTES_CHARS} karakter). "
            "Lütfen notu kısaltarak veya bölümlere ayırarak yükleyin."
        )
    return cleaned


def extract_text_from_upload(filename: str, content: bytes) -> str:
    if not content:
        raise NoteParseError("Yüklenen dosya boş görünüyor.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise NoteParseError("Dosya boyutu 5 MB sınırını aşıyor. Lütfen daha küçük bir dosya yükleyin.")

    ext = Path(filename or "").suffix.lower()
    if ext in {".txt", ".md"}:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            try:
                text = content.decode("cp1254")
            except UnicodeDecodeError:
                text = content.decode("latin-1", errors="replace")
        return validate_note_text(text)

    if ext == ".pdf":
        try:
            reader = PdfReader(BytesIO(content))
            parts = []
            for page in reader.pages:
                page_text = page.extract_text() or ""
                if page_text.strip():
                    parts.append(page_text.strip())
            combined = "\n\n".join(parts).strip()
        except Exception:
            raise NoteParseError(
                "PDF dosyası okunamadı. Dosya bozuk veya şifreli olabilir. "
                "Lütfen başka bir PDF deneyin ya da metni doğrudan yapıştırın."
            )

        if not combined:
            raise NoteParseError(
                "PDF dosyasından metin çıkarılamadı. Dosya taranmış görüntü (OCR gerektiren) veya boş olabilir. "
                "Lütfen metin tabanlı bir PDF yükleyin ya da notunuzu metin alanına yapıştırın."
            )
        return validate_note_text(combined)

    raise NoteParseError("Desteklenmeyen dosya türü. Yalnızca .txt, .md veya .pdf dosyaları yüklenebilir.")
