import os
from functools import lru_cache
from urllib.parse import unquote, urlparse

from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv()


@lru_cache(maxsize=2)
def _create_supabase_client(url: str, service_role_key: str) -> Client:
    return create_client(url, service_role_key)


def get_supabase_client() -> Client | None:
    url = os.getenv("SUPABASE_URL", "").strip()
    service_role_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if url:
        _validate_production_supabase_url(url)
    if not url or not service_role_key:
        return None
    return _create_supabase_client(url, service_role_key)


def get_storage_bucket() -> str:
    return os.getenv("SUPABASE_STORAGE_BUCKET", "kaithangu-notices").strip()


def get_max_pdf_size_bytes() -> int:
    try:
        value = int(os.getenv("MAX_PDF_SIZE_BYTES", "10485760"))
    except ValueError as error:
        raise ValueError("MAX_PDF_SIZE_BYTES must be an integer.") from error
    if value < 1:
        raise ValueError("MAX_PDF_SIZE_BYTES must be greater than zero.")
    return value


def get_signed_url_ttl_seconds() -> int:
    try:
        value = int(os.getenv("SIGNED_URL_TTL_SECONDS", "300"))
    except ValueError as error:
        raise ValueError("SIGNED_URL_TTL_SECONDS must be an integer.") from error
    if not 30 <= value <= 3600:
        raise ValueError("SIGNED_URL_TTL_SECONDS must be between 30 and 3600.")
    return value


def get_publication_office_name() -> str:
    return os.getenv("PUBLICATION_OFFICE_NAME", "Kaithangu MVD Office").strip()


def is_production() -> bool:
    return os.getenv("APP_ENV", "development").strip().lower() == "production"


def _validate_production_supabase_url(value: str) -> None:
    if not is_production():
        return

    try:
        parsed = urlparse(value)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as error:
        raise ValueError("Production SUPABASE_URL must be a valid HTTPS URL.") from error

    if (
        parsed.scheme != "https"
        or not hostname
        or hostname in {"localhost", "127.0.0.1", "::1"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
        or (port is not None and not 1 <= port <= 65535)
    ):
        raise ValueError("Production SUPABASE_URL must be a valid HTTPS URL.")


def get_frontend_origins() -> list[str]:
    configured = os.getenv("FRONTEND_ORIGINS", "").strip()
    if not configured:
        if is_production():
            raise ValueError("FRONTEND_ORIGINS must be configured for production.")
        return [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]

    origins = [
        origin.strip().rstrip("/")
        for origin in configured.split(",")
        if origin.strip()
    ]
    if is_production():
        for origin in origins:
            try:
                parsed = urlparse(origin)
                hostname = parsed.hostname
                port = parsed.port
            except ValueError as error:
                raise ValueError(
                    "Production FRONTEND_ORIGINS must contain valid HTTPS origins."
                ) from error

            if (
                parsed.scheme != "https"
                or not hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path
                or parsed.query
                or parsed.fragment
                or (port is not None and not 1 <= port <= 65535)
            ):
                raise ValueError(
                    "Production FRONTEND_ORIGINS must contain valid HTTPS origins."
                )

    return origins


def get_public_notice_url() -> str:
    value = os.getenv("PUBLIC_NOTICE_URL", "").strip()
    if not value:
        raise ValueError("PUBLIC_NOTICE_URL must be set before generating the QR code.")

    try:
        parsed = urlparse(value)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as error:
        raise ValueError("PUBLIC_NOTICE_URL must be an absolute web page URL.") from error

    path = unquote(parsed.path).lower()
    normalized_path = path.rstrip("/")
    local_hosts = {"localhost", "127.0.0.1", "::1"}
    if (
        parsed.scheme not in {"http", "https"}
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or normalized_path.endswith(".pdf")
        or "/storage/v1/object/" in path
        or hostname == "storage.googleapis.com"
        or (port is not None and not 1 <= port <= 65535)
        or (
            parsed.scheme != "https"
            and hostname not in local_hosts
        )
        or (
            is_production()
            and (parsed.scheme != "https" or hostname in local_hosts)
        )
    ):
        raise ValueError(
            "PUBLIC_NOTICE_URL must be a stable public webpage URL, not a PDF or storage URL."
        )

    return value
