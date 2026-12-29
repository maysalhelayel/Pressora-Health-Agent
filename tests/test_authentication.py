"""Authentication-service and isolated session-state tests."""

import pytest

from pressora.database import initialize_database
from pressora.database.repositories import UserRepository
from pressora.services.authentication import (
    AuthenticatedSession,
    AuthenticationError,
    AuthenticationService,
    AuthenticatedUser,
)


@pytest.fixture
def database(tmp_path):
    configured = initialize_database(tmp_path / "authentication-test.db")
    yield configured
    configured.close()


class MemorySessionStore:
    def __init__(self) -> None:
        self.values: dict[str, object] = {}

    def get(self, key: str) -> object | None:
        return self.values.get(key)

    def set(self, key: str, value: object) -> None:
        self.values[key] = value

    def clear(self) -> None:
        self.values.clear()


def test_registration_stores_a_hash_and_returns_only_public_identity(database) -> None:
    service = AuthenticationService(database)
    authenticated_user = service.register("Pressora.User", "a long passphrase 42")

    assert authenticated_user == AuthenticatedUser(
        user_id=1, username="pressora.user"
    )
    assert not hasattr(authenticated_user, "password_hash")
    with database.session_scope() as session:
        user = UserRepository(session).get_by_id(authenticated_user.user_id)
        assert user is not None
        assert user.password_hash.startswith("$argon2id$")
        assert user.password_hash != "a long passphrase 42"


def test_registration_rejects_duplicate_username_case_insensitively(database) -> None:
    service = AuthenticationService(database)
    service.register("Health.User", "a long passphrase 42")

    with pytest.raises(AuthenticationError, match="unavailable"):
        service.register("health.user", "another long passphrase")


@pytest.mark.parametrize(
    ("username", "password"),
    [
        ("ab", "a long passphrase 42"),
        ("invalid name", "a long passphrase 42"),
        ("valid.user", "short"),
        ("valid.user", "            "),
    ],
)
def test_registration_rejects_invalid_username_or_password(
    database, username: str, password: str
) -> None:
    with pytest.raises(AuthenticationError):
        AuthenticationService(database).register(username, password)


def test_login_success_and_generic_failure_message(database) -> None:
    service = AuthenticationService(database)
    registered = service.register("login.user", "a long passphrase 42")

    assert service.login("LOGIN.USER", "a long passphrase 42") == registered
    with pytest.raises(AuthenticationError) as wrong_password:
        service.login("login.user", "incorrect passphrase")
    with pytest.raises(AuthenticationError) as unknown_username:
        service.login("missing.user", "incorrect passphrase")
    assert str(wrong_password.value) == str(unknown_username.value)


def test_session_state_is_isolated_and_logout_clears_it() -> None:
    first_session = AuthenticatedSession(MemorySessionStore())
    second_session = AuthenticatedSession(MemorySessionStore())
    first_user = AuthenticatedUser(user_id=1, username="first.user")

    first_session.authenticate(first_user)
    assert first_session.current_user == first_user
    assert second_session.current_user is None
    with pytest.raises(PermissionError):
        second_session.require_user()

    first_session.logout()
    assert first_session.current_user is None
    with pytest.raises(PermissionError):
        first_session.require_user()
