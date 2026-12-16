"""Own configuration, logging, and the lifecycle of registered modules."""

import logging
from enum import Enum, auto
from pathlib import Path

from .config import EngineConfig, load_config
from .events import EventBus
from .logger import close_logging, configure_logging
from .registry import ModuleRegistry


class EngineState(Enum):
    CREATED = auto()
    INITIALIZING = auto()
    READY = auto()
    RUNNING = auto()
    STOPPING = auto()
    STOPPED = auto()
    ERROR = auto()


class EngineError(RuntimeError):
    """An invalid engine lifecycle operation."""


class Engine:
    """A single-use Core Foundation engine for a local workspace."""

    def __init__(self, root: Path, *, overrides: dict | None = None) -> None:
        self.root = root.resolve()
        self._overrides = overrides
        self.config: EngineConfig | None = None
        self.registry = ModuleRegistry()
        self.events = EventBus()
        self._logger: logging.Logger | None = None
        self._state = EngineState.CREATED

    @property
    def state(self) -> EngineState:
        return self._state

    def initialize(self) -> None:
        if self.state is not EngineState.CREATED:
            raise EngineError(f"cannot initialize from {self.state.name}")
        self._state = EngineState.INITIALIZING
        try:
            self.config = load_config(self.root, self._overrides)
            self._logger = configure_logging(self.root, self.config.log_level)
            self.registry.logger = self._logger.getChild("registry")
            self.events.logger = self._logger.getChild("events")
            self.registry.initialize()
            self._state = EngineState.READY
            self._logger.info("Engine ready")
        except BaseException:
            self._state = EngineState.ERROR
            logger = self._logger or logging.getLogger(__name__)
            logger.exception("Engine initialization failed")
            # Registry.initialize already attempted rollback. Retry only on explicit shutdown.
            self._close_logging()
            raise

    def start(self) -> None:
        if self.state is not EngineState.READY:
            raise EngineError(f"cannot start from {self.state.name}")
        self._state = EngineState.RUNNING
        if self._logger is not None:
            self._logger.info("Engine running")

    def shutdown(self) -> None:
        if self.state is EngineState.STOPPED:
            return
        if self.state in (EngineState.INITIALIZING, EngineState.STOPPING):
            raise EngineError(f"cannot shut down from {self.state.name}")
        self._state = EngineState.STOPPING
        try:
            self.registry.shutdown()
            if self._logger is not None:
                self._logger.info("Engine stopped")
        except BaseException:
            self._state = EngineState.ERROR
            logger = self._logger or logging.getLogger(__name__)
            logger.exception("Engine shutdown failed")
            raise
        else:
            self._state = EngineState.STOPPED
        finally:
            self._close_logging()

    def _close_logging(self) -> None:
        if self._logger is not None:
            close_logging(self._logger)
            self._logger = None
