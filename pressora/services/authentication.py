"""Username/password authentication and per-Flet-session user state."""

import re
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy.exc import IntegrityError

from pressora.database import Database
from pressora.database.repositories import UserRepository
from pressora.security.passwords import verify_password


_SESSION_USER_KEY = "pressora.authenticated_user"
_USERNAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{2,29}\Z")
_MINIMUM_PASSWORD_LENGTH = 12


class AuthenticationError(Exception):
    """Safe authentication or registration error suitable for user feedback."""


class SessionStorage(Protocol):
    """Small interface implemented by Flet's per-client Page.session store."""

    def get(self, key: str) -> object | None: ...

    def set(self, key: str, value: object) -> None: ...

    def clear(self) -> None: ...


@dataclass(frozen=True)
class AuthenticatedUser:
    """Minimal authenticated identity; deliberately contains no password hash."""

    user_id: int
    username: str


class AuthenticatedSession:
    """Authentication state stored only in one Flet client's session memory."""

    def __init__(self, storage: SessionStorage) -> None:
        self._storage = storage

    @property
    def current_user(self) -> AuthenticatedUser | None:
        user = self._storage.get(_SESSION_USER_KEY)
        return user if isinstance(user, AuthenticatedUser) else None

    def authenticate(self, user: AuthenticatedUser) -> None:
        self._storage.set(_SESSION_USER_KEY, user)

    def require_user(self) -> AuthenticatedUser:
        user = self.current_user
        if user is None:
            raise PermissionError("Authentication is required.")
        return user

    def logout(self) -> None:
        self._storage.clear()


class AuthenticationService:
    """Register users and verify credentials without returning ORM user records."""

    def __init__(self, database: Database) -> None:
        self._database = database

    def register(self, username: str, password: str) -> AuthenticatedUser:
        normalized_username = self._validate_username(username)
        self._validate_password(password)

        try:
            with self._database.session_scope() as session:
                repository = UserRepository(session)
                if repository.get_by_username(normalized_username) is not None:
                    raise AuthenticationError("That username is unavailable.")
                user = repository.create(normalized_username, password)
                return AuthenticatedUser(user_id=user.id, username=user.username)
        except IntegrityError:
            raise AuthenticationError("That username is unavailable.") from None

    def login(self, username: str, password: str) -> AuthenticatedUser:
        if not _USERNAME_PATTERN.fullmatch(username.strip()):
            raise AuthenticationError("Invalid username or password.")
        if not password:
            raise AuthenticationError("Invalid username or password.")

        with self._database.session_scope() as session:
            user = UserRepository(session).get_by_username(username.strip())
            if user is None or not verify_password(password, user.password_hash):
                raise AuthenticationError("Invalid username or password.")
            return AuthenticatedUser(user_id=user.id, username=user.username)

    @staticmethod
    def _validate_username(username: str) -> str:
        normalized = username.strip().casefold()
        if not _USERNAME_PATTERN.fullmatch(normalized):
            raise AuthenticationError(
                "Use 3–30 characters: letters, numbers, periods, underscores, "
                "or hyphens. The first character must be a letter or number."
            )
        return normalized

    @staticmethod
    def _validate_password(password: str) -> None:
        if len(password) < _MINIMUM_PASSWORD_LENGTH:
            raise AuthenticationError(
                f"Use a password or passphrase with at least "
                f"{_MINIMUM_PASSWORD_LENGTH} characters."
            )
        if not password.strip():
            raise AuthenticationError("Password must contain a non-space character.")
