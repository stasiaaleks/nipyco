from typing import Any

import structlog
from django.conf import settings
from django.db.backends import utils as django_db_utils
from django.db.backends.base import base as django_db_base
from django.dispatch import Signal

logger = structlog.get_logger(__name__)


pre_reconnect = Signal()
post_reconnect = Signal()

_operror_types = ()  # type: tuple[type] | tuple
database_modules = [
    ("django.db.utils", "OperationalError"),
    ("django.db.utils", "InterfaceError"),
    ("psycopg2", "OperationalError"),
    ("psycopg2", "InterfaceError"),
    ("psycopg", "OperationalError"),
    ("psycopg", "InterfaceError"),
    ("sqlite3", "OperationalError"),
    ("MySQLdb", "OperationalError"),
    ("pyodbc", "InterfaceError"),
]

for module_name, error_name in database_modules:
    try:
        module = __import__(module_name, fromlist=[error_name])
        error_type = getattr(module, error_name)
        _operror_types += (error_type,)
    except ImportError:
        pass


def get_max_dbconn_retry_times() -> int:
    return getattr(settings, "MAX_DBCONN_RETRY_TIMES", 1)


def ensure_connection_with_retries(
    self: django_db_base.BaseDatabaseWrapper,
) -> None:
    self._max_dbconn_retry_times = get_max_dbconn_retry_times()  # type: ignore

    database_name = self.settings_dict.get("NAME", "unknown")
    host_name = self.settings_dict.get("HOST", "unknown")

    if (
        self.connection is not None
        and hasattr(self.connection, "closed")
        and self.connection.closed
    ):
        self.connection = None

    if self.connection is None and not hasattr(self, "_in_connecting"):
        with self.wrap_database_errors:  # type: ignore
            try:
                self._in_connecting = True  # type: ignore
                self.connect()
            except Exception as e:
                if isinstance(e, _operror_types):
                    if (
                        hasattr(self, "_connection_retries")
                        and self._connection_retries >= self._max_dbconn_retry_times  # type: ignore
                    ):
                        logger.error(
                            "connection.retry_exhausted",
                            database=database_name,
                            host=host_name,
                            max_retries=getattr(self, "_max_dbconn_retry_times", 1),
                            attempts=getattr(self, "_connection_retries", 0),
                            error_class=e.__class__.__name__,
                            error_message=str(e),
                        )
                        del self._in_connecting  # type: ignore
                        post_reconnect.send(self.__class__, dbwrapper=self)
                        raise
                    else:
                        current_retries = getattr(self, "_connection_retries", 0)
                        logger.info(
                            "connection.retry_attempt",
                            database=database_name,
                            host=host_name,
                            attempt=current_retries + 1,
                            max_retries=getattr(self, "_max_dbconn_retry_times", 1),
                        )
                        # mark the retry
                        try:
                            self._connection_retries += 1  # type: ignore
                        except AttributeError:
                            self._connection_retries = 1  # type: ignore

                        # ensure that we retry the connection. Sometimes .closed isn't set correctly.
                        self.connection = None
                        del self._in_connecting  # type: ignore

                        # give libraries like 12factor-vault the chance to update the credentials
                        pre_reconnect.send(self.__class__, dbwrapper=self)
                        self.ensure_connection()
                        post_reconnect.send(self.__class__, dbwrapper=self)
                else:
                    logger.debug(
                        "connection.unknown_error",
                        database=database_name,
                        host=host_name,
                        error_class=e.__class__.__name__,
                        error_message=str(e),
                        is_operational_error=False,
                    )
                    del self._in_connecting  # type: ignore
                    raise
            else:
                # connection successful, reset the flag
                retry_count = getattr(self, "_connection_retries", 0)
                if retry_count > 0:
                    logger.info(
                        "connection.established_after_retries",
                        database=database_name,
                        host=host_name,
                        retry_count=retry_count,
                    )

                self._connection_retries = 0  # type: ignore
                del self._in_connecting  # type: ignore


def _cursor_retry_wrapper(
    original_func: Any,
    operation_name: str,
    cursor_self: django_db_utils.CursorWrapper,
    has_retried: bool,
    *args,
    **kwargs,
) -> Any:
    """
    Generic retry wrapper for cursor operations that adds retry logic for operational errors.
    CursorWrapper retry is dependent on ConnectionWrapper retry, therefore cursor retry is only triggered once.

    Args:
        original_func: The original cursor method to execute
        operation_name: Name of the operation for logging (e.g., "execute", "executemany")
        cursor_self: The CursorWrapper instance
        *args, **kwargs: Arguments to pass to the original function
    """

    database_name = (
        cursor_self.db.settings_dict.get("NAME", "unknown")
        if hasattr(cursor_self, "db")
        else "unknown"
    )
    host_name = (
        cursor_self.db.settings_dict.get("HOST", "unknown")
        if hasattr(cursor_self, "db")
        else "unknown"
    )

    output: Any
    try:
        output = original_func(cursor_self, *args, **kwargs)
    except Exception as e:
        if isinstance(e, _operror_types):
            if has_retried:
                logger.error(
                    f"cursor.{operation_name}_retry_exhausted",
                    database=database_name,
                    host=host_name,
                    error_class=e.__class__.__name__,
                    error_message=str(e),
                )
                raise

            logger.info(
                f"cursor.{operation_name}_retry_attempt",
                database=database_name,
                host=host_name,
            )

            # Create fresh cursor to replace the closed one
            if hasattr(cursor_self, "db") and hasattr(cursor_self.db, "connection"):
                logger.debug(
                    f"cursor.{operation_name}_creating_fresh_cursor",
                    database=database_name,
                )

                # Ensure we have a valid connection
                cursor_self.db.ensure_connection()

                # Create a new cursor to replace the closed one
                if cursor_self.db.connection:
                    new_cursor = cursor_self.db.connection.cursor()
                    # Replace the old cursor with the fresh one
                    cursor_self.cursor = new_cursor

            output = _cursor_retry_wrapper(
                original_func, operation_name, cursor_self, True, *args, **kwargs
            )
        else:
            logger.debug(
                f"cursor.{operation_name}_unknown_error",
                database=database_name,
                host=host_name,
                error_class=e.__class__.__name__,
                error_message=str(e),
                is_operational_error=False,
            )
            raise

    if has_retried:
        logger.info(
            f"cursor.{operation_name}_retry_succeeded",
            database=database_name,
            host=host_name,
        )
    return output


def cursor_execute_with_retries(original_execute):
    """
    Wrapper for cursor execute methods that adds retry logic for operational errors.
    """

    def _execute_with_retries(
        self: django_db_utils.CursorWrapper,
        sql: str,
        params: Any,
        many: bool,
        context: Any,
    ) -> Any:
        return _cursor_retry_wrapper(
            original_execute, "execute", self, False, sql, params, many, context
        )

    return _execute_with_retries


def cursor_executemany_with_retries(original_executemany):
    """
    Wrapper for cursor executemany methods that adds retry logic for operational errors.
    """

    def _executemany_with_retries(
        self: django_db_utils.CursorWrapper,
        sql: str,
        param_list: Any,
    ) -> Any:
        return _cursor_retry_wrapper(
            original_executemany, "executemany", self, False, sql, param_list
        )

    return _executemany_with_retries
