"""Load validated, read-only engine settings."""

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class EngineConfig(BaseModel):
    """The effective settings after applying all configuration layers."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    log_level: LogLevel
    seed: int


class ConfigError(ValueError):
    """A readable configuration error with optional source location."""

    def __init__(
        self,
        message: str,
        *,
        file: str | None = None,
        pointer: str | None = None,
        line: int | None = None,
        column: int | None = None,
    ) -> None:
        super().__init__(f"{file or 'project configuration'}: {message}")
        self.file = file
        self.pointer = pointer
        self.line = line
        self.column = column


def _read_object(root: Path, file: str) -> dict:
    try:
        data = json.loads((root / file).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError("required file is missing", file=file) from exc
    except UnicodeDecodeError as exc:
        raise ConfigError("expected UTF-8 text", file=file) from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}",
            file=file,
            line=exc.lineno,
            column=exc.colno,
        ) from exc
    if not isinstance(data, dict):
        raise ConfigError("expected a JSON object", file=file)
    return data


def _validate(settings: dict, file: str | None) -> EngineConfig:
    try:
        return EngineConfig.model_validate(settings)
    except ValidationError as exc:
        details = []
        pointers = []
        for error in exc.errors(include_url=False, include_input=False):
            location = [str(part) for part in error["loc"]]
            details.append(f"{'.'.join(location)}: {error['msg']}")
            pointers.append(
                "".join(
                    "/" + part.replace("~", "~0").replace("/", "~1")
                    for part in location
                )
            )
        raise ConfigError(
            ", ".join(details), file=file, pointer=pointers[0] if pointers else None
        ) from exc


def load_config(root: Path, overrides: dict | None = None) -> EngineConfig:
    """Load defaults, workspace settings, then optional project overrides."""
    defaults_path = "config/defaults.json"
    workspace_path = "config/engine.json"
    defaults = _validate(_read_object(root, defaults_path), defaults_path)
    workspace = _validate(
        defaults.model_dump() | _read_object(root, workspace_path), workspace_path
    )
    if overrides is None:
        return workspace
    if not isinstance(overrides, dict):
        raise ConfigError("expected a JSON object")
    return _validate(workspace.model_dump() | overrides, None)
