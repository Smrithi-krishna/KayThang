import logging
from dataclasses import dataclass

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from postgrest.exceptions import APIError
from supabase_auth.errors import AuthApiError, AuthRetryableError
from supabase import Client

from app.config import get_supabase_client

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class StaffIdentity:
    id: str
    email: str | None


def require_staff_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    client: Client | None = Depends(get_supabase_client),
) -> StaffIdentity:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid staff bearer token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if client is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase backend configuration is missing.",
        )

    try:
        response = client.auth.get_user(credentials.credentials)
    except AuthApiError as error:
        logger.info("Supabase rejected a staff bearer token: %s", error.code)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The staff session is invalid or expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error
    except (AuthRetryableError, httpx.HTTPError, APIError) as error:
        logger.exception("Could not verify a staff session with Supabase.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Staff authentication is temporarily unavailable.",
        ) from error

    user = response.user if response else None
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The staff session is invalid or expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    app_metadata = user.app_metadata or {}
    if app_metadata.get("staff") is not True:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is not authorised for staff access.",
        )

    return StaffIdentity(id=str(user.id), email=user.email)
