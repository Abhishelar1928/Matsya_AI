"""
MatsyaAI Maharashtra — FastAPI Authentication & RBAC Dependencies for Community APIs.
"""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.security import auth_rate_limiter, general_rate_limiter, verify_access_token
from backend.app.models.community import CommunityUser

_bearer_scheme = HTTPBearer(auto_error=False)


def _client_key(request: Request, user_id: str | None = None) -> str:
    host = request.client.host if request.client else "unknown"
    if settings.COMMUNITY_TRUSTED_PROXY:
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            host = fwd.split(",")[0].strip() or host
    return f"{host}:{user_id}" if user_id else host


def enforce_rate_limit(request: Request, auth_endpoint: bool = False, user_id: str | None = None) -> None:
    limiter = auth_rate_limiter if auth_endpoint else general_rate_limiter
    if not limiter.allow(_client_key(request, user_id=user_id)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait briefly before retrying.",
        )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> CommunityUser:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        claims = verify_access_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    stmt = select(CommunityUser).where(CommunityUser.id == claims["sub"], CommunityUser.is_active.is_(True))
    res = await db.execute(stmt)
    user = res.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account inactive or not found")
    token_ver = int(claims.get("ver", 0))
    if token_ver != int(user.token_version):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has been revoked")
    return user


async def require_admin(user: CommunityUser = Depends(get_current_user)) -> CommunityUser:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator role required")
    return user
