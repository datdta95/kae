from dataclasses import dataclass

import pytest

from kae.core.registry import ModuleRegistry, RegistryError


@dataclass
class RecordingModule:
    name: str
    history: list[str]
    dependencies: tuple[str, ...] = ()
    fail_init: bool = False
    fail_shutdown: bool = False

    def initialize(self) -> None:
        self.history.append(f"init:{self.name}")
        if self.fail_init:
            raise ValueError(f"init failure: {self.name}")

    def shutdown(self) -> None:
        self.history.append(f"stop:{self.name}")
        if self.fail_shutdown:
            raise ValueError(f"stop failure: {self.name}")


def test_initialization_and_cleanup_follow_dependencies() -> None:
    registry = ModuleRegistry()
    history: list[str] = []
    registry.register(RecordingModule("end", history, ("first", "second")))
    registry.register(RecordingModule("first", history))
    registry.register(RecordingModule("second", history))
    assert registry.resolve_order() == ("first", "second", "end")
    registry.initialize()
    with pytest.raises(RegistryError, match="active lifecycle"):
        registry.register(RecordingModule("late", history))
    registry.shutdown()
    registry.shutdown()
    assert history == [
        "init:first",
        "init:second",
        "init:end",
        "stop:end",
        "stop:second",
        "stop:first",
    ]


def test_duplicate_module_is_rejected() -> None:
    registry = ModuleRegistry()
    registry.register(RecordingModule("same", []))
    with pytest.raises(RegistryError, match="already registered"):
        registry.register(RecordingModule("same", []))


def test_missing_dependency_is_rejected_before_initialization() -> None:
    registry = ModuleRegistry()
    history: list[str] = []
    registry.register(RecordingModule("main", history, ("missing",)))
    with pytest.raises(RegistryError, match="main.*missing"):
        registry.initialize()
    assert history == []


def test_cyclic_dependencies_are_rejected() -> None:
    registry = ModuleRegistry()
    registry.register(RecordingModule("a", [], ("b",)))
    registry.register(RecordingModule("b", [], ("a",)))
    with pytest.raises(RegistryError, match="cyclic module dependencies"):
        registry.initialize()


def test_partial_startup_rolls_back_without_masking_initial_error() -> None:
    registry = ModuleRegistry()
    history: list[str] = []
    registry.register(RecordingModule("good", history))
    bad = RecordingModule("bad", history, ("good",), fail_init=True, fail_shutdown=True)
    registry.register(bad)
    registry.register(RecordingModule("later", history, ("bad",)))
    with pytest.raises(ValueError, match="init failure: bad") as exc:
        registry.initialize()
    with pytest.raises(RegistryError):
        registry.initialize()
    bad.fail_shutdown = False
    registry.shutdown()
    assert "stop failure: bad" in exc.value.__notes__[0]
    assert history == ["init:good", "init:bad", "stop:bad", "stop:good", "stop:bad"]


def test_shutdown_continues_after_failures() -> None:
    registry = ModuleRegistry()
    history: list[str] = []
    registry.register(RecordingModule("first", history, fail_shutdown=True))
    registry.register(
        RecordingModule("second", history, ("first",), fail_shutdown=True)
    )
    registry.initialize()
    with pytest.raises(ExceptionGroup) as exc:
        registry.shutdown()
    assert [str(err) for err in exc.value.exceptions] == [
        "stop failure: second",
        "stop failure: first",
    ]
    assert history == ["init:first", "init:second", "stop:second", "stop:first"]
