"""Resolve declared document versions without silently migrating stored data."""

from .animation import Animation
from .character import Character
from .core.validation import Definition, Invalid, validate
from .scene import Scene

V2 = {"scene": Scene, "character": Character, "animation": Animation}


def definition(
    kind: str, data: dict, file: str
) -> Definition | Scene | Character | Animation:
    """Keep legacy identity records readable. Only v2 declares full content."""
    model = V2.get(kind) if data.get("schema_version") == 2 else Definition
    if model is None:
        raise Invalid(f"Unsupported version for {kind}", file, "/schema_version")
    return validate(model, data, file)
