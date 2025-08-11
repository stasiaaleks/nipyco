import structlog
from django.db.backends import utils as django_db_utils
from django.db.backends.base import base as django_db_base

from .dbconn_retry import (
    cursor_execute_with_retries,
    cursor_executemany_with_retries,
    ensure_connection_with_retries,
)

logger = structlog.get_logger(__name__)


def monkeypatch_django() -> None:
    # Patch connection-level retries
    django_db_base.BaseDatabaseWrapper.ensure_connection = (
        ensure_connection_with_retries
    )

    # Store original methods
    original_execute = django_db_utils.CursorWrapper._execute  # type: ignore
    original_executemany = django_db_utils.CursorWrapper._executemany  # type: ignore

    # Apply retry wrappers
    django_db_utils.CursorWrapper._execute = cursor_execute_with_retries(  # type: ignore
        original_execute
    )
    django_db_utils.CursorWrapper._executemany = cursor_executemany_with_retries(  # type: ignore
        original_executemany
    )
