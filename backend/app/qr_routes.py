from functools import lru_cache
from io import BytesIO

import qrcode
from fastapi import APIRouter, HTTPException, Response, status

from app.config import get_public_notice_url

router = APIRouter()
NO_CACHE_HEADERS = {
    "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
    "Pragma": "no-cache",
    "Expires": "0",
}
QR_IMAGE_PATH = "/api/public/qr.png"
QR_DOWNLOAD_PATH = "/api/public/qr.png/download"


def create_public_notice_qr(target_url: str) -> qrcode.QRCode:
    code = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=24,
        border=4,
    )
    code.add_data(target_url)
    code.make(fit=True)
    return code


@lru_cache(maxsize=4)
def _render_public_notice_qr(target_url: str) -> bytes:
    code = create_public_notice_qr(target_url)
    image = code.make_image(fill_color="black", back_color="white")
    image_buffer = BytesIO()
    image.save(image_buffer, format="PNG", dpi=(300, 300))
    return image_buffer.getvalue()


def _configured_public_url() -> str:
    try:
        return get_public_notice_url()
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error


def _qr_image_response(download: bool) -> Response:
    image = _render_public_notice_qr(_configured_public_url())
    headers = {
        **NO_CACHE_HEADERS,
        "Content-Disposition": (
            "attachment; filename=kaithangu-notice-board-qr.png"
            if download
            else "inline; filename=kaithangu-notice-board-qr.png"
        ),
    }
    return Response(
        content=image,
        media_type="image/png",
        headers=headers,
    )


@router.get("/api/public/qr")
def get_public_qr_configuration(response: Response):
    response.headers.update(NO_CACHE_HEADERS)
    public_url = _configured_public_url()
    return {
        "public_url": public_url,
        "image_url": QR_IMAGE_PATH,
        "download_url": QR_DOWNLOAD_PATH,
    }


@router.get(QR_IMAGE_PATH)
def get_public_qr_image():
    return _qr_image_response(download=False)


@router.get(QR_DOWNLOAD_PATH)
def download_public_qr_image():
    return _qr_image_response(download=True)
