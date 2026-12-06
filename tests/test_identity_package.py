"""Comprehensive Test Suite for EAOS Identity Capability Package."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from packages.identity.adapters.crypto_hasher import PBKDF2PasswordHasher
from packages.identity.adapters.in_memory_repo import InMemoryUserRepository
from packages.identity.adapters.jwt_token_service import HMACJWTService
from packages.identity.application.container import IdentityContainer
from packages.identity.domain.exceptions import (
    ForbiddenError,
    InvalidCredentialsError,
    UnauthorizedError,
    UserAlreadyExistsError,
)
from packages.identity.domain.models import Permission, Role, User


class TestCryptoHasher:
    """Test PBKDF2-HMAC-SHA256 Password Hasher."""

    def test_hash_and_verify_success(self) -> None:
        hasher = PBKDF2PasswordHasher(iterations=10_000)
        password = "SecurePassword@2026"
        hashed = hasher.hash_password(password)

        assert hashed.startswith("pbkdf2_sha256$10000$")
        assert hasher.verify_password(password, hashed) is True

    def test_verify_incorrect_password(self) -> None:
        hasher = PBKDF2PasswordHasher(iterations=10_000)
        hashed = hasher.hash_password("CorrectPassword")

        assert hasher.verify_password("WrongPassword", hashed) is False

    def test_verify_malformed_hash(self) -> None:
        hasher = PBKDF2PasswordHasher(iterations=10_000)
        assert hasher.verify_password("password", "invalid_format") is False
        assert hasher.verify_password("password", "md5$1000$salt$hash") is False


class TestJWTTokenService:
    """Test zero-dependency HMAC-SHA256 JWT Generator and Verifier."""

    def test_token_creation_and_verification(self) -> None:
        service = HMACJWTService(secret_key="enterprise-eaos-secret-key-2026")
        user = User(
            username="architect_lead",
            password_hash="dummy_hash",
            role=Role.ARCHITECT,
        )

        token = service.create_access_token(user, ttl_minutes=30)
        assert isinstance(token, str)
        assert len(token.split(".")) == 3

        payload = service.verify_token(token)
        assert payload.user_id == user.id
        assert payload.username == "architect_lead"
        assert payload.role == Role.ARCHITECT
        assert payload.expires_at > datetime.now(UTC)

    def test_token_tampering_rejected(self) -> None:
        service = HMACJWTService(secret_key="secret-key-1")
        user = User(
            username="operator_1",
            password_hash="hash",
            role=Role.OPERATOR,
        )
        token = service.create_access_token(user)

        parts = token.split(".")
        tampered_token = f"{parts[0]}.eyJzdWIiOiAiYXR0YWNrZXIifQ.{parts[2]}"

        with pytest.raises(UnauthorizedError, match="Invalid JWT token signature"):
            service.verify_token(tampered_token)

    def test_expired_token_rejected(self) -> None:
        service = HMACJWTService(secret_key="secret-key-exp")
        user = User(
            username="viewer_1",
            password_hash="hash",
            role=Role.VIEWER,
        )
        token = service.create_access_token(user, ttl_minutes=-1)

        with pytest.raises(UnauthorizedError, match="expired"):
            service.verify_token(token)


class TestIdentityUseCases:
    """Test Application Layer and Domain Use Cases via Container."""

    @pytest.fixture
    def container(self) -> IdentityContainer:
        return IdentityContainer(
            repository=InMemoryUserRepository(),
            hasher=PBKDF2PasswordHasher(iterations=10_000),
            token_service=HMACJWTService(secret_key="test-key-suite"),
        )

    def test_register_user_success(self, container: IdentityContainer) -> None:
        user = container.register_user.execute(
            username="alice",
            password="Password123!",
            role=Role.OPERATOR,
        )
        assert user.username == "alice"
        assert user.role == Role.OPERATOR
        assert user.id.startswith("usr_")
        assert container.repository.get_by_id(user.id) == user

    def test_register_duplicate_username_fails(
        self, container: IdentityContainer
    ) -> None:
        container.register_user.execute("bob", "Password123!", Role.VIEWER)

        with pytest.raises(UserAlreadyExistsError, match="already registered"):
            container.register_user.execute(
                "bob", "AnotherPassword!", Role.VIEWER
            )

    def test_login_success(self, container: IdentityContainer) -> None:
        container.register_user.execute("carol", "Secret@2026", Role.ADMIN)

        user, token = container.login.execute("carol", "Secret@2026")
        assert user.username == "carol"
        assert user.role == Role.ADMIN
        assert isinstance(token, str)

    def test_login_invalid_password(
        self, container: IdentityContainer
    ) -> None:
        container.register_user.execute("david", "RealPassword", Role.VIEWER)

        with pytest.raises(
            InvalidCredentialsError, match="Invalid username or password"
        ):
            container.login.execute("david", "WrongPassword")

    def test_login_nonexistent_user(
        self, container: IdentityContainer
    ) -> None:
        with pytest.raises(
            InvalidCredentialsError, match="Invalid username or password"
        ):
            container.login.execute("ghost_user", "AnyPassword")

    def test_authenticate_token(self, container: IdentityContainer) -> None:
        registered = container.register_user.execute(
            "eva", "P@ss1234", Role.ARCHITECT
        )
        _, token = container.login.execute("eva", "P@ss1234")

        authenticated_user = container.authenticate.execute(token)
        assert authenticated_user.id == registered.id
        assert authenticated_user.username == "eva"
        assert authenticated_user.role == Role.ARCHITECT

    def test_rbac_authorization(self, container: IdentityContainer) -> None:
        admin_user = container.register_user.execute(
            "admin_boss", "AdminPass", Role.ADMIN
        )
        viewer_user = container.register_user.execute(
            "guest_viewer", "GuestPass", Role.VIEWER
        )

        container.authorize.execute(admin_user, Permission.MANAGE_USERS)
        container.authorize.execute(
            admin_user, Permission.WRITE_ARCHITECTURE
        )
        container.authorize.execute(admin_user, Permission.ROTATE_SECRETS)

        container.authorize.execute(
            viewer_user, Permission.READ_ARCHITECTURE
        )

        with pytest.raises(
            ForbiddenError, match="lacks 'architecture:write'"
        ):
            container.authorize.execute(
                viewer_user, Permission.WRITE_ARCHITECTURE
            )

        with pytest.raises(ForbiddenError, match="lacks 'task:execute'"):
            container.authorize.execute(
                viewer_user, Permission.EXECUTE_TASK
            )
