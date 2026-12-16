import sqlite3
from contextlib import closing
from shutil import copytree
from pathlib import Path

import pytest

from kae.core.project import ProjectManager, Invalid, Conflict, META


@pytest.fixture
def manager(tmp_path):
    copytree(Path(__file__).parents[1] / "config", tmp_path / "config")
    return ProjectManager(tmp_path)


def test_create_update_rebuild(manager):
    p = manager.create("demo")
    with pytest.raises(FileExistsError):
        manager.create("demo")
    assert p == manager.load("demo")
    updated = manager.update(
        "demo", p.project_id, 1, {"title": "Bánh răng", "config": {"seed": 5}}
    )
    for pid, revision in [(p.project_id, 1), ("wrong", 2)]:
        with pytest.raises(Conflict):
            manager.update("demo", pid, revision, {"title": "overwrite"})
    db = manager.projects / ".catalog.sqlite3"
    db.unlink()
    assert updated == manager.load("demo", refresh=True)
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute("select title,revision from projects").fetchall() == [
            ("Bánh răng", 2)
        ]


@pytest.mark.parametrize(
    "patch",
    [
        {},
        {"project_id": "other"},
        {"config": {"log_level": "OFF"}},
        {"animations": ["/tmp/a.json"]},
        {"scenes": ["../a.json"]},
        {"characters": ["assets/out.json"]},
    ],
)
def test_invalid_patch_keeps_original(manager, patch):
    p = manager.create("demo")
    folder = manager.directory("demo")
    (folder / "assets/out.json").symlink_to(manager.root / "config/defaults.json")
    original = (folder / META).read_bytes()
    with pytest.raises(Invalid):
        manager.update("demo", p.project_id, 1, patch)
    assert (folder / META).read_bytes() == original


def test_references(manager):
    p = manager.create("machine")
    folder = manager.directory("machine")
    path = folder / "scenes/a.json"
    path.write_text('{"schema_version":1,"name":"Gear","id":"a"}')
    manager.update("machine", p.project_id, 1, {"scenes": ["scenes/a.json"]})
    with pytest.raises(Invalid, match="Duplicate"):
        manager.update("machine", p.project_id, 2, {"scenes": ["scenes/a.json"] * 2})
    path.write_text("{}")
    with pytest.raises(Invalid, match="scenes/a.json"):
        manager.load("machine")


def test_invalid_roots(manager):
    with pytest.raises(Invalid):
        manager.create("../external")
    manager.projects.symlink_to(manager.root)
    with pytest.raises(Invalid):
        manager.create("demo")


def test_failure_before_rename(manager, monkeypatch):
    p = manager.create("demo")

    def fail(*args):
        raise OSError("interrupted")

    monkeypatch.setattr(Path, "replace", fail)
    with pytest.raises(OSError):
        manager.update("demo", p.project_id, 1, {"title": "new"})
    with pytest.raises(OSError):
        manager.create("other")
    assert not manager.directory("other").exists()
    assert manager.load("demo") == p


def test_simultaneous_edits(manager):
    from concurrent.futures import ThreadPoolExecutor

    p = manager.create("gears")

    def edit(title):
        try:
            return manager.update("gears", p.project_id, 1, {"title": title}).title
        except Conflict:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(edit, ["one", "two"]))
    assert results.count(None) == 1
    assert manager.load("gears").title in results


def test_catalog_error_is_visible(manager):
    manager.projects.mkdir()
    (manager.projects / ".catalog.sqlite3").mkdir()
    p = manager.create("demo")
    assert "Catalog" in manager.warning
    assert manager.load("demo") == p
    assert manager.warning is None


@pytest.mark.parametrize("operation", ["info", "refresh", "create", "update", "error"])
def test_catalog_warning_belongs_only_to_the_latest_operation(manager, operation):
    manager.projects.mkdir()
    db = manager.projects / ".catalog.sqlite3"
    db.mkdir()
    p = manager.create("demo")
    assert "Catalog not updated" in manager.warning
    db.rmdir()

    if operation == "info":
        assert manager.info("demo") == p
    elif operation == "refresh":
        assert manager.load("demo", refresh=True) == p
    elif operation == "create":
        assert manager.create("other").name == "other"
    elif operation == "update":
        assert manager.update("demo", p.project_id, 1, {"title": "New"}).revision == 2
    else:
        with pytest.raises(Invalid):
            manager.update("demo", p.project_id, 1, {})
    assert manager.warning is None


def test_move_project(manager, tmp_path):
    p = manager.create("portable")
    other = tmp_path / "new"
    copytree(manager.root / "config", other / "config")
    copytree(manager.directory("portable"), other / "projects/portable")
    assert ProjectManager(other).load("portable") == p
