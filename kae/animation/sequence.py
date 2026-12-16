"""Frame-based, reusable native action sequences."""

from pydantic import Field, model_validator

from ..core.validation import Text, Version
from ..scene.geometry import Data


class Segment(Data):
    action: Text
    count: int = Field(ge=1, le=1200)
    blend: int = Field(default=0, ge=0, lt=1200)
    loop: bool = False


class Sequence(Data):
    schema_version: Version
    id: Text
    name: Text
    segments: list[Segment] = Field(min_length=1, max_length=1200)

    @model_validator(mode="after")
    def validate_timing(self) -> "Sequence":
        previous = None
        for segment in self.segments:
            if segment.blend >= segment.count or (not previous and segment.blend):
                raise ValueError("No initial overlap or fully covered segment")
            if previous and (
                segment.blend >= previous.count
                or segment.blend + previous.blend > previous.count
            ):
                raise ValueError(
                    "Overlap exceeds previous segment or creates triple overlap"
                )
            previous = segment
        if self.duration > 1200:
            raise ValueError("Sequence exceeds 1200 frames")
        return self

    @property
    def duration(self) -> int:
        return sum(s.count - s.blend for s in self.segments)

    def schedule(self) -> list[dict]:
        result = []
        end = 0
        for segment in self.segments:
            start = end + 1 - segment.blend
            result.append(segment.model_dump() | {"start": start})
            end = start + segment.count - 1
        return result
