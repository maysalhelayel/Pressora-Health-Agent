"""Flet application entry point."""

from threading import Lock

import flet as ft

from pressora.database import Database, initialize_database
from pressora.ui.application import PressoraApplication


_DATABASE_LOCK = Lock()
_DEFAULT_DATABASE: Database | None = None


def _get_default_database() -> Database:
    global _DEFAULT_DATABASE
    with _DATABASE_LOCK:
        if _DEFAULT_DATABASE is None:
            _DEFAULT_DATABASE = initialize_database()
        return _DEFAULT_DATABASE


def main(page: ft.Page) -> None:
    """Create a client-isolated application using the shared database engine."""
    PressoraApplication(page, _get_default_database())


def run() -> None:
    """Start Flet and release the shared database engine on application exit."""
    global _DEFAULT_DATABASE
    try:
        ft.app(target=main)
    finally:
        with _DATABASE_LOCK:
            if _DEFAULT_DATABASE is not None:
                _DEFAULT_DATABASE.close()
                _DEFAULT_DATABASE = None


if __name__ == "__main__":
    run()
