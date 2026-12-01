import hashlib
import hmac
import secrets
from fastapi import Header, HTTPException, Request, status
from app.core.config import settings


async def verify_internal_auth(
    request: Request,
    x_internal_token: str | None = Header(default=None),
    x_internal_signature: str | None = Header(default=None),
) -> None:
    """Verify service-to-service bearer token and optional HMAC signature."""
    if not x_internal_token or not secrets.compare_digest(
        x_internal_token, settings.internal_api_token
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid internal API token",
        )

    if x_internal_signature is not None:
        body = await request.body()
        expected = hmac.new(
            settings.internal_hmac_secret.encode("utf-8"),
            body,
            hashlib.sha256,
        ).hexdigest()
        if not secrets.compare_digest(x_internal_signature, expected):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid HMAC signature",
            )
