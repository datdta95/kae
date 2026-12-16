import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from kae.core.config import ConfigError, load_config


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    config = tmp_path / "config"
    config.mkdir()
    (config / "defaults.json").write_text('{"log_level":"INFO","seed":42}')
    (config / "engine.json").write_text('{"seed":7}')
    return tmp_path


def test_config_precedence_and_read_only(workspace: Path) -> None:
    config = load_config(workspace, {"log_level": "WARNING"})
    assert config.log_level == "WARNING"
    assert config.seed == 7
    assert load_config(workspace).log_level == "INFO"
    with pytest.raises(ValidationError, match="frozen"):
        config.seed = 3


@pytest.mark.parametrize("file", ["defaults.json", "engine.json"])
def test_missing_config_file_is_reported(workspace: Path, file: str) -> None:
    (workspace / "config" / file).unlink()
    with pytest.raises(ConfigError, match="required file is missing") as exc:
        load_config(workspace)
    assert exc.value.file == f"config/{file}"


def test_malformed_config_identifies_location(workspace: Path) -> None:
    (workspace / "config" / "engine.json").write_text("{\n invalid")
    with pytest.raises(ConfigError, match="invalid JSON") as exc:
        load_config(workspace)
    assert (exc.value.file, exc.value.line, exc.value.column) == (
        "config/engine.json",
        2,
        2,
    )


@pytest.mark.parametrize(
    ("data", "pointer"),
    [
        ({"log_level": "info"}, "/log_level"),
        ({"seed": "7"}, "/seed"),
        ({"seed": True}, "/seed"),
        ({"unexpected": 1}, "/unexpected"),
    ],
)
def test_bad_workspace_values_report_source(
    workspace: Path, data: dict, pointer: str
) -> None:
    (workspace / "config" / "engine.json").write_text(json.dumps(data))
    with pytest.raises(ConfigError) as exc:
        load_config(workspace, {"log_level": "INFO", "seed": 7})
    assert exc.value.file == "config/engine.json"
    assert exc.value.pointer == pointer


def test_config_must_be_an_object(workspace: Path) -> None:
    (workspace / "config" / "engine.json").write_text("[]")
    with pytest.raises(ConfigError, match="expected a JSON object"):
        load_config(workspace)
