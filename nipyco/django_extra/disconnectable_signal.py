import time
from abc import ABC, abstractmethod
from typing import Any, Generic, Protocol, Type, TypeVar, runtime_checkable
from uuid import uuid4

import structlog
from django.db import models
from django.db.models.signals import ModelSignal

from nipyco.protocols.decorators import implements
from nipyco.protocols.generic import ILock

_T = TypeVar("_T")
_T_co = TypeVar("_T_co", covariant=True)
_T_contra = TypeVar("_T_contra", contravariant=True)


@runtime_checkable
class IModelSignalHandler(Protocol, Generic[_T_contra]):
    def handle_signal(self, instance: _T_contra, *args: Any, **kwargs: Any) -> None: ...

    def connect(self, signal: ModelSignal) -> None: ...


logger = structlog.get_logger(__name__)


_T_Model = TypeVar("_T_Model", bound=models.Model)


class DisconnectableModelSignalHandler(IModelSignalHandler[_T_Model], ILock, ABC):
    def __init__(self, sender: Type[_T_Model], *, max_attempts: int = 3):
        self._connected_signal: ModelSignal | None = None
        self.sender = sender
        self._dispatch_uid: str | None = None
        self.max_attempts = max_attempts
        self._is_currently_connected: bool = False

    def make_dispatch_uid(self, signal: ModelSignal) -> str:
        return f"{self.sender.__name__}_{id(signal)}_{uuid4().hex[:8]}"

    @abstractmethod
    def handle_signal(self, instance: _T_Model, *args, **kwargs) -> None:
        pass

    @implements
    def connect(self, signal: ModelSignal) -> None:
        """Connect this handler to the specified Django model signal."""
        if self._connected_signal is not None:
            logger.warning(
                event="signal_already_connected",
                previous_dispatch_uid=self._dispatch_uid,
            )
            self._connected_signal.disconnect(dispatch_uid=self._dispatch_uid)
            self._is_currently_connected = False

        self._dispatch_uid = self.make_dispatch_uid(signal)
        self._connected_signal = signal

        logger.info(
            event="signal_handler_connected",
            dispatch_uid=self._dispatch_uid,
        )

        self._connect_signal()

    def _disconnect_signal(self) -> bool:
        """Disconnect the signal handler with retry logic."""
        if not self._is_currently_connected:
            # Already disconnected
            logger.debug(
                event="signal_already_disconnected",
                dispatch_uid=self._dispatch_uid,
            )
            return True

        if self._connected_signal is None or self._dispatch_uid is None:
            # Invalid state - no signal configured
            logger.warning(
                event="signal_acquire_invalid_state",
                connected_signal=self._connected_signal is not None,
                dispatch_uid=self._dispatch_uid,
            )
            return False

        for attempt in range(1, self.max_attempts + 1):
            logger.debug(
                event="signal_disconnecting",
                dispatch_uid=self._dispatch_uid,
                attempt=attempt,
            )
            try:
                ok = self._connected_signal.disconnect(
                    dispatch_uid=self._dispatch_uid, sender=self.sender
                )
            except Exception as e:
                logger.warning(
                    event="signal_disconnect_failed",
                    attempt=attempt,
                    error=str(e),
                    dispatch_uid=self._dispatch_uid,
                )
            else:
                if ok:
                    self._is_currently_connected = False
                    logger.debug(
                        event="signal_disconnected",
                        dispatch_uid=self._dispatch_uid,
                    )
                    return True

            logger.warning(
                event="signal_disconnect_failed",
                dispatch_uid=self._dispatch_uid,
                attempt=attempt,
            )
            if attempt < self.max_attempts:
                time.sleep(2**attempt)
            else:
                return False
        return False

    def _connect_signal(self) -> bool:
        """Connect the signal handler with retry logic."""
        if self._is_currently_connected:
            # Already connected
            logger.debug(
                event="signal_already_connected",
                dispatch_uid=self._dispatch_uid,
            )
            return True

        if self._connected_signal is None or self._dispatch_uid is None:
            # Invalid state - no signal configured
            logger.warning(
                event="signal_acquire_invalid_state",
                connected_signal=self._connected_signal is not None,
                dispatch_uid=self._dispatch_uid,
            )
            return False

        for attempt in range(1, self.max_attempts + 1):
            logger.debug(
                event="signal_connecting",
                dispatch_uid=self._dispatch_uid,
                attempt=attempt,
            )
            try:
                ok = self._connected_signal.connect(
                    self.handle_signal,
                    sender=self.sender,
                    dispatch_uid=self._dispatch_uid,
                    weak=False,
                )
            except Exception as e:
                logger.warning(
                    event="signal_connect_failed",
                    attempt=attempt,
                    error=str(e),
                    dispatch_uid=self._dispatch_uid,
                )
            else:
                if ok:
                    self._is_currently_connected = True
                    logger.debug(
                        event="signal_connected",
                        dispatch_uid=self._dispatch_uid,
                    )
                    return True

            logger.warning(
                event="signal_connect_failed",
                dispatch_uid=self._dispatch_uid,
                attempt=attempt,
            )
            if attempt < self.max_attempts:
                time.sleep(2**attempt)
            else:
                return False
        return False

    @implements
    def acquire(self) -> bool:
        return self._disconnect_signal()

    @implements
    def release(self) -> bool:
        return self._connect_signal()

    @implements
    def locked(self) -> bool:
        """Return True if the signal is currently disconnected (locked state)."""
        return not self._is_currently_connected
