import json
import time
from typing import Tuple, Type, TypeVar
import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError
from app.config import GEMINI_API_KEY, GEMINI_MODEL, GEMINI_THINKING_LEVEL

T = TypeVar("T", bound=BaseModel)


class LLMServiceError(Exception):
    def __init__(self, message: str, status_code: int = 502, error_code: str = "llm_error", retryable: bool = False):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.retryable = retryable


class GeminiClient:
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        thinking_level: str | None = None,
    ):
        self._api_key = (api_key if api_key is not None else GEMINI_API_KEY).strip()
        self.model = (model or GEMINI_MODEL).strip()
        self.thinking_level = (thinking_level or GEMINI_THINKING_LEVEL).strip().upper()
        self._client = genai.Client(api_key=self._api_key) if self._api_key else None

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

    def _ensure_client(self) -> genai.Client:
        if not self._client:
            raise LLMServiceError(
                "GEMINI_API_KEY tanımlı değil. Proje ana dizinindeki .env dosyasına geçerli API anahtarını ekle.",
                status_code=503,
                error_code="missing_api_key",
                retryable=False,
            )
        return self._client

    def ping(self) -> Tuple[bool, str, float]:
        """Tek bir kısa istekle bağlantıyı doğrular."""
        client = self._ensure_client()
        start = time.perf_counter()
        try:
            response = client.models.generate_content(
                model=self.model,
                contents="Sadece 'OK' yaz.",
                config=types.GenerateContentConfig(
                    thinking_config=types.ThinkingConfig(thinking_level=self.thinking_level),
                    max_output_tokens=16,
                ),
            )
            elapsed = round(time.perf_counter() - start, 2)
            text = (response.text or "").strip()
            return True, text or "OK", elapsed
        except Exception as exc:
            raise self._map_exception(exc)

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_cls: Type[T],
    ) -> Tuple[T, str, float]:
        """Structured Output + Pydantic doğrulaması ile model çağrısı yapar."""
        client = self._ensure_client()
        start = time.perf_counter()
        try:
            response = client.models.generate_content(
                model=self.model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    response_mime_type="application/json",
                    response_schema=schema_cls,
                    thinking_config=types.ThinkingConfig(thinking_level=self.thinking_level),
                ),
            )
        except Exception as exc:
            raise self._map_exception(exc)

        elapsed = round(time.perf_counter() - start, 2)
        raw_text = (response.text or "").strip()
        if not raw_text:
            raise LLMServiceError(
                "Yapay zeka modeli boş bir yanıt döndürdü. Lütfen tekrar dene.",
                status_code=502,
                error_code="empty_response",
                retryable=True,
            )

        try:
            parsed = schema_cls.model_validate_json(raw_text)
        except (ValidationError, json.JSONDecodeError) as exc:
            raise LLMServiceError(
                "Yapay zeka modeli beklenen JSON şemasına uygun geçerli bir yanıt üretemedi. Lütfen tekrar dene.",
                status_code=502,
                error_code="invalid_json_schema",
                retryable=True,
            ) from exc

        return parsed, raw_text, elapsed

    @staticmethod
    def _map_exception(exc: Exception) -> LLMServiceError:
        # 1. Bağlantı ve zaman aşımı hataları
        if isinstance(exc, (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError, ConnectionError, TimeoutError)):
            return LLMServiceError(
                "Yapay zeka servisine bağlanılamadı. İnternet bağlantını kontrol edip tekrar dene.",
                status_code=502,
                error_code="connection_error",
                retryable=True,
            )

        # 2. SDK APIError durum koduna göre kesin sınıflandırma
        code = getattr(exc, "code", None)
        status = str(getattr(exc, "status", "") or "").upper()
        msg_upper = str(getattr(exc, "message", "") or exc).upper()

        if isinstance(exc, genai_errors.APIError) or isinstance(code, int):
            if code == 429 or status == "RESOURCE_EXHAUSTED":
                return LLMServiceError(
                    "Gemini API istek limiti aşıldı (429). Kısa bir süre bekleyip tekrar dene.",
                    status_code=429,
                    error_code="rate_limit",
                    retryable=True,
                )
            if (
                code in (401, 403)
                or status in ("UNAUTHENTICATED", "PERMISSION_DENIED")
                or "API_KEY_INVALID" in msg_upper
                or (code == 400 and ("API KEY" in msg_upper or "API_KEY" in msg_upper))
            ):
                return LLMServiceError(
                    "Gemini API anahtarı geçersiz veya yetkisiz görünüyor. .env dosyasındaki GEMINI_API_KEY ayarını kontrol et.",
                    status_code=502,
                    error_code="auth_error",
                    retryable=False,
                )
            if code == 404 or status == "NOT_FOUND":
                return LLMServiceError(
                    "Yapılandırılan Gemini modeli bulunamadı (404). .env dosyasındaki GEMINI_MODEL değerini kontrol et.",
                    status_code=502,
                    error_code="model_not_found",
                    retryable=False,
                )
            if code in (500, 502, 503, 504) or status in ("UNAVAILABLE", "INTERNAL", "DEADLINE_EXCEEDED"):
                return LLMServiceError(
                    "Gemini API şu anda geçici olarak yanıt veremiyor (503). Birkaç saniye sonra tekrar dene.",
                    status_code=503,
                    error_code="service_unavailable",
                    retryable=True,
                )

        # 3. SDK dışı istisnalar için güvenli yedek kontrol (bare "RATE" aranmaz!)
        if "RESOURCE_EXHAUSTED" in msg_upper or "RATE_LIMIT" in msg_upper or "RATE LIMIT" in msg_upper or "QUOTA" in msg_upper:
            return LLMServiceError(
                "Gemini API istek limiti aşıldı (429). Kısa bir süre bekleyip tekrar dene.",
                status_code=429,
                error_code="rate_limit",
                retryable=True,
            )
        if "API_KEY_INVALID" in msg_upper or "UNAUTHENTICATED" in msg_upper or "PERMISSION_DENIED" in msg_upper:
            return LLMServiceError(
                "Gemini API anahtarı geçersiz veya yetkisiz görünüyor. .env dosyasındaki GEMINI_API_KEY ayarını kontrol et.",
                status_code=502,
                error_code="auth_error",
                retryable=False,
            )
        if "NOT_FOUND" in msg_upper:
            return LLMServiceError(
                "Yapılandırılan Gemini modeli bulunamadı (404). .env dosyasındaki GEMINI_MODEL değerini kontrol et.",
                status_code=502,
                error_code="model_not_found",
                retryable=False,
            )
        if "UNAVAILABLE" in msg_upper or "OVERLOADED" in msg_upper:
            return LLMServiceError(
                "Gemini API şu anda geçici olarak yanıt veremiyor (503). Birkaç saniye sonra tekrar dene.",
                status_code=503,
                error_code="service_unavailable",
                retryable=True,
            )
        return LLMServiceError(
            "Yapay zeka servisiyle iletişim kurulurken beklenmeyen bir hata oluştu. Bağlantını kontrol edip tekrar dene.",
            status_code=502,
            error_code="api_error",
            retryable=True,
        )
