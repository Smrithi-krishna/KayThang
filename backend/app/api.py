import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from postgrest.exceptions import APIError
from storage3.utils import StorageException
from supabase import Client

from app.config import get_storage_bucket, get_supabase_client

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/")
def root():
    return {
        "message": "Welcome to Kaithangu API",
        "status": "running",
    }


@router.get("/api/health")
def health_check():
    return {"status": "healthy"}


@router.get("/api/ready")
def readiness_check(client: Client | None = Depends(get_supabase_client)):
    if client is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Required publication services are unavailable.",
        )

    try:
        client.table("publications").select("id").limit(1).execute()
        bucket = client.storage.get_bucket(get_storage_bucket())
    except (APIError, httpx.HTTPError, StorageException) as error:
        logger.warning("Readiness check failed (%s).", type(error).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Required publication services are unavailable.",
        ) from error

    if bucket.public:
        logger.error("Readiness check found a public PDF bucket.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Required publication services are unavailable.",
        )

    return {"status": "ready"}
