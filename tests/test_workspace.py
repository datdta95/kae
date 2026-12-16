import errno
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from kae.core import workspace
from kae.core.config import load_config
from kae.core.workspace import initialize_workspace


def test_initialization_matches_shipped_config(tmp_path: Path) -> None:
    initialize_workspace(tmp_path)
    (config,) = tmp_path.iterdir()
    shipped = Path(__file__).resolve().parents[1] / "config"
    assert config.name == "config"
    assert {entry.name for entry in config.iterdir()} == {
        "defaults.json",
        "engine.json",
    }
    for entry in config.iterdir():
        assert json.loads(entry.read_text(encoding="utf-8")) == json.loads(
            (shipped / entry.name).read_text(encoding="utf-8")
        )
    assert load_config(tmp_path).model_dump() == {"log_level": "INFO", "seed": 0}


@pytest.mark.parametrize(
    "entry_type", ["directory", "empty", "file", "link", "dangling"]
)
def test_existing_config_entry_is_preserved(tmp_path: Path, entry_type: str) -> None:
    config = tmp_path / "config"
    target = tmp_path / "target"
    if entry_type in ("directory", "empty"):
        config.mkdir()
        if entry_type == "directory":
            (config / "engine.json").write_text("keep me", encoding="utf-8")
    elif entry_type == "file":
        config.write_text("keep me", encoding="utf-8")
    else:
        if entry_type == "link":
            target.write_text("keep me", encoding="utf-8")
        config.symlink_to(target)
    entry = config.lstat()

    with pytest.raises(FileExistsError):
        initialize_workspace(tmp_path)

    assert config.lstat().st_ino == entry.st_ino
    if entry_type == "directory":
        assert (config / "engine.json").read_text(encoding="utf-8") == "keep me"
    elif entry_type == "empty":
        assert not list(config.iterdir())
    elif entry_type == "file":
        assert config.read_text(encoding="utf-8") == "keep me"
    elif entry_type == "link":
        assert config.readlink() == target
        assert target.read_text(encoding="utf-8") == "keep me"
    else:
        assert config.readlink() == target
        assert not target.exists()
    assert not list(tmp_path.glob(".kae-config-*"))


def test_two_initializers_publish_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = workspace._publish_config
    publish = Barrier(2, timeout=10)

    def publish_together(staged: Path, destination: Path) -> None:
        assert {entry.name for entry in staged.iterdir()} == {
            "defaults.json",
            "engine.json",
        }
        publish.wait()
        original(staged, destination)

    monkeypatch.setattr(workspace, "_publish_config", publish_together)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [pool.submit(initialize_workspace, tmp_path) for _ in range(2)]
        errors = [result.exception(timeout=10) for result in results]
    assert errors.count(None) == 1
    assert sum(isinstance(error, FileExistsError) for error in errors) == 1
    assert load_config(tmp_path).seed == 0
    assert not list(tmp_path.glob(".kae-config-*"))


def test_concurrent_empty_directory_is_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = workspace._publish_config
    created = []

    def publish_after_other_writer(staged: Path, destination: Path) -> None:
        destination.mkdir()
        created.append(destination.stat().st_ino)
        original(staged, destination)

    monkeypatch.setattr(workspace, "_publish_config", publish_after_other_writer)
    with pytest.raises(FileExistsError):
        initialize_workspace(tmp_path)
    config = tmp_path / "config"
    assert created == [config.stat().st_ino]
    assert not list(config.iterdir())
    assert not list(tmp_path.glob(".kae-config-*"))


def test_missing_primitive_fails_without_publishing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(workspace.ctypes, "CDLL", lambda *_args, **_kwargs: object())
    with pytest.raises(OSError) as exc:
        initialize_workspace(tmp_path)
    assert exc.value.errno == errno.ENOSYS
    assert not list(tmp_path.iterdir())
