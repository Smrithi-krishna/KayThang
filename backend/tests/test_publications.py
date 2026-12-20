from concurrent.futures import ThreadPoolExecutor
import hashlib
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, TextStringObject
import pytest
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError
from storage3.utils import StorageException
from supabase_auth.errors import AuthApiError

from app.config import get_frontend_origins, get_public_notice_url, get_supabase_client
from app.main import app
from app.qr_routes import create_public_notice_qr

def _create_valid_pdf(title=None):
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    if title:
        writer.add_metadata({"/Title": title})
    contents = BytesIO()
    writer.write(contents)
    return contents.getvalue()


def _create_restricted_pdf(feature):
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    if feature in {"javascript", "launch", "submit_form", "gotoe", "import_data"}:
        action_name = {
            "javascript": "/JavaScript",
            "launch": "/Launch",
            "submit_form": "/SubmitForm",
            "gotoe": "/GoToE",
            "import_data": "/ImportData",
        }[feature]
        page[NameObject("/A")] = DictionaryObject(
            {
                NameObject("/S"): NameObject(action_name),
                NameObject("/JS"): TextStringObject("blocked"),
            }
        )
    elif feature == "open_action":
        writer._root_object[NameObject("/OpenAction")] = TextStringObject("blocked")
    elif feature == "embedded_file":
        writer.add_attachment("blocked.txt", b"blocked")
    elif feature in {"xfa", "associated_files", "rich_media"}:
        key = {
            "xfa": "/XFA",
            "associated_files": "/AF",
            "rich_media": "/RichMedia",
        }[feature]
        writer._root_object[NameObject(key)] = TextStringObject("blocked")
    contents = BytesIO()
    writer.write(contents)
    return contents.getvalue()


VALID_PDF = _create_valid_pdf()
ANOTHER_VALID_PDF = _create_valid_pdf("Another notice")
STAFF_ID = "45e83274-46e8-4a2d-b710-5fb684f99df7"
OTHER_STAFF_ID = "9d4b4d2e-2ea6-4f91-9d8a-37a7b0e8e6d4"
PUBLICATION_ID = "a1078e9e-6a02-4c9c-9e83-0b8784e19887"


@pytest.fixture
def api():
    supabase = MagicMock()
    supabase.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(
            id=STAFF_ID,
            email="staff@example.test",
            app_metadata={"staff": True},
        )
    )
    supabase.storage.get_bucket.return_value = SimpleNamespace(public=False)

    def create_signed_url(path, expires_in, options=None):
        download = f"?download={options['download']}" if options else ""
        return {
            "signedURL": (
                f"https://storage.example.test/signed/{path}"
                f"?token=short-lived{download}"
            )
        }

    supabase.storage.from_.return_value.create_signed_url.side_effect = create_signed_url
    (
        supabase.table.return_value.select.return_value.eq.return_value.in_
        .return_value.limit.return_value.execute.return_value
    ).data = []

    app.dependency_overrides[get_supabase_client] = lambda: supabase
    with TestClient(app) as client:
        yield client, supabase
    app.dependency_overrides.clear()


def _upload(client, content=VALID_PDF, filename="notice.pdf", content_type="application/pdf"):
    return client.post(
        "/api/staff/publications",
        headers={"Authorization": "Bearer valid-staff-token"},
        data={"title": "Sample notice"},
        files={"file": (filename, content, content_type)},
    )


def _insert_response(row):
    return SimpleNamespace(
        execute=lambda: SimpleNamespace(
            data=[{**row, "uploaded_at": "2026-12-20T10:00:00+00:00"}],
        ),
    )


def _stage_rpc_response(function_name, arguments):
    assert function_name == "stage_publication"
    row = {
        "id": arguments["p_publication_id"],
        "title": arguments["p_title"],
        "office_name": arguments["p_office_name"],
        "original_filename": arguments["p_original_filename"],
        "storage_path": arguments["p_storage_path"],
        "file_size": arguments["p_file_size"],
        "sha256": arguments["p_sha256"],
        "status": "pending_review",
        "uploaded_by": arguments["p_staff_id"],
        "uploaded_at": "2026-12-20T10:00:00+00:00",
        "reviewed_by": None,
        "reviewed_at": None,
        "published_by": None,
        "published_at": None,
    }
    return SimpleNamespace(execute=lambda: SimpleNamespace(data=[row]))


def _published_record():
    return {
        "id": PUBLICATION_ID,
        "title": "Existing published notice",
        "office_name": "Kaithangu MVD Office",
        "original_filename": "existing.pdf",
        "storage_path": f"{PUBLICATION_ID}.pdf",
        "file_size": len(VALID_PDF),
        "sha256": "a" * 64,
        "status": "published",
        "uploaded_by": STAFF_ID,
        "uploaded_at": "2026-12-19T10:00:00+00:00",
        "reviewed_by": STAFF_ID,
        "reviewed_at": "2026-12-19T10:04:00+00:00",
        "published_by": STAFF_ID,
        "published_at": "2026-12-19T10:05:00+00:00",
    }


def test_frontend_origins_support_configured_public_domains(monkeypatch):
    monkeypatch.setenv(
        "FRONTEND_ORIGINS",
        "https://notice.example.test, https://staff.example.test/",
    )

    assert get_frontend_origins() == [
        "https://notice.example.test",
        "https://staff.example.test",
    ]


def test_local_frontend_origin_is_allowed_by_default(api):
    client, _ = api

    response = client.get(
        "/api/health",
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_production_frontend_origins_must_be_https(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("FRONTEND_ORIGINS", "http://localhost:5173")

    with pytest.raises(ValueError, match="valid HTTPS origins"):
        get_frontend_origins()


def test_production_requires_explicit_frontend_origins(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("FRONTEND_ORIGINS", raising=False)

    with pytest.raises(ValueError, match="must be configured for production"):
        get_frontend_origins()


def test_production_accepts_configured_https_origins(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv(
        "FRONTEND_ORIGINS",
        "https://notices.example.test, https://staff.example.test/",
    )

    assert get_frontend_origins() == [
        "https://notices.example.test",
        "https://staff.example.test",
    ]


@pytest.mark.parametrize("url", ["http://notices.example.test/kaithangu", "https://localhost/kaithangu"])
def test_production_rejects_insecure_or_local_public_notice_url(monkeypatch, url):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("PUBLIC_NOTICE_URL", url)

    with pytest.raises(ValueError, match="stable public webpage URL"):
        get_public_notice_url()


def test_production_accepts_https_public_notice_url(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("PUBLIC_NOTICE_URL", "https://notices.example.test/kaithangu")

    assert get_public_notice_url() == "https://notices.example.test/kaithangu"


@pytest.mark.parametrize("url", ["http://project.supabase.co", "https://localhost"])
def test_production_rejects_insecure_or_local_supabase_url(monkeypatch, url):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SUPABASE_URL", url)
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-key")

    with pytest.raises(ValueError, match="SUPABASE_URL"):
        get_supabase_client()


def test_readiness_requires_database_and_private_storage(api):
    client, supabase = api

    response = client.get("/api/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
    supabase.storage.get_bucket.assert_called_once_with("kaithangu-notices")


def test_readiness_fails_safely_when_supabase_is_not_configured(api):
    client, _ = api
    app.dependency_overrides[get_supabase_client] = lambda: None

    response = client.get("/api/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Required publication services are unavailable."
    )


def test_readiness_rejects_a_public_storage_bucket(api):
    client, supabase = api
    supabase.storage.get_bucket.return_value.public = True

    response = client.get("/api/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Required publication services are unavailable."
    )


def test_production_responses_include_hsts(api, monkeypatch):
    client, _ = api
    monkeypatch.setenv("APP_ENV", "production")

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.headers["strict-transport-security"] == "max-age=31536000"


def test_unhandled_errors_are_sanitized_and_security_headers_are_set(api):
    def fail_client_dependency():
        raise RuntimeError("private internal error detail")

    app.dependency_overrides[get_supabase_client] = fail_client_dependency
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/api/publications/latest")

    assert response.status_code == 500
    assert response.json()["detail"] == "An unexpected server error occurred."
    assert "private internal error detail" not in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


@pytest.mark.parametrize(
    ("content", "filename", "content_type", "expected_status"),
    [
        (b"not a pdf\n%%EOF", "notice.pdf", "application/pdf", 415),
        (VALID_PDF, "notice.txt", "application/pdf", 415),
        (VALID_PDF, "notice.pdf", "text/plain", 415),
    ],
)
def test_rejects_invalid_pdf_files(api, content, filename, content_type, expected_status):
    client, supabase = api

    response = _upload(client, content, filename, content_type)

    assert response.status_code == expected_status
    supabase.storage.from_.return_value.upload.assert_not_called()
    supabase.rpc.assert_not_called()


@pytest.mark.parametrize(
    "feature",
    [
        "javascript", "launch", "open_action", "submit_form", "gotoe",
        "import_data", "xfa", "associated_files", "embedded_file", "rich_media",
    ],
)
def test_rejects_pdf_active_content_and_embedded_files(api, feature):
    client, supabase = api

    response = _upload(client, _create_restricted_pdf(feature))

    assert response.status_code == 415
    assert "unsupported active-content" in response.json()["detail"]
    supabase.storage.from_.return_value.upload.assert_not_called()
    supabase.rpc.assert_not_called()


def test_rejects_files_over_the_server_size_limit(api, monkeypatch):
    client, supabase = api
    monkeypatch.setenv("MAX_PDF_SIZE_BYTES", "10")

    response = _upload(client)

    assert response.status_code == 413
    supabase.storage.from_.return_value.upload.assert_not_called()


def test_accepts_a_pdf_at_the_configured_size_limit(api, monkeypatch):
    client, supabase = api
    monkeypatch.setenv("MAX_PDF_SIZE_BYTES", str(len(VALID_PDF)))
    supabase.rpc.side_effect = _stage_rpc_response

    response = _upload(client)

    assert response.status_code == 201
    supabase.storage.from_.return_value.upload.assert_called_once()


def test_rejects_an_interrupted_truncated_pdf_before_storage(api):
    client, supabase = api

    response = _upload(client, VALID_PDF[:-16])

    assert response.status_code == 415
    supabase.storage.from_.return_value.upload.assert_not_called()
    supabase.rpc.assert_not_called()


def test_rejects_pdf_with_signature_and_eof_but_no_valid_structure(api):
    client, supabase = api
    supabase.rpc.return_value.execute.return_value.data = [
        {
            "id": PUBLICATION_ID,
            "title": "Sample notice",
            "office_name": "Kaithangu MVD Office",
            "original_filename": "notice.pdf",
            "file_size": len(b"%PDF-1.7\n%%EOF\n"),
            "sha256": "a" * 64,
            "status": "pending_review",
            "uploaded_by": STAFF_ID,
            "uploaded_at": "2026-12-20T10:00:00+00:00",
        }
    ]

    response = _upload(client, b"%PDF-1.7\n%%EOF\n")

    assert response.status_code == 415
    supabase.storage.from_.return_value.upload.assert_not_called()


def test_upload_requires_a_bearer_token(api):
    client, supabase = api

    response = client.post(
        "/api/staff/publications",
        data={"title": "Sample notice"},
        files={"file": ("notice.pdf", VALID_PDF, "application/pdf")},
    )

    assert response.status_code == 401
    supabase.auth.get_user.assert_not_called()
    supabase.storage.from_.return_value.upload.assert_not_called()


def test_staff_endpoints_require_a_bearer_token(api):
    client, supabase = api
    requests = [
        ("GET", "/api/staff/publications"),
        ("GET", f"/api/staff/publications/{PUBLICATION_ID}/preview"),
        ("POST", f"/api/staff/publications/{PUBLICATION_ID}/review"),
        ("POST", f"/api/staff/publications/{PUBLICATION_ID}/publish"),
        ("GET", f"/api/staff/publications/{PUBLICATION_ID}/restore-review/preview"),
        ("POST", f"/api/staff/publications/{PUBLICATION_ID}/restore-review"),
        ("POST", f"/api/staff/publications/{PUBLICATION_ID}/restore"),
    ]

    for method, path in requests:
        response = client.request(method, path)
        assert response.status_code == 401

    supabase.auth.get_user.assert_not_called()
    supabase.rpc.assert_not_called()


def test_expired_supabase_token_is_rejected(api):
    client, supabase = api
    supabase.auth.get_user.side_effect = AuthApiError(
        "The staff session is invalid or expired.",
        401,
        "bad_jwt",
    )

    response = _upload(client)

    assert response.status_code == 401
    assert response.json()["detail"] == "The staff session is invalid or expired."
    supabase.storage.from_.return_value.upload.assert_not_called()


def test_upload_rejects_authenticated_non_staff(api):
    client, supabase = api
    supabase.auth.get_user.return_value.user.app_metadata = {"staff": False}

    response = _upload(client)

    assert response.status_code == 403
    supabase.storage.from_.return_value.upload.assert_not_called()


def test_duplicate_pdf_is_not_uploaded_twice(api):
    client, supabase = api
    (
        supabase.table.return_value.select.return_value.eq.return_value.in_
        .return_value.limit.return_value.execute.return_value
    ).data = [{"id": PUBLICATION_ID, "status": "pending_review"}]

    response = _upload(client)

    assert response.status_code == 409
    supabase.storage.from_.return_value.upload.assert_not_called()


def test_valid_pdf_is_staged_with_staff_audit_metadata(api):
    client, supabase = api
    staged = {
        "id": PUBLICATION_ID,
        "title": "Sample notice",
        "office_name": "Kaithangu MVD Office",
        "original_filename": "notice.pdf",
        "file_size": len(VALID_PDF),
        "sha256": "b" * 64,
        "status": "pending_review",
        "uploaded_by": STAFF_ID,
        "uploaded_at": "2026-12-20T10:00:00+00:00",
        "reviewed_by": None,
        "reviewed_at": None,
        "published_by": None,
        "published_at": None,
    }
    supabase.rpc.return_value.execute.return_value.data = [staged]

    response = _upload(client)

    assert response.status_code == 201
    assert response.json()["status"] == "pending_review"
    assert response.json()["uploaded_by"] == STAFF_ID
    supabase.storage.from_.return_value.upload.assert_called_once()
    supabase.rpc.assert_called_once()
    assert supabase.rpc.call_args.args[0] == "stage_publication"


def test_staff_can_stage_review_publish_and_read_a_notice(api, monkeypatch):
    client, supabase = api
    monkeypatch.setenv("PUBLIC_NOTICE_URL", "https://notices.example.test/kaithangu")
    pending = {
        "id": PUBLICATION_ID,
        "title": "Sample notice",
        "office_name": "Kaithangu MVD Office",
        "original_filename": "notice.pdf",
        "storage_path": f"{PUBLICATION_ID}.pdf",
        "file_size": len(VALID_PDF),
        "sha256": "b" * 64,
        "status": "pending_review",
        "uploaded_by": STAFF_ID,
        "uploaded_at": "2026-12-20T10:00:00+00:00",
        "reviewed_by": None,
        "reviewed_at": None,
        "published_by": None,
        "published_at": None,
    }
    reviewed = {
        **pending,
        "reviewed_by": STAFF_ID,
        "reviewed_at": "2026-12-20T10:04:00+00:00",
    }
    published = {
        **reviewed,
        "status": "published",
        "published_by": STAFF_ID,
        "published_at": "2026-12-20T10:05:00+00:00",
    }
    (
        supabase.table.return_value.select.return_value.eq.return_value.limit
        .return_value.execute.return_value
    ).data = [
        {
            "id": PUBLICATION_ID,
            "status": "pending_review",
            "storage_path": f"{PUBLICATION_ID}.pdf",
        }
    ]
    (
        supabase.table.return_value.select.return_value.eq.return_value.order
        .return_value.limit.return_value.execute.return_value
    ).data = [published]

    def rpc_response(function_name, arguments):
        record = {
            "stage_publication": pending,
            "record_publication_preview": pending,
            "review_publication": reviewed,
            "publish_publication": published,
        }[function_name]
        return SimpleNamespace(
            execute=lambda: SimpleNamespace(data=[record]),
        )

    supabase.rpc.side_effect = rpc_response
    headers = {"Authorization": "Bearer valid-staff-token"}

    upload_response = _upload(client)
    preview_response = client.get(
        f"/api/staff/publications/{PUBLICATION_ID}/preview",
        headers=headers,
    )
    review_response = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/review",
        headers=headers,
    )
    publish_response = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/publish",
        headers=headers,
    )
    public_response = client.get("/api/publications/latest")
    qr_response = client.get("/api/public/qr")

    assert upload_response.status_code == 201
    assert preview_response.status_code == 200
    assert review_response.json()["reviewed_by"] == STAFF_ID
    assert publish_response.json()["status"] == "published"
    assert public_response.json()["publication"]["id"] == PUBLICATION_ID
    assert qr_response.json()["public_url"] == "https://notices.example.test/kaithangu"
    assert supabase.rpc.call_count == 4
    supabase.storage.from_.return_value.remove.assert_not_called()


def test_storage_failure_does_not_replace_current_publication(api):
    client, supabase = api
    supabase.storage.from_.return_value.upload.side_effect = StorageException(
        "Storage is unavailable."
    )
    current = _published_record()
    (
        supabase.table.return_value.select.return_value.eq.return_value.order
        .return_value.limit.return_value.execute.return_value
    ).data = [current]

    upload_response = _upload(client)
    current_response = client.get("/api/publications/latest")

    assert upload_response.status_code == 502
    assert current_response.status_code == 200
    assert current_response.json()["publication"]["id"] == PUBLICATION_ID
    supabase.rpc.assert_not_called()


def test_interrupted_storage_upload_attempts_cleanup_and_keeps_current_publication(api):
    client, supabase = api
    supabase.storage.from_.return_value.upload.side_effect = httpx.ReadTimeout(
        "Upload response lost after the storage service accepted the file."
    )
    current = _published_record()
    (
        supabase.table.return_value.select.return_value.eq.return_value.order
        .return_value.limit.return_value.execute.return_value
    ).data = [current]

    upload_response = _upload(client)
    current_response = client.get("/api/publications/latest")

    assert upload_response.status_code == 502
    assert current_response.json()["publication"]["id"] == PUBLICATION_ID
    supabase.storage.from_.return_value.remove.assert_called_once()
    supabase.rpc.assert_not_called()


def test_database_write_timeout_keeps_uncertain_storage_object_private(api):
    client, supabase = api
    supabase.rpc.return_value.execute.side_effect = httpx.ReadTimeout(
        "Database response lost after write."
    )
    current = _published_record()
    (
        supabase.table.return_value.select.return_value.eq.return_value.order
        .return_value.limit.return_value.execute.return_value
    ).data = [current]

    upload_response = _upload(client)
    current_response = client.get("/api/publications/latest")

    assert upload_response.status_code == 502
    assert current_response.json()["publication"]["id"] == PUBLICATION_ID
    supabase.storage.from_.return_value.upload.assert_called_once()
    supabase.storage.from_.return_value.remove.assert_not_called()


def test_database_insert_failure_cleans_new_upload_and_preserves_current(api):
    client, supabase = api
    supabase.rpc.return_value.execute.side_effect = APIError(
        {"message": "database internal detail", "code": "XX000"}
    )
    current = _published_record()
    (
        supabase.table.return_value.select.return_value.eq.return_value.order
        .return_value.limit.return_value.execute.return_value
    ).data = [current]

    upload_response = _upload(client)
    current_response = client.get("/api/publications/latest")

    assert upload_response.status_code == 502
    assert "database internal detail" not in upload_response.json()["detail"]
    assert current_response.json()["publication"]["id"] == PUBLICATION_ID
    supabase.storage.from_.return_value.remove.assert_called_once()


def test_database_read_failure_returns_safe_public_error(api):
    client, supabase = api
    query = (
        supabase.table.return_value.select.return_value.eq.return_value.order
        .return_value.limit.return_value
    )
    query.execute.side_effect = APIError(
        {"message": "database internal detail", "code": "XX000"}
    )

    response = client.get("/api/publications/latest")

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "The publication service is temporarily unavailable. Please retry."
    )
    assert "database internal detail" not in response.json()["detail"]


def test_storage_signed_url_failure_returns_safe_public_error(api):
    client, supabase = api
    current = _published_record()
    (
        supabase.table.return_value.select.return_value.eq.return_value.order
        .return_value.limit.return_value.execute.return_value
    ).data = [current]
    supabase.storage.from_.return_value.create_signed_url.side_effect = StorageException(
        "private storage path detail"
    )

    response = client.get("/api/publications/latest")

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "The publication service is temporarily unavailable. Please retry."
    )
    assert "private storage path detail" not in response.json()["detail"]


def test_failed_publication_keeps_previous_publication_current(api):
    client, supabase = api
    supabase.rpc.return_value.execute.side_effect = APIError(
        {"message": "publication transaction failed", "code": "XX000"}
    )
    current = _published_record()
    (
        supabase.table.return_value.select.return_value.eq.return_value.order
        .return_value.limit.return_value.execute.return_value
    ).data = [current]

    publish_response = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/publish",
        headers={"Authorization": "Bearer valid-staff-token"},
    )
    current_response = client.get("/api/publications/latest")

    assert publish_response.status_code == 502
    assert current_response.status_code == 200
    assert current_response.json()["publication"]["id"] == PUBLICATION_ID
    assert current_response.json()["publication"]["title"] == "Existing published notice"
    supabase.storage.from_.return_value.remove.assert_not_called()
    supabase.rpc.assert_called_once_with(
        "publish_publication",
        {"p_publication_id": PUBLICATION_ID, "p_staff_id": STAFF_ID},
    )


def test_publish_response_timeout_after_commit_exposes_the_committed_publication(api):
    client, supabase = api
    latest = {"record": _published_record()}
    replacement = {
        **_published_record(),
        "id": "6f3a2eb8-cf7e-45bd-a2ea-937565c59f8b",
        "title": "Replacement notice",
        "storage_path": "replacement.pdf",
        "published_at": "2026-12-20T11:00:00+00:00",
    }
    query = (
        supabase.table.return_value.select.return_value.eq.return_value.order
        .return_value.limit.return_value
    )
    query.execute.side_effect = lambda: SimpleNamespace(data=[latest["record"]])

    def commit_then_timeout():
        latest["record"] = replacement
        raise httpx.ReadTimeout("Server committed before its response was lost.")

    supabase.rpc.return_value.execute.side_effect = commit_then_timeout
    publish_response = client.post(
        f"/api/staff/publications/{replacement['id']}/publish",
        headers={"Authorization": "Bearer valid-staff-token"},
    )
    current_response = client.get("/api/publications/latest")

    assert publish_response.status_code == 502
    assert current_response.status_code == 200
    assert current_response.json()["publication"]["id"] == replacement["id"]
    assert current_response.json()["publication"]["title"] == "Replacement notice"


def test_review_confirmation_is_recorded_for_authenticated_staff(api):
    client, supabase = api
    reviewed = {
        **_published_record(),
        "status": "pending_review",
        "published_by": None,
        "published_at": None,
        "reviewed_at": "2026-12-20T10:04:00+00:00",
    }
    supabase.rpc.return_value.execute.return_value.data = [reviewed]

    response = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/review",
        headers={"Authorization": "Bearer valid-staff-token"},
    )

    assert response.status_code == 200
    assert response.json()["reviewed_by"] == STAFF_ID
    supabase.rpc.assert_called_once_with(
        "review_publication",
        {"p_publication_id": PUBLICATION_ID, "p_staff_id": STAFF_ID},
    )


def test_publish_rejects_a_database_review_conflict(api):
    client, supabase = api
    supabase.rpc.return_value.execute.side_effect = APIError(
        {"message": "publication review is required", "code": "23514"}
    )

    response = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/publish",
        headers={"Authorization": "Bearer valid-staff-token"},
    )

    assert response.status_code == 409


def test_public_latest_uses_private_signed_urls_without_audit_metadata(api):
    client, supabase = api
    current = _published_record()
    (
        supabase.table.return_value.select.return_value.eq.return_value.order
        .return_value.limit.return_value.execute.return_value
    ).data = [current]

    response = client.get("/api/publications/latest")

    publication = response.json()["publication"]
    assert response.status_code == 200
    assert publication["pdf_url"].startswith("https://storage.example.test/signed/")
    assert publication["pdf_download_url"].startswith(
        "https://storage.example.test/signed/"
    )
    assert publication["pdf_url"] != publication["pdf_download_url"]
    assert "sha256" not in publication
    assert "uploaded_by" not in publication
    assert "published_by" not in publication
    signed_url_calls = supabase.storage.from_.return_value.create_signed_url.call_args_list
    assert signed_url_calls[-1].args[2] == {"download": "existing.pdf"}


def test_private_bucket_is_required_before_upload(api):
    client, supabase = api
    supabase.storage.get_bucket.return_value.public = True

    response = _upload(client)

    assert response.status_code == 503
    supabase.storage.from_.return_value.upload.assert_not_called()


def test_previous_publication_is_listed_and_can_be_previewed(api):
    client, supabase = api
    previous = {
        **_published_record(),
        "status": "superseded",
        "storage_path": "previous-version.pdf",
        "sha256": hashlib.sha256(VALID_PDF).hexdigest(),
    }
    current = {
        **_published_record(),
        "id": "6f3a2eb8-cf7e-45bd-a2ea-937565c59f8b",
        "title": "Current publication",
    }
    (
        supabase.table.return_value.select.return_value.order
        .return_value.execute.return_value
    ).data = [current, previous]
    (
        supabase.table.return_value.select.return_value.eq.return_value.limit
        .return_value.execute.return_value
    ).data = [{"id": PUBLICATION_ID, "storage_path": "previous-version.pdf"}]

    history_response = client.get(
        "/api/staff/publications",
        headers={"Authorization": "Bearer valid-staff-token"},
    )
    preview_response = client.get(
        f"/api/staff/publications/{PUBLICATION_ID}/preview",
        headers={"Authorization": "Bearer valid-staff-token"},
    )

    items = history_response.json()["items"]
    assert any(item["id"] == PUBLICATION_ID and item["status"] == "superseded" for item in items)
    assert preview_response.status_code == 200
    assert preview_response.json()["pdf_url"].startswith(
        "https://storage.example.test/signed/previous-version.pdf"
    )


def test_previous_publication_can_be_restored_after_storage_check(api):
    client, supabase = api
    previous = {
        **_published_record(),
        "status": "superseded",
        "storage_path": "previous-version.pdf",
    }
    restored = {
        **previous,
        "status": "published",
        "published_at": "2026-12-20T12:00:00+00:00",
    }
    (
        supabase.table.return_value.select.return_value.eq.return_value.limit
        .return_value.execute.return_value
    ).data = [
        {
            "id": PUBLICATION_ID,
            "status": "superseded",
            "storage_path": "previous-version.pdf",
            "sha256": hashlib.sha256(VALID_PDF).hexdigest(),
            "previewed_by": STAFF_ID,
            "previewed_at": "2026-12-20T11:00:00+00:00",
            "reviewed_by": STAFF_ID,
            "reviewed_at": "2026-12-20T11:01:00+00:00",
        }
    ]
    supabase.storage.from_.return_value.download.return_value = VALID_PDF

    restore_review = {
        "publication_id": PUBLICATION_ID,
        "publication_sha256": hashlib.sha256(VALID_PDF).hexdigest(),
        "previewed_by": STAFF_ID,
        "previewed_at": "2026-12-20T11:00:00+00:00",
        "reviewed_by": STAFF_ID,
        "reviewed_at": "2026-12-20T11:01:00+00:00",
    }

    def rpc_response(function_name, arguments):
        record = restore_review if function_name in {
            "preview_restore_publication",
            "acknowledge_restore_publication",
        } else restored
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=[record]))

    supabase.rpc.side_effect = rpc_response

    preview_response = client.get(
        f"/api/staff/publications/{PUBLICATION_ID}/restore-review/preview",
        headers={"Authorization": "Bearer valid-staff-token"},
    )
    acknowledgement_response = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/restore-review",
        headers={"Authorization": "Bearer valid-staff-token"},
    )
    response = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/restore",
        headers={"Authorization": "Bearer valid-staff-token"},
    )

    assert preview_response.status_code == 200
    assert preview_response.json()["pdf_url"].startswith("https://storage.example.test/signed/")
    assert acknowledgement_response.status_code == 200
    assert response.status_code == 200
    assert response.json()["id"] == PUBLICATION_ID
    assert response.json()["status"] == "published"
    assert (
        supabase.storage.from_.return_value.download.call_args.args[0]
        == "previous-version.pdf"
    )
    assert supabase.rpc.call_count == 3
    assert [call.args[0] for call in supabase.rpc.call_args_list] == [
        "preview_restore_publication",
        "acknowledge_restore_publication",
        "restore_publication",
    ]


def test_cancelled_restore_preview_can_be_replaced_by_another_staff_member(api):
    client, supabase = api
    expected_hash = hashlib.sha256(VALID_PDF).hexdigest()
    (
        supabase.table.return_value.select.return_value.eq.return_value.limit
        .return_value.execute.return_value
    ).data = [
        {
            "id": PUBLICATION_ID,
            "status": "superseded",
            "storage_path": "previous-version.pdf",
            "sha256": expected_hash,
        }
    ]
    supabase.storage.from_.return_value.download.return_value = VALID_PDF
    restored = {
        "id": PUBLICATION_ID,
        "title": "Previous notice",
        "office_name": "Test office",
        "original_filename": "previous.pdf",
        "file_size": len(VALID_PDF),
        "sha256": expected_hash,
        "status": "published",
        "uploaded_by": STAFF_ID,
        "uploaded_at": "2026-12-20T10:00:00+00:00",
        "published_by": OTHER_STAFF_ID,
        "published_at": "2026-12-20T11:00:00+00:00",
    }
    supabase.rpc.side_effect = lambda function_name, arguments: SimpleNamespace(
        execute=lambda: SimpleNamespace(
            data=[restored]
            if function_name == "restore_publication"
            else [{
                "publication_id": PUBLICATION_ID,
                "publication_sha256": expected_hash,
                "previewed_by": arguments["p_staff_id"],
                "reviewed_by": arguments["p_staff_id"]
                if function_name == "acknowledge_restore_publication"
                else None,
            }]
        )
    )

    first_preview = client.get(
        f"/api/staff/publications/{PUBLICATION_ID}/restore-review/preview",
        headers={"Authorization": "Bearer valid-staff-token"},
    )
    # The first staff member abandons the preview before acknowledging it.
    supabase.auth.get_user.return_value.user.id = OTHER_STAFF_ID
    second_preview = client.get(
        f"/api/staff/publications/{PUBLICATION_ID}/restore-review/preview",
        headers={"Authorization": "Bearer valid-staff-token"},
    )
    acknowledgement = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/restore-review",
        headers={"Authorization": "Bearer valid-staff-token"},
    )
    restored_response = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/restore",
        headers={"Authorization": "Bearer valid-staff-token"},
    )

    assert first_preview.status_code == 200
    assert second_preview.status_code == 200
    assert acknowledgement.status_code == 200
    assert restored_response.status_code == 200
    preview_calls = [
        call for call in supabase.rpc.call_args_list
        if call.args[0] == "preview_restore_publication"
    ]
    assert [call.args[1]["p_staff_id"] for call in preview_calls] == [
        STAFF_ID,
        OTHER_STAFF_ID,
    ]
    assert supabase.rpc.call_args_list[-2].args == (
        "acknowledge_restore_publication",
        {
            "p_publication_id": PUBLICATION_ID,
            "p_publication_sha256": expected_hash,
            "p_staff_id": OTHER_STAFF_ID,
        },
    )


def test_restore_does_not_publish_when_previous_pdf_is_unavailable(api):
    client, supabase = api
    (
        supabase.table.return_value.select.return_value.eq.return_value.limit
        .return_value.execute.return_value
    ).data = [
        {
            "id": PUBLICATION_ID,
            "status": "superseded",
            "storage_path": "missing-previous-version.pdf",
            "sha256": hashlib.sha256(VALID_PDF).hexdigest(),
            "previewed_by": STAFF_ID,
            "previewed_at": "2026-12-20T11:00:00+00:00",
            "reviewed_by": STAFF_ID,
            "reviewed_at": "2026-12-20T11:01:00+00:00",
        }
    ]
    supabase.storage.from_.return_value.download.side_effect = StorageException(
        "Stored PDF is unavailable."
    )

    response = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/restore",
        headers={"Authorization": "Bearer valid-staff-token"},
    )

    assert response.status_code == 502
    supabase.rpc.assert_not_called()


def test_restore_acknowledgement_requires_fresh_preview(api):
    client, supabase = api
    (
        supabase.table.return_value.select.return_value.eq.return_value.limit
        .return_value.execute.return_value
    ).data = [
        {
            "id": PUBLICATION_ID,
            "status": "superseded",
            "storage_path": "previous-version.pdf",
            "sha256": hashlib.sha256(VALID_PDF).hexdigest(),
        }
    ]
    supabase.storage.from_.return_value.download.return_value = VALID_PDF
    supabase.rpc.return_value.execute.side_effect = APIError(
        {"message": "A fresh restore preview is required before acknowledgement", "code": "23514"}
    )

    response = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/restore-review",
        headers={"Authorization": "Bearer valid-staff-token"},
    )

    assert response.status_code == 409
    assert "fresh restore preview" in response.json()["detail"]
    supabase.rpc.assert_called_once_with(
        "acknowledge_restore_publication",
        {
            "p_publication_id": PUBLICATION_ID,
            "p_publication_sha256": hashlib.sha256(VALID_PDF).hexdigest(),
            "p_staff_id": STAFF_ID,
        },
    )


def test_restore_acknowledgement_rejects_another_staff_member(api):
    client, supabase = api
    (
        supabase.table.return_value.select.return_value.eq.return_value.limit
        .return_value.execute.return_value
    ).data = [
        {
            "id": PUBLICATION_ID,
            "status": "superseded",
            "storage_path": "previous-version.pdf",
            "sha256": hashlib.sha256(VALID_PDF).hexdigest(),
        }
    ]
    supabase.storage.from_.return_value.download.return_value = VALID_PDF
    supabase.rpc.return_value.execute.side_effect = APIError(
        {"message": "The restore review belongs to another staff member", "code": "23514"}
    )

    response = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/restore-review",
        headers={"Authorization": "Bearer valid-staff-token"},
    )

    assert response.status_code == 409
    assert "same staff member" in response.json()["detail"]


@pytest.mark.parametrize(
    "downloaded, expected_status",
    [
        (b"not the stored PDF", 409),
        (b"", 502),
        (None, 502),
    ],
)
def test_restore_rejects_missing_or_hash_mismatched_pdf_without_publishing(
    api, downloaded, expected_status
):
    client, supabase = api
    expected_hash = hashlib.sha256(VALID_PDF).hexdigest()
    (
        supabase.table.return_value.select.return_value.eq.return_value.limit
        .return_value.execute.return_value
    ).data = [
        {
            "id": PUBLICATION_ID,
            "status": "superseded",
            "storage_path": "previous-version.pdf",
            "sha256": expected_hash,
            "previewed_by": STAFF_ID,
            "previewed_at": "2026-12-20T11:00:00+00:00",
            "reviewed_by": STAFF_ID,
            "reviewed_at": "2026-12-20T11:01:00+00:00",
        }
    ]
    supabase.storage.from_.return_value.download.return_value = downloaded

    response = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/restore",
        headers={"Authorization": "Bearer valid-staff-token"},
    )

    assert response.status_code == expected_status
    supabase.rpc.assert_not_called()


def test_restore_rejects_storage_error_without_publishing(api):
    client, supabase = api
    (
        supabase.table.return_value.select.return_value.eq.return_value.limit
        .return_value.execute.return_value
    ).data = [
        {
            "id": PUBLICATION_ID,
            "status": "superseded",
            "storage_path": "previous-version.pdf",
            "sha256": hashlib.sha256(VALID_PDF).hexdigest(),
            "previewed_by": STAFF_ID,
            "previewed_at": "2026-12-20T11:00:00+00:00",
            "reviewed_by": STAFF_ID,
            "reviewed_at": "2026-12-20T11:01:00+00:00",
        }
    ]
    supabase.storage.from_.return_value.download.side_effect = StorageException(
        "Storage is unavailable."
    )

    response = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/restore",
        headers={"Authorization": "Bearer valid-staff-token"},
    )

    assert response.status_code == 502
    supabase.rpc.assert_not_called()


def test_publish_without_preview_is_rejected_by_backend(api):
    client, supabase = api
    supabase.rpc.return_value.execute.side_effect = APIError(
        {"message": "Publication review is required", "code": "23514"}
    )

    response = client.post(
        f"/api/staff/publications/{PUBLICATION_ID}/publish",
        headers={"Authorization": "Bearer valid-staff-token"},
    )

    assert response.status_code == 409
    supabase.rpc.assert_called_once_with(
        "publish_publication",
        {"p_publication_id": PUBLICATION_ID, "p_staff_id": STAFF_ID},
    )


def test_review_acknowledgement_is_bound_to_publication_and_staff(api):
    client, supabase = api
    other_publication_id = "6f3a2eb8-cf7e-45bd-a2ea-937565c59f8b"
    supabase.rpc.return_value.execute.side_effect = APIError(
        {"message": "Publication was reviewed by another staff member", "code": "23514"}
    )

    response = client.post(
        f"/api/staff/publications/{other_publication_id}/publish",
        headers={"Authorization": "Bearer valid-staff-token"},
    )

    assert response.status_code == 409
    supabase.rpc.assert_called_once_with(
        "publish_publication",
        {"p_publication_id": other_publication_id, "p_staff_id": STAFF_ID},
    )


def test_latest_publication_is_refreshed_for_each_request_and_not_cached(api):
    client, supabase = api
    old_publication = _published_record()
    new_publication = {
        **_published_record(),
        "id": "6f3a2eb8-cf7e-45bd-a2ea-937565c59f8b",
        "title": "New published notice",
        "published_at": "2026-12-20T11:00:00+00:00",
    }
    query = (
        supabase.table.return_value.select.return_value.eq.return_value.order
        .return_value.limit.return_value
    )
    query.execute.side_effect = [
        SimpleNamespace(data=[old_publication]),
        SimpleNamespace(data=[new_publication]),
    ]

    first = client.get("/api/publications/latest")
    second = client.get("/api/publications/latest")

    assert first.json()["publication"]["id"] == PUBLICATION_ID
    assert second.json()["publication"]["id"] == new_publication["id"]
    assert second.json()["publication"]["title"] == "New published notice"
    assert second.json()["publication"]["last_updated_at"] == new_publication["published_at"]
    assert second.headers["cache-control"] == (
        "no-store, no-cache, must-revalidate, max-age=0"
    )
    assert second.headers["pragma"] == "no-cache"
    assert query.execute.call_count == 2


def test_multiple_visitors_can_fetch_the_latest_publication_concurrently(api):
    client, supabase = api
    current = _published_record()
    (
        supabase.table.return_value.select.return_value.eq.return_value.order
        .return_value.limit.return_value.execute.return_value
    ).data = [current]

    with ThreadPoolExecutor(max_workers=8) as visitors:
        responses = list(visitors.map(lambda _: client.get("/api/publications/latest"), range(16)))

    assert all(response.status_code == 200 for response in responses)
    assert all(response.json()["publication"]["id"] == PUBLICATION_ID for response in responses)
    query = (
        supabase.table.return_value.select.return_value.eq.return_value.order
        .return_value.limit.return_value
    )
    assert query.execute.call_count == 16
    assert supabase.storage.from_.return_value.create_signed_url.call_count == 32


def test_two_staff_uploads_can_stage_distinct_documents_concurrently(api):
    client, supabase = api
    supabase.rpc.side_effect = _stage_rpc_response

    with ThreadPoolExecutor(max_workers=2) as staff:
        responses = list(
            staff.map(
                lambda content: _upload(client, content),
                [VALID_PDF, ANOTHER_VALID_PDF],
            )
        )

    assert all(response.status_code == 201 for response in responses)
    storage_calls = supabase.storage.from_.return_value.upload.call_args_list
    assert len(storage_calls) == 2
    assert storage_calls[0].args[0] != storage_calls[1].args[0]
    assert supabase.rpc.call_count == 2


def test_qr_destination_is_independent_of_publication_changes(api, monkeypatch):
    client, supabase = api
    public_url = "https://notices.example.test/kaithangu"
    monkeypatch.setenv("PUBLIC_NOTICE_URL", public_url)
    old_publication = _published_record()
    new_publication = {
        **_published_record(),
        "id": "6f3a2eb8-cf7e-45bd-a2ea-937565c59f8b",
        "title": "New published notice",
        "published_at": "2026-12-20T11:00:00+00:00",
    }
    query = (
        supabase.table.return_value.select.return_value.eq.return_value.order
        .return_value.limit.return_value
    )
    query.execute.side_effect = [
        SimpleNamespace(data=[old_publication]),
        SimpleNamespace(data=[new_publication]),
    ]

    qr_before = client.get("/api/public/qr")
    qr_image_before = client.get("/api/public/qr.png")
    first_publication = client.get("/api/publications/latest")
    second_publication = client.get("/api/publications/latest")
    qr_after = client.get("/api/public/qr")
    qr_image = client.get("/api/public/qr.png")
    qr_download = client.get("/api/public/qr.png/download")

    assert qr_before.json()["public_url"] == public_url
    assert qr_after.json()["public_url"] == public_url
    assert qr_image_before.content == qr_image.content
    assert first_publication.json()["publication"]["id"] == PUBLICATION_ID
    assert second_publication.json()["publication"]["id"] == new_publication["id"]
    qr_code = create_public_notice_qr(qr_after.json()["public_url"])
    assert qr_code.data_list[0].data == public_url.encode()
    assert qr_image.status_code == 200
    assert qr_image.headers["content-type"] == "image/png"
    assert qr_image.content.startswith(b"\x89PNG\r\n\x1a\n")
    assert qr_image.headers["cache-control"] == (
        "no-store, no-cache, must-revalidate, max-age=0"
    )
    assert qr_download.headers["content-disposition"].startswith("attachment;")
    with Image.open(BytesIO(qr_download.content)) as image:
        assert image.format == "PNG"
        assert image.info["dpi"][0] == pytest.approx(300, abs=1)


@pytest.mark.parametrize(
    "public_url",
    [
        "https://notices.example.test/current.pdf",
        "https://project.supabase.co/storage/v1/object/public/notices/current.pdf",
        "https://notices.example.test/current?token=temporary",
        "https://notices.example.test:99999/kaithangu",
    ],
)
def test_qr_refuses_pdf_and_temporary_storage_destinations(api, monkeypatch, public_url):
    client, _ = api
    monkeypatch.setenv("PUBLIC_NOTICE_URL", public_url)

    response = client.get("/api/public/qr")

    assert response.status_code == 503
    assert "PUBLIC_NOTICE_URL" in response.json()["detail"]
