from pathlib import Path

import pytest

from kae.core.config import ConfigError
from kae.core.engine import Engine, EngineError, EngineState


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    config = tmp_path / "config"
    config.mkdir()
    (config / "defaults.json").write_text('{"log_level":"INFO","seed":4}')
    (config / "engine.json").write_text("{}")
    return tmp_path


class TestModule:
    __test__ = False
    name = "lifecycle-observer"
    dependencies: tuple[str, ...] = ()

    def __init__(self, engine: Engine, *, fail: str | None = None) -> None:
        self.engine = engine
        self.fail = fail
        self.states: list[EngineState] = []

    def initialize(self) -> None:
        self.states.append(self.engine.state)
        if self.fail == "init":
            raise ValueError("cannot initialize module")

    def shutdown(self) -> None:
        self.states.append(self.engine.state)
        if self.fail == "stop":
            raise ValueError("cannot shut down module")


def test_normal_lifecycle_and_event_delivery(workspace: Path) -> None:
    engine = Engine(workspace, overrides={"seed": 9})
    module = TestModule(engine)
    engine.registry.register(module)
    received: list[object] = []
    engine.events.subscribe("check", received.append)
    assert engine.state is EngineState.CREATED
    engine.initialize()
    assert engine.state is EngineState.READY
    assert engine.config is not None and engine.config.seed == 9
    engine.start()
    assert engine.state is EngineState.RUNNING
    engine.events.publish("check", "ready")
    assert received == ["ready"]
    engine.shutdown()
    engine.shutdown()
    assert engine.state is EngineState.STOPPED
    assert module.states == [EngineState.INITIALIZING, EngineState.STOPPING]
    assert not engine.events.logger.parent.handlers
    assert "Engine stopped" in (workspace / "logs" / "kae.log").read_text()


def test_invalid_transition_leaves_state_unchanged(workspace: Path) -> None:
    engine = Engine(workspace)
    with pytest.raises(EngineError, match="cannot start from CREATED"):
        engine.start()
    assert engine.state is EngineState.CREATED
    engine.shutdown()
    assert engine.state is EngineState.STOPPED
    with pytest.raises(EngineError, match="cannot initialize from STOPPED"):
        engine.initialize()


def test_invalid_config_fails_before_logging_or_module_init(workspace: Path) -> None:
    engine = Engine(workspace, overrides={"seed": False})
    module = TestModule(engine)
    engine.registry.register(module)
    with pytest.raises(ConfigError, match="seed"):
        engine.initialize()
    assert engine.state is EngineState.ERROR
    assert not (workspace / "logs").exists()
    assert module.states == []


def test_failed_initialization_cleans_up_and_logs(workspace: Path) -> None:
    engine = Engine(workspace)
    module = TestModule(engine, fail="init")
    engine.registry.register(module)
    with pytest.raises(ValueError, match="cannot initialize module"):
        engine.initialize()
    assert engine.state is EngineState.ERROR
    assert module.states == [EngineState.INITIALIZING, EngineState.INITIALIZING]
    assert not engine.events.logger.parent.handlers
    assert (
        "ValueError: cannot initialize module"
        in (workspace / "logs" / "kae.log").read_text()
    )
    engine.shutdown()
    assert engine.state is EngineState.STOPPED


def test_failed_shutdown_closes_log_handlers(workspace: Path) -> None:
    engine = Engine(workspace)
    engine.registry.register(TestModule(engine, fail="stop"))
    engine.initialize()
    with pytest.raises(ExceptionGroup, match="Module shutdown failed"):
        engine.shutdown()
    assert engine.state is EngineState.ERROR
    assert not engine.events.logger.parent.handlers


def test_shutdown_retries_failed_module(workspace):
    engine = Engine(workspace)
    module = TestModule(engine, fail="stop")
    engine.registry.register(module)
    engine.initialize()
    for _ in range(2):
        with pytest.raises(ExceptionGroup):
            engine.shutdown()
        assert engine.state is EngineState.ERROR
    module.fail = None
    engine.shutdown()
    assert engine.state is EngineState.STOPPED
    assert module.states.count(EngineState.STOPPING) == 3
