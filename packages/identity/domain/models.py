"""Identity Domain Models and Role-Based Access Control (RBAC) Matrix."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


class Role(StrEnum):
    ADMIN = "admin"
    ARCHITECT = "architect"
    OPERATOR = "operator"
    VIEWER = "viewer"


class Permission(StrEnum):
    READ_ARCHITECTURE = "architecture:read"
    WRITE_ARCHITECTURE = "architecture:write"
    EXECUTE_TASK = "task:execute"
    MANAGE_USERS = "users:manage"
    ROTATE_SECRETS = "secrets:rotate"


ROLE_PERMISSIONS: dict[Role, set[Permission]] = {
    Role.ADMIN: {
        Permission.READ_ARCHITECTURE,
        Permission.WRITE_ARCHITECTURE,
        Permission.EXECUTE_TASK,
        Permission.MANAGE_USERS,
        Permission.ROTATE_SECRETS,
    },
    Role.ARCHITECT: {
        Permission.READ_ARCHITECTURE,
        Permission.WRITE_ARCHITECTURE,
        Permission.EXECUTE_TASK,
    },
    Role.OPERATOR: {
        Permission.READ_ARCHITECTURE,
        Permission.EXECUTE_TASK,
    },
    Role.VIEWER: {
        Permission.READ_ARCHITECTURE,
    },
}


@dataclass(frozen=True, slots=True)
class User:
    """Pure Domain Entity for User (No external dependencies)."""

    username: str
    password_hash: str
    role: Role = Role.VIEWER
    id: str = field(default_factory=lambda: f"usr_{uuid.uuid4().hex[:12]}")
    is_active: bool = True
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def has_permission(self, permission: Permission) -> bool:
        """Check if user role possesses the requested permission."""
        if not self.is_active:
            return False
        return permission in ROLE_PERMISSIONS.get(self.role, set())


@dataclass(frozen=True, slots=True)
class TokenPayload:
    """Value object representing decoded JWT claims."""

    user_id: str
    username: str
    role: Role
    expires_at: datetime
