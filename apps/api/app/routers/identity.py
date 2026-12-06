"""Identity & RBAC API Router for EAOS Gateway."""

from typing import Annotated, Any

from fastapi import APIRouter, Header, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from apps.api.app.container import identity_container
from packages.identity.domain.exceptions import (
    ForbiddenError,
    InvalidCredentialsError,
    UnauthorizedError,
    UserAlreadyExistsError,
    UserNotFoundError,
)
from packages.identity.domain.models import Permission, Role, User

router = APIRouter(prefix="/v1/identity", tags=["Identity & RBAC Capability"])


class UserRegisterPayload(BaseModel):
    model_config = ConfigDict(frozen=True)

    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6, max_length=128)
    role: Role = Role.VIEWER


class UserLoginPayload(BaseModel):
    model_config = ConfigDict(frozen=True)

    username: str
    password: str


def _get_current_user(authorization: str | None) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Authorization header. Expected 'Bearer <token>'.",
        )
    token = authorization.split(" ", 1)[1].strip()
    try:
        return identity_container.authenticate.execute(token)
    except (UnauthorizedError, UserNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegisterPayload) -> dict[str, Any]:
    """Register a new user with PBKDF2 password hashing."""
    try:
        user = identity_container.register_user.execute(
            username=payload.username,
            password=payload.password,
            role=payload.role,
        )
        return {
            "status": "SUCCESS",
            "user_id": user.id,
            "username": user.username,
            "role": user.role.value,
            "created_at": user.created_at.isoformat(),
        }
    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post("/login", status_code=status.HTTP_200_OK)
async def login(payload: UserLoginPayload) -> dict[str, Any]:
    """Authenticate credentials and issue HMAC-SHA256 JWT access token."""
    try:
        user, token = identity_container.login.execute(
            username=payload.username,
            password=payload.password,
        )
        return {
            "status": "SUCCESS",
            "access_token": token,
            "token_type": "Bearer",
            "user": {
                "id": user.id,
                "username": user.username,
                "role": user.role.value,
            },
        }
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc


@router.get("/me", status_code=status.HTTP_200_OK)
async def get_my_profile(
    authorization: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Get current authenticated user profile decoded from JWT."""
    user = _get_current_user(authorization)
    return {
        "status": "SUCCESS",
        "id": user.id,
        "username": user.username,
        "role": user.role.value,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat(),
    }


@router.get("/users", status_code=status.HTTP_200_OK)
async def list_users(
    authorization: Annotated[str | None, Header()] = None,
) -> list[dict[str, Any]]:
    """List all registered users (Requires MANAGE_USERS permission)."""
    user = _get_current_user(authorization)
    try:
        identity_container.authorize.execute(user, Permission.MANAGE_USERS)
    except ForbiddenError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    users = identity_container.repository.list_all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "role": u.role.value,
            "is_active": u.is_active,
        }
        for u in users
    ]
