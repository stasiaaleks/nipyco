import threading
from collections.abc import Callable
from functools import wraps
from typing import ParamSpec, TypeGuard, TypeVar

_P = ParamSpec("_P")
_RT = TypeVar("_RT", covariant=True)


class NotSetType:
    pass


NOT_SET = NotSetType()


def _is_set(value: _RT | NotSetType) -> TypeGuard[_RT]:
    return value is not NOT_SET


def once(func: Callable[_P, _RT]) -> Callable[_P, _RT]:
    """
    Decorator that ensures a function is called only once. The result is cached and
    returned on subsequent calls. It is thread-safe.

    It is possible for the target func to be called more than once upon specific
    requirements in race condition, but the result will still be cached and returned.

    Args:
        func (Callable[_P, _RT]): The function to decorate.

    Returns:
        Callable[_P, _RT]: The decorated function.
    """
    called = False
    result: _RT | NotSetType = NOT_SET
    _lock = threading.RLock()

    @wraps(func)
    def wrapper(*args: _P.args, **kwargs: _P.kwargs) -> _RT:
        nonlocal called, result

        with _lock:
            if _is_set(result):
                return result

            if called:
                raise RuntimeError(
                    f"Circular dependency detected: {func.__name__}() called itself "
                    f"directly or indirectly during initialization"
                )

            called = True

            try:
                result = func(*args, **kwargs)
            finally:
                called = False

        return result

    return wrapper
