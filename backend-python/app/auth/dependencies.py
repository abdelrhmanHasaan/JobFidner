"""
FastAPI dependency that extracts and validates the JWT from the
Authorization header and returns the authenticated User ORM object.
"""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.security import decode_token
from app.database import get_db
from app.models.user import User

# We use a custom dependency to extract the token from HttpOnly cookies.
# Swagger UI won't automatically send this, but it's essential for production security.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def _get_token(request: Request, bearer_token: str | None = Depends(oauth2_scheme)) -> str:
    """Extract token from HttpOnly cookie, fallback to Bearer for dev/testing if needed."""
    token = request.cookies.get("access_token") or bearer_token
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "AUTH_TOKEN_MISSING",
                "message": "Not authenticated. Missing HttpOnly cookie.",
            },
        )
    return token


async def get_current_user(
    token: str = Depends(_get_token),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Dependency that decodes the JWT and returns the current User object.
    Raises 401 if invalid, expired, or user not found.
    """
    try:
        payload = decode_token(token)
        user_id: str = payload.get("sub", "")
        token_type: str = payload.get("type", "")
        if not user_id or token_type != "access":
            raise JWTError("Invalid token claims")
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "AUTH_TOKEN_EXPIRED",
                "message": "Session expired. Please log in again.",
            },
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "AUTH_USER_NOT_FOUND", "message": "User no longer exists."},
        )

    return user


def require_role(allowed_roles: list[str]):
    """Returns a dependency that checks if the current user has an allowed role."""

    async def role_checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "AUTH_INSUFFICIENT_PERMISSIONS",
                    "message": f"Requires one of: {allowed_roles}",
                },
            )
        return user

    return role_checker
