from typing import Any, NewType, ParamSpec, Protocol, TypeVar, runtime_checkable

Url = NewType("Url", str)

_T = TypeVar("_T")
_T_contra = TypeVar("_T_contra", contravariant=True)

_P = ParamSpec("_P")  # parameter_type
_RT = TypeVar("_RT", covariant=True)  # return_type


@runtime_checkable
class IProvider(Protocol[_P, _RT]):
    def provide(self, *args: _P.args, **kwargs: _P.kwargs) -> _RT: ...


@runtime_checkable
class IOperation(Protocol[_P]):
    def execute(self, *args: _P.args, **kwargs: _P.kwargs) -> None: ...


@runtime_checkable
class ICondition(Protocol[_P]):
    def check(self, *args: _P.args, **kwargs: _P.kwargs) -> bool: ...


@runtime_checkable
class IProcessor(Protocol[_P, _RT]):
    def process(self, *args: _P.args, **kwargs: _P.kwargs) -> _RT: ...


@runtime_checkable
class ISerializer(Protocol[_P, _RT]):
    def serialize(self, *args: _P.args, **kwargs: _P.kwargs) -> _RT: ...


@runtime_checkable
class ICloser(Protocol):
    def close(self) -> None: ...


@runtime_checkable
class ILock(Protocol):
    def acquire(self) -> bool: ...

    def release(self) -> bool: ...

    def locked(self) -> bool: ...

    def __enter__(self) -> None:
        ok = self.acquire()
        if not ok:
            raise RuntimeError("Failed to acquire lock")

    def __exit__(self, *args: Any, **kwargs: Any) -> None:
        ok = self.release()
        if not ok:
            raise RuntimeError("Failed to release lock")


@runtime_checkable
class IRunner(Protocol[_P]):
    def run(self, *args: _P.args, **kwargs: _P.kwargs) -> bool: ...


@runtime_checkable
class IReasonedCondition(ICondition[_P], Protocol):
    def check_with_reason(
        self, *args: _P.args, **kwargs: _P.kwargs
    ) -> tuple[bool, str]: ...


@runtime_checkable
class ILogger(ICloser, Protocol):
    def info(self, *args: Any, **kwargs: Any) -> None: ...

    def error(self, *args: Any, **kwargs: Any) -> None: ...

    def debug(self, *args: Any, **kwargs: Any) -> None: ...

    def warning(self, *args: Any, **kwargs: Any) -> None: ...


@runtime_checkable
class ITemplate(Protocol[_P, _RT]):
    def interpolate(self, *args: _P.args, **kwargs: _P.kwargs) -> _RT: ...


@runtime_checkable
class IMapper(Protocol[_T_contra, _RT]):
    def map(self, obj: _T_contra) -> _RT: ...


@runtime_checkable
class IService(Protocol):
    def start(self) -> None: ...

    def stop(self) -> None: ...
