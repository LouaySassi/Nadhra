from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Event:
    kind: str
    time_ms: int
    fields: dict[str, object]
