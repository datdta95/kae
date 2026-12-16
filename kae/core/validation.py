"""Versioned data contracts. No backend or project code is executed."""

import json
from typing import Annotated, TypedDict
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
)

from .config import LogLevel

Name = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]+$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Version = Annotated[int, Field(ge=1, le=1)]


class Overrides(TypedDict, total=False):
    log_level: LogLevel
    seed: int


class Definition(BaseModel):
    """Shared minimum contract for scene, character and animation references."""

    model_config = ConfigDict(strict=True, extra="forbid")
    schema_version: Version
    id: Text
    name: Text


class Project(BaseModel):
    """Portable contents of episode.json."""

    model_config = ConfigDict(strict=True, extra="forbid")
    schema_version: Version
    project_id: str = Field(json_schema_extra={"format": "uuid"})
    name: Name
    revision: int = Field(ge=1)
    title: Text
    config: Overrides = Field(default_factory=dict)
    scenes: list[Text] = Field(default_factory=list)
    characters: list[Text] = Field(default_factory=list)
    animations: list[Text] = Field(default_factory=list)

    @field_validator("project_id")
    @classmethod
    def check_id(cls, value: str) -> str:
        if str(UUID(value)) != value:
            raise ValueError("Use a canonical UUID")
        return value


class Invalid(ValueError):
    """Input error suitable for CLI reporting."""

    def __init__(self, message: str, file: str, pointer: str = ""):
        super().__init__(f"{file}{pointer}: {message}")
        self.file = file
        self.pointer = pointer
        self.line: int | None = None
        self.column: int | None = None


def decode(text: str, file: str) -> dict:
    """Read a JSON object, preserving syntax locations."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        error = Invalid(str(exc), file)
        error.line, error.column = exc.lineno, exc.colno
        raise error from exc
    if not isinstance(data, dict):
        raise Invalid("Expected a JSON object", file)
    return data


def validate[T: BaseModel](model: type[T], data: dict, file: str) -> T:
    """Return typed data or a field-specific diagnostic."""
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        errors = exc.errors(include_url=False, include_input=False)
        location = errors[0]["loc"]
        # Pydantic includes the selected discriminator in tagged union paths.
        if (
            len(location) >= 3
            and location[0] == "objects"
            and location[2] in ("solid", "character", "model")
        ):
            location = location[:2] + location[3:]
        pointer = "".join(
            "/" + str(k).replace("~", "~0").replace("/", "~1") for k in location
        )
        message = ", ".join(
            f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in errors
        )
        raise Invalid(message, file, pointer) from exc
