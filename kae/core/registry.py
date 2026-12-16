"""Register modules and manage their dependency-ordered lifecycle."""

import logging
from graphlib import CycleError, TopologicalSorter
from typing import Protocol


class Module(Protocol):
    """A module must support cleanup even if initialization fails partway."""

    @property
    def name(self) -> str: ...

    @property
    def dependencies(self) -> tuple[str, ...]: ...

    def initialize(self) -> None: ...

    def shutdown(self) -> None: ...


class RegistryError(RuntimeError):
    """An invalid registration, dependency, or registry operation."""


class ModuleRegistry:
    """Manage a collection of explicitly registered modules."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self.logger = logger if logger is not None else logging.getLogger(__name__)
        self._modules: dict[str, Module] = {}
        self._started: list[tuple[str, Module]] = []
        self._active = False
        self._transitioning = False

    def register(self, module: Module) -> None:
        if self._active or self._transitioning or self._started:
            raise RegistryError("cannot register modules during an active lifecycle")
        name = module.name
        if not isinstance(name, str) or not name.strip():
            raise RegistryError("module name must be a non-empty string")
        if name in self._modules:
            raise RegistryError(f"module {name!r} is already registered")
        self._modules[name] = module

    def resolve_order(self) -> tuple[str, ...]:
        """Return a stable order that places each dependency before dependents."""
        graph = {}
        for name, module in self._modules.items():
            dependencies = module.dependencies
            for dependency in dependencies:
                if dependency not in self._modules:
                    raise RegistryError(
                        f"module {name!r} requires missing module {dependency!r}"
                    )
            graph[name] = dependencies
        try:
            return tuple(TopologicalSorter(graph).static_order())
        except CycleError as exc:
            raise RegistryError(
                f"cyclic module dependencies: {' -> '.join(exc.args[1])}"
            ) from exc

    def initialize(self) -> None:
        if self._active or self._transitioning or self._started:
            raise RegistryError("registry is already active")
        order = self.resolve_order()
        self._transitioning = True
        try:
            for name in order:
                module = self._modules[name]
                self._started.append((name, module))
                self.logger.debug("Initializing module %s", name)
                module.initialize()
            self._active = True
        except BaseException as exc:
            self.logger.exception("Module initialization failed")
            for failure in self._shutdown_started():
                exc.add_note(f"Module cleanup also failed: {failure}")
            raise
        finally:
            self._transitioning = False

    def shutdown(self) -> None:
        if self._transitioning:
            raise RegistryError("registry is already changing lifecycle state")
        self._transitioning = True
        try:
            failures = self._shutdown_started()
            if failures:
                raise BaseExceptionGroup("Module shutdown failed", failures)
        finally:
            self._active = False
            self._transitioning = False

    def _shutdown_started(self) -> list[BaseException]:
        failures = []
        pending = []
        while self._started:
            name, module = self._started.pop()
            try:
                self.logger.debug("Shutting down module %s", name)
                module.shutdown()
            except BaseException as exc:
                self.logger.exception("Module %s failed to shut down", name)
                failures.append(exc)
                pending.append((name, module))
        self._started.extend(reversed(pending))
        return failures
