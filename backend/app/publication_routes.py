import hashlib
import hmac
from io import BytesIO
import logging
import os
from pathlib import PurePosixPath
from uuid import UUID, uuid4

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from postgrest.exceptions import APIError
from pypdf import PdfReader
from pypdf.errors import PyPdfError
from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject
from storage3.utils import StorageException
from supabase import Client

from app.auth import StaffIdentity, require_staff_user
from app.config import (
    get_max_pdf_size_bytes,
    get_publication_office_name,
    get_signed_url_ttl_seconds,
    get_storage_bucket,
    get_supabase_client,
)

logger = logging.getLogger(__name__)
router = APIRouter()
PDF_SIGNATURE = b"%PDF-"
PDF_EOF = b"%%EOF"
DATABASE_TABLE = "publications"
FORBIDDEN_PDF_KEYS = {
    "/XFA",
    "/AF",
    "/EmbeddedFile",
    "/EmbeddedFiles",
    "/RichMedia",
    "/FileAttachment",
    "/JavaScript",
    "/JS",
    "/OpenAction",
}
SAFE_PDF_ACTIONS = {"/URI", "/GoTo"}
ACTION_CONTAINER_KEYS = {"/A", "/Next"}


def _pdf_contains_active_content(reader: PdfReader) -> bool:
    visited: set[tuple[int, int]] = set()

    def visit(value, action_context: bool = False) -> bool:
        if isinstance(value, IndirectObject):
            reference = (value.idnum, value.generation)
            if reference in visited:
                return False
            visited.add(reference)
            value = value.get_object()

        if isinstance(value, DictionaryObject):
            for key, child in value.items():
                key_name = str(key)
                if key_name in FORBIDDEN_PDF_KEYS or key_name == "/AA":
                    return True
                if key_name == "/S" and action_context:
                    if str(child) not in SAFE_PDF_ACTIONS:
                        return True
                if visit(child, action_context or key_name in ACTION_CONTAINER_KEYS):
                    return True
            return False
        if isinstance(value, ArrayObject):
            return any(visit(child, action_context) for child in value)
        return False

    return visit(reader.trailer)


def _require_client(client: Client | None) -> Client:
    if client is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase backend configuration is missing.",
        )
    return client


def _ensure_private_bucket(client: Client) -> None:
    bucket_name = get_storage_bucket()
    if not bucket_name:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The private storage bucket name is missing.",
        )

    try:
        bucket = client.storage.get_bucket(bucket_name)
    except (StorageException, httpx.HTTPError) as error:
        raise _api_failure("Could not verify the private PDF bucket.", error) from error

    if bucket.public:
        logger.error("The configured PDF bucket is public; refusing publication access.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The PDF storage bucket must be private.",
        )


def _safe_filename(filename: str | None) -> str:
    normalized = (filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    if (
        not normalized
        or len(normalized) > 255
        or PurePosixPath(normalized).suffix.lower() != ".pdf"
    ):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Choose a file with a .pdf extension.",
        )
    return normalized


def _validate_pdf(
    content_type: str | None,
    filename: str | None,
    contents: bytes,
) -> str:
    safe_filename = _safe_filename(filename)
    if content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="The uploaded file must have the application/pdf media type.",
        )
    if PDF_SIGNATURE not in contents[:1024] or PDF_EOF not in contents[-1024:]:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="The file does not have a valid PDF signature and ending marker.",
        )
    try:
        reader = PdfReader(BytesIO(contents), strict=True)
        if reader.is_encrypted:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Password-protected PDF files cannot be published.",
            )
        len(reader.pages)
        if _pdf_contains_active_content(reader):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=(
                    "The PDF contains an unsupported active-content or embedded-file "
                    "structure."
                ),
            )
    except (PyPdfError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="The uploaded file is not a structurally valid PDF.",
        ) from error
    return safe_filename


def _api_failure(message: str, error: Exception) -> HTTPException:
    logger.exception(message)
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="The publication service is temporarily unavailable. Please retry.",
    )


def _cleanup_uploaded_file(client: Client, storage_path: str) -> None:
    try:
        client.storage.from_(get_storage_bucket()).remove([storage_path])
    except (StorageException, httpx.HTTPError):
        logger.exception("Could not clean up an unreferenced private PDF object.")


def _publication_record(row: dict) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "office_name": row["office_name"],
        "original_filename": row["original_filename"],
        "file_size": row["file_size"],
        "sha256": row["sha256"],
        "status": row["status"],
        "uploaded_by": row["uploaded_by"],
        "uploaded_at": row["uploaded_at"],
        "reviewed_by": row.get("reviewed_by"),
        "reviewed_at": row.get("reviewed_at"),
        "published_by": row.get("published_by"),
        "published_at": row.get("published_at"),
    }


def _rows(response) -> list[dict]:
    data = getattr(response, "data", None)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return [data]
    return []


def _signed_url(
    client: Client,
    storage_path: str,
    download_filename: str | None = None,
) -> str:
    _ensure_private_bucket(client)
    try:
        ttl_seconds = get_signed_url_ttl_seconds()
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The signed URL lifetime is incorrectly configured on the server.",
        ) from error

    try:
        options = {"download": download_filename} if download_filename else None
        result = client.storage.from_(get_storage_bucket()).create_signed_url(
            storage_path,
            ttl_seconds,
            options,
        )
    except (StorageException, httpx.HTTPError) as error:
        raise _api_failure("Could not create a short-lived PDF URL.", error) from error

    url = result.get("signedURL") or result.get("signedUrl")
    if not url:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The publication service could not create a PDF viewing link.",
        )
    return url


def _download_and_verify_pdf(
    client: Client,
    storage_path: str,
    expected_sha256: str | None,
) -> None:
    """Read the private object and verify its stored integrity digest."""
    _ensure_private_bucket(client)
    if not expected_sha256:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The previous publication has no integrity hash.",
        )

    try:
        contents = client.storage.from_(get_storage_bucket()).download(storage_path)
    except (StorageException, httpx.HTTPError) as error:
        raise _api_failure("Could not download the previous private PDF for verification.", error) from error

    if not isinstance(contents, (bytes, bytearray, memoryview)) or not contents:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The previous publication PDF is missing or unreadable.",
        )

    actual_sha256 = hashlib.sha256(bytes(contents)).hexdigest()
    if not hmac.compare_digest(actual_sha256, expected_sha256):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The previous publication PDF failed integrity verification.",
        )


@router.post("/api/staff/publications", status_code=status.HTTP_201_CREATED)
async def stage_publication(
    file: UploadFile = File(...),
    title: str = Form(..., min_length=1, max_length=160),
    staff: StaffIdentity = Depends(require_staff_user),
    client: Client | None = Depends(get_supabase_client),
):
    supabase = _require_client(client)
    try:
        max_size = get_max_pdf_size_bytes()
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The PDF size limit is incorrectly configured on the server.",
        ) from error

    if file.size is not None and file.size > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"PDF files must be {max_size} bytes or smaller.",
        )

    try:
        contents = await file.read(max_size + 1)
    finally:
        await file.close()

    if len(contents) > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"PDF files must be {max_size} bytes or smaller.",
        )

    safe_filename = _validate_pdf(file.content_type, file.filename, contents)
    normalized_title = " ".join(title.split())
    if not normalized_title:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A publication title is required.",
        )

    digest = hashlib.sha256(contents).hexdigest()
    try:
        existing = (
            supabase.table(DATABASE_TABLE)
            .select("id,status")
            .eq("sha256", digest)
            .in_("status", ["pending_review", "published"])
            .limit(1)
            .execute()
        )
    except (APIError, httpx.HTTPError) as error:
        raise _api_failure("Could not check for duplicate publications.", error) from error

    if _rows(existing):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This exact PDF is already awaiting review or is currently published.",
        )

    _ensure_private_bucket(supabase)
    publication_id = str(uuid4())
    storage_path = f"{publication_id}.pdf"
    try:
        supabase.storage.from_(get_storage_bucket()).upload(
            storage_path,
            contents,
            {
                "content-type": "application/pdf",
                "cache-control": "0",
                "upsert": "false",
            },
        )
    except httpx.HTTPError as error:
        _cleanup_uploaded_file(supabase, storage_path)
        raise _api_failure(
            "PDF upload outcome was uncertain; attempted to remove its private object.",
            error,
        ) from error
    except StorageException as error:
        raise _api_failure("Could not upload the PDF to private storage.", error) from error

    try:
        inserted = supabase.rpc(
            "stage_publication",
            {
                "p_publication_id": publication_id,
                "p_title": normalized_title,
                "p_office_name": get_publication_office_name(),
                "p_original_filename": safe_filename,
                "p_storage_path": storage_path,
                "p_file_size": len(contents),
                "p_sha256": digest,
                "p_staff_id": staff.id,
            },
        ).execute()
    except APIError as error:
        _cleanup_uploaded_file(supabase, storage_path)
        if error.code == "42501":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account is not authorised to stage publications.",
            ) from error
        if error.code == "23505":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This exact PDF is already awaiting review or has already been published.",
            ) from error
        if error.code == "22023":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="The publication metadata is invalid.",
            ) from error
        raise _api_failure("Could not save the publication metadata.", error) from error
    except httpx.HTTPError as error:
        raise _api_failure(
            "Publication metadata write had an uncertain result; keeping its private PDF object.",
            error,
        ) from error

    records = _rows(inserted)
    if not records:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The publication service returned no staged record.",
        )
    return _publication_record(records[0])


@router.get("/api/staff/publications")
def list_publications(
    staff: StaffIdentity = Depends(require_staff_user),
    client: Client | None = Depends(get_supabase_client),
):
    supabase = _require_client(client)
    _ensure_private_bucket(supabase)
    try:
        response = (
            supabase.table(DATABASE_TABLE)
            .select("*")
            .order("uploaded_at", desc=True)
            .execute()
        )
    except (APIError, httpx.HTTPError) as error:
        raise _api_failure("Could not load publication history.", error) from error

    items = [_publication_record(row) for row in _rows(response)]
    current = next((item for item in items if item["status"] == "published"), None)
    return {"current": current, "items": items}


@router.post("/api/staff/publications/{publication_id}/publish")
def publish_publication(
    publication_id: UUID,
    staff: StaffIdentity = Depends(require_staff_user),
    client: Client | None = Depends(get_supabase_client),
):
    supabase = _require_client(client)
    _ensure_private_bucket(supabase)
    try:
        response = supabase.rpc(
            "publish_publication",
            {
                "p_publication_id": str(publication_id),
                "p_staff_id": staff.id,
            },
        ).execute()
    except APIError as error:
        if error.code == "P0002":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The staged publication was not found.",
            ) from error
        if error.code == "42501":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account is not authorised to publish notices.",
            ) from error
        if error.code in {"23505", "23514"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "This publication cannot be published until the same authorised "
                    "staff member has successfully previewed and reviewed it."
                ),
            ) from error
        raise _api_failure("Could not publish the staged notice.", error) from error
    except httpx.HTTPError as error:
        raise _api_failure("Could not publish the staged notice.", error) from error

    records = _rows(response)
    if not records:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The publication service returned no publication record.",
        )
    return _publication_record(records[0])


@router.get("/api/staff/publications/{publication_id}/restore-review/preview")
def preview_restore_publication(
    publication_id: UUID,
    staff: StaffIdentity = Depends(require_staff_user),
    client: Client | None = Depends(get_supabase_client),
):
    supabase = _require_client(client)
    try:
        response = (
            supabase.table(DATABASE_TABLE)
            .select("id,status,storage_path,sha256")
            .eq("id", str(publication_id))
            .limit(1)
            .execute()
        )
    except (APIError, httpx.HTTPError) as error:
        raise _api_failure("Could not load the publication for restore review.", error) from error

    records = _rows(response)
    if not records:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The previous publication was not found.",
        )
    previous = records[0]
    if previous["status"] != "superseded":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only a superseded publication can receive a restore preview.",
        )

    _download_and_verify_pdf(supabase, previous["storage_path"], previous.get("sha256"))
    pdf_url = _signed_url(supabase, previous["storage_path"])
    try:
        supabase.rpc(
            "preview_restore_publication",
            {
                "p_publication_id": str(publication_id),
                "p_publication_sha256": previous["sha256"],
                "p_staff_id": staff.id,
            },
        ).execute()
    except APIError as error:
        if error.code == "P0002":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The previous publication was not found.",
            ) from error
        if error.code == "42501":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account is not authorised to review restorations.",
            ) from error
        if error.code == "23514":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The restore review belongs to another staff member or the publication is invalid.",
            ) from error
        raise _api_failure("Could not record the restore preview.", error) from error
    except httpx.HTTPError as error:
        raise _api_failure("Could not record the restore preview.", error) from error

    return {"pdf_url": pdf_url}


@router.post("/api/staff/publications/{publication_id}/restore-review")
def acknowledge_restore_publication(
    publication_id: UUID,
    staff: StaffIdentity = Depends(require_staff_user),
    client: Client | None = Depends(get_supabase_client),
):
    supabase = _require_client(client)
    try:
        response = (
            supabase.table(DATABASE_TABLE)
            .select("id,status,storage_path,sha256")
            .eq("id", str(publication_id))
            .limit(1)
            .execute()
        )
    except (APIError, httpx.HTTPError) as error:
        raise _api_failure("Could not load the publication for restore acknowledgement.", error) from error

    records = _rows(response)
    if not records:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The previous publication was not found.",
        )
    previous = records[0]
    if previous["status"] != "superseded":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only a superseded publication can receive a restore acknowledgement.",
        )

    _download_and_verify_pdf(supabase, previous["storage_path"], previous.get("sha256"))
    try:
        acknowledged = supabase.rpc(
            "acknowledge_restore_publication",
            {
                "p_publication_id": str(publication_id),
                "p_publication_sha256": previous["sha256"],
                "p_staff_id": staff.id,
            },
        ).execute()
    except APIError as error:
        if error.code == "P0002":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The previous publication was not found.",
            ) from error
        if error.code == "42501":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account is not authorised to review restorations.",
            ) from error
        if error.code == "23514":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A fresh restore preview and acknowledgement by the same staff member are required.",
            ) from error
        raise _api_failure("Could not record the restore acknowledgement.", error) from error
    except httpx.HTTPError as error:
        raise _api_failure("Could not record the restore acknowledgement.", error) from error

    restore_reviews = _rows(acknowledged)
    if not restore_reviews:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The publication service returned no restore acknowledgement.",
        )
    return restore_reviews[0]


@router.post("/api/staff/publications/{publication_id}/restore")
def restore_publication(
    publication_id: UUID,
    staff: StaffIdentity = Depends(require_staff_user),
    client: Client | None = Depends(get_supabase_client),
):
    supabase = _require_client(client)
    try:
        response = (
            supabase.table(DATABASE_TABLE)
            .select("id,status,storage_path,sha256")
            .eq("id", str(publication_id))
            .limit(1)
            .execute()
        )
    except (APIError, httpx.HTTPError) as error:
        raise _api_failure("Could not verify the previous publication.", error) from error

    records = _rows(response)
    if not records:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The previous publication was not found.",
        )

    previous = records[0]
    if previous["status"] not in {"superseded", "published"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only a previous publication can be restored.",
        )
    _download_and_verify_pdf(
        supabase,
        previous["storage_path"],
        previous.get("sha256"),
    )
    try:
        restored = supabase.rpc(
            "restore_publication",
            {
                "p_publication_id": str(publication_id),
                "p_staff_id": staff.id,
            },
        ).execute()
    except APIError as error:
        if error.code == "P0002":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The previous publication was not found.",
            ) from error
        if error.code == "42501":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account is not authorised to restore notices.",
            ) from error
        if error.code in {"23505", "23514"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "This publication cannot be restored until the same authorised "
                    "staff member has freshly previewed and acknowledged it."
                ),
            ) from error
        raise _api_failure("Could not restore the previous notice.", error) from error
    except httpx.HTTPError as error:
        raise _api_failure("Could not restore the previous notice.", error) from error

    records = _rows(restored)
    if not records:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The publication service returned no restored record.",
        )
    return _publication_record(records[0])


@router.post("/api/staff/publications/{publication_id}/review")
def review_publication(
    publication_id: UUID,
    staff: StaffIdentity = Depends(require_staff_user),
    client: Client | None = Depends(get_supabase_client),
):
    supabase = _require_client(client)
    try:
        response = supabase.rpc(
            "review_publication",
            {
                "p_publication_id": str(publication_id),
                "p_staff_id": staff.id,
            },
        ).execute()
    except APIError as error:
        if error.code == "P0002":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The staged publication was not found.",
            ) from error
        if error.code == "42501":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account is not authorised to review notices.",
            ) from error
        if error.code in {"23505", "23514"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "This publication cannot be reviewed until the same authorised "
                    "staff member has successfully previewed it."
                ),
            ) from error
        raise _api_failure("Could not record the publication review.", error) from error
    except httpx.HTTPError as error:
        raise _api_failure("Could not record the publication review.", error) from error

    records = _rows(response)
    if not records:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The publication service returned no reviewed record.",
        )
    return _publication_record(records[0])


@router.get("/api/staff/publications/{publication_id}/preview")
def preview_staged_publication(
    publication_id: UUID,
    staff: StaffIdentity = Depends(require_staff_user),
    client: Client | None = Depends(get_supabase_client),
):
    supabase = _require_client(client)
    try:
        response = (
            supabase.table(DATABASE_TABLE)
            .select("id,status,storage_path")
            .eq("id", str(publication_id))
            .limit(1)
            .execute()
        )
    except (APIError, httpx.HTTPError) as error:
        raise _api_failure("Could not load the staged PDF.", error) from error

    records = _rows(response)
    if not records:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The publication was not found.",
        )
    pdf_url = _signed_url(supabase, records[0]["storage_path"])
    if records[0].get("status") != "pending_review":
        return {"pdf_url": pdf_url}
    try:
        supabase.rpc(
            "record_publication_preview",
            {
                "p_publication_id": str(publication_id),
                "p_staff_id": staff.id,
            },
        ).execute()
    except APIError as error:
        if error.code == "P0002":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The publication was not found.",
            ) from error
        if error.code == "42501":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account is not authorised to preview notices.",
            ) from error
        if error.code == "23514":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Preview acknowledgement is only valid for pending_review publications.",
            ) from error
        raise _api_failure("Could not record the successful PDF preview.", error) from error
    except httpx.HTTPError as error:
        raise _api_failure("Could not record the successful PDF preview.", error) from error
    return {"pdf_url": pdf_url}


@router.get("/api/publications/latest")
def get_latest_publication(
    response: Response,
    client: Client | None = Depends(get_supabase_client),
):
    response.headers.update(
        {
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        }
    )
    supabase = _require_client(client)
    try:
        response = (
            supabase.table(DATABASE_TABLE)
            .select("*")
            .eq("status", "published")
            .order("published_at", desc=True)
            .limit(1)
            .execute()
        )
    except (APIError, httpx.HTTPError) as error:
        raise _api_failure("Could not load the current public notice.", error) from error

    records = _rows(response)
    if not records:
        return {
            "office_name": get_publication_office_name(),
            "publication": None,
        }

    row = records[0]
    record = _publication_record(row)
    return {
        "office_name": row["office_name"],
        "publication": {
            "id": record["id"],
            "title": record["title"],
            "office_name": record["office_name"],
            "original_filename": record["original_filename"],
            "file_size": record["file_size"],
            "document_status": "Published",
            "published_at": record["published_at"],
            "last_updated_at": record["published_at"],
            "pdf_url": _signed_url(supabase, row["storage_path"]),
            "pdf_download_url": _signed_url(
                supabase,
                row["storage_path"],
                row["original_filename"],
            ),
        },
    }
