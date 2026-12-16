from pathlib import Path
from shutil import copytree

from kae.core.engine import Engine, EngineState
from kae.core.project import ProjectManager


def test_project_lifecycle(tmp_path):
    copytree(Path(__file__).parents[1] / "config", tmp_path / "config")
    manager = ProjectManager(tmp_path)
    project = manager.create("demo")
    manager.update("demo", project.project_id, 1, {"config": {"seed": 42}})
    loaded = manager.load("demo")
    engine = Engine(tmp_path, overrides=loaded.config)
    seen = []

    class Listener:
        name = "listener"
        dependencies = ()

        def initialize(self):
            engine.events.subscribe("project.validated", seen.append)

        def shutdown(self):
            engine.events.unsubscribe("project.validated", seen.append)

    engine.registry.register(Listener())
    engine.initialize()
    try:
        engine.start()
        assert engine.config.seed == 42
        engine.events.publish("project.validated", loaded.project_id)
    finally:
        engine.shutdown()
    assert engine.state is EngineState.STOPPED
    engine.events.publish("project.validated", "late")
    assert seen == [project.project_id]
